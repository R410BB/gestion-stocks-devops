"""Verify private GHCR images and start them on a fresh, disposable CI stack.

Requires the protected publication environment's package token in GITHUB_TOKEN;
never stores it or prints secrets.
This script does not access the demo, E2E or historical databases.
"""
import argparse
import http.cookiejar
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def package_visibility(repository, service):
    owner, name = repository.split("/")
    package = name.lower() + "-" + service
    url = f"https://api.github.com/users/{owner}/packages/container/{package}"
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            metadata = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(f"Cannot verify {service} package visibility: HTTP {error.code}") from None
    require(metadata.get("visibility") == "private", f"{service}: package must remain private")
    return {"name": metadata["name"], "visibility": metadata["visibility"], "html_url": metadata["html_url"]}


def anonymous_pull_denied(repository, service, digest):
    name = repository.lower() + "-" + service
    query = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{name}:pull"})
    try:
        with urllib.request.urlopen("https://ghcr.io/token?" + query, timeout=30) as response:
            token = json.load(response)["token"]
        request = urllib.request.Request(f"https://ghcr.io/v2/{name}/manifests/{digest}", headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json",
        })
        with urllib.request.urlopen(request, timeout=30):
            raise RuntimeError(f"{service}: anonymous download unexpectedly allowed")
    except urllib.error.HTTPError as error:
        require(error.code in (401, 403), f"{service}: unexpected anonymous registry response {error.code}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    repository = os.environ["GITHUB_REPOSITORY"]
    require(repository.lower() == "r410bb/gestion-stocks-devops", "Unexpected repository")
    require(os.environ.get("GITHUB_REF") == "refs/heads/main", "Publication requires main")
    require(os.environ.get("GITHUB_ACTIONS") == "true", "Reserved for isolated GitHub Actions runners")
    metadata = {service: package_visibility(repository, service) for service in ("backend", "frontend")}
    if args.preflight:
        require(all(metadata.values()), "Private packages must be provisioned and verified before application publication")
        print("Registry preflight passed: both packages already exist and are private.")
        return
    require(all(metadata.values()), "Published package metadata missing")
    images = {}
    for service in metadata:
        digest = os.environ[service.upper() + "_DIGEST"]
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Invalid image digest")
        anonymous_pull_denied(repository, service, digest)
        images[service] = f"ghcr.io/{repository.lower()}-{service}@{digest}"
        subprocess.run(["docker", "pull", images[service]], check=True)
    run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(run_id.isdigit() and attempt.isdigit(), "Invalid CI run identity")
    project = f"stockpilot-publication-{run_id}-{attempt}"
    for kind in ("container", "volume"):
        command = ["docker", kind, "ls", "-q", "--filter", f"label=com.docker.compose.project={project}"]
        require(not subprocess.check_output(command).strip(), "Verification project already exists; refusing to reuse data")
    folder = ROOT / ".local" / "publication-check"
    folder.mkdir(parents=True, exist_ok=True)
    username, password = "publication-check-admin", secrets.token_urlsafe(24)
    values = {"APP_PROFILE": "dev", "APP_PORT": "18082", "DB_NAME": "stockpilot_publication_check",
              "DB_USERNAME": "publication_check", "DB_PASSWORD": secrets.token_urlsafe(32),
              "BOOTSTRAP_ADMIN_USERNAME": username, "BOOTSTRAP_ADMIN_PASSWORD": password,
              "API_DOCS_ENABLED": "false", "BACKEND_IMAGE": images["backend"], "FRONTEND_IMAGE": images["frontend"]}
    envfile = folder / "runtime.env"
    descriptor = os.open(envfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write("\n".join(f"{key}={value}" for key, value in values.items()) + "\n")
    environment = os.environ.copy()
    for key in (*values, "COMPOSE_FILE", "COMPOSE_PROJECT_NAME"):
        environment.pop(key, None)
    command = ["docker", "compose", "--project-name", project, "--env-file", str(envfile), "-f", str(ROOT / "compose.yml")]
    def compose(*arguments):
        return subprocess.run(command + list(arguments), cwd=ROOT, env=environment, check=True)
    try:
        # A fresh publication runner need not have the PostgreSQL test image cached.
        compose("pull", "postgres")
        compose("up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "600")
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        base = "http://127.0.0.1:18082"
        with opener.open(base, timeout=30) as response:
            require("StockPilot" in response.read().decode(), "Frontend unavailable")
        with opener.open(base + "/api/auth/csrf", timeout=30) as response:
            csrf = json.load(response)
        login = urllib.request.Request(base + "/api/auth/login", method="POST",
            data=urllib.parse.urlencode({"username": username, "password": password}).encode(),
            headers={csrf["headerName"]: csrf["token"], "Content-Type": "application/x-www-form-urlencoded"})
        with opener.open(login, timeout=30) as response:
            require(response.status == 200, "Login failed")
        with opener.open(base + "/api/auth/me", timeout=30) as response:
            require(json.load(response)["role"] == "ADMIN", "Bootstrap role incorrect")
        with opener.open(base + "/api/dashboard", timeout=30) as response:
            require(response.status == 200, "Authenticated dashboard unavailable")
        with opener.open(base + "/api/auth/csrf", timeout=30) as response:
            csrf = json.load(response)
        logout = urllib.request.Request(base + "/api/auth/logout", method="POST", data=b"",
            headers={csrf["headerName"]: csrf["token"]})
        with opener.open(logout, timeout=30) as response:
            require(response.status == 204, "Logout failed")
        report = {"passed": True, "packages": metadata, "images": images, "project": project,
                  "anonymous_pull_denied": True, "authenticated_pull": True, "compose_start": True,
                  "login_dashboard_logout": True, "revision": os.environ["GITHUB_SHA"]}
        (folder / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as output:
                output.write("\n### Private publication verified\n\n")
                for service, image in images.items():
                    output.write(f"- {service}: `{image}` (private)\n")
                output.write("\nAuthenticated pulls, anonymous access denied, healthy isolated Compose stack and login/dashboard/logout passed.\n")
        print("Private publication verified: downloads, healthy stack and authentication passed.")
    finally:
        compose("down")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, urllib.error.URLError, KeyError, ValueError) as error:
        print("Publication verification failed: " + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)

"""Validate GitHub publications as bounded data, never as executable content."""
import base64
from dataclasses import asdict, dataclass
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPOSITORY = "R410BB/gestion-stocks-devops"
REPOSITORY_ID = 1443578863
OWNER_ID = 225077008
CI_JOBS = {"hygiene", "backend", "frontend", "images (backend)", "images (frontend)", "parcours"}
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
REVISION = re.compile(r"[0-9a-f]{40}\Z")
HIDDEN_PROCESS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


class Rejected(RuntimeError):
    """The candidate is not authorized or cannot be deployed safely."""


class Waiting(RuntimeError):
    """No validated publication for the current main yet."""


def require(condition, message):
    if not condition:
        raise Rejected(message)


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        target = urllib.parse.urlparse(newurl)
        host = target.hostname or ""
        require(target.scheme == "https" and (host == "api.github.com" or host.endswith(
            (".blob.core.windows.net", ".githubusercontent.com", ".github.com"))), "Unexpected artifact redirect")
        result = super().redirect_request(request, fp, code, msg, headers, newurl)
        if host != "api.github.com":
            result.remove_header("Authorization")
        return result


def github_credential(workspace):
    token = os.environ.get("STOCKPILOT_GITHUB_TOKEN")
    if token:
        return token
    environment = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    result = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
        capture_output=True, text=True, cwd=workspace, env=environment, timeout=30, creationflags=HIDDEN_PROCESS)
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    require(bool(fields.get("password")), "GitHub read authentication unavailable; configure Git Credential Manager or STOCKPILOT_GITHUB_TOKEN")
    return fields["password"]


def package_credential():
    config = Path(os.environ.get("DOCKER_CONFIG", str(Path.home() / ".docker"))) / "config.json"
    require(config.is_file(), "Docker GHCR login required")
    values = json.loads(config.read_text(encoding="utf-8"))
    for host in ("ghcr.io", "https://ghcr.io"):
        helper = values.get("credHelpers", {}).get(host) or values.get("credsStore")
        if helper:
            require(bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", helper)), "Invalid Docker credential helper")
            result = subprocess.run(["docker-credential-" + helper, "get"], input=host + "\n", capture_output=True, text=True, timeout=30, creationflags=HIDDEN_PROCESS)
            if result.returncode == 0:
                return json.loads(result.stdout)["Secret"]
        elif values.get("auths", {}).get(host, {}).get("auth"):
            return base64.b64decode(values["auths"][host]["auth"]).decode().split(":", 1)[1]
    raise Rejected("Docker GHCR login required; prefer a read:packages token for this machine")


class GitHubRead:
    """Only GET requests to this repository and its two package endpoints."""
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(SafeRedirect())

    def bytes(self, path, limit=2_000_000):
        allowed = path.startswith("/repos/" + REPOSITORY + "/") or any(path.startswith(
            "/users/R410BB/packages/container/gestion-stocks-devops-" + service) for service in ("backend", "frontend"))
        require(allowed and ".." not in path, "API request outside controller scope")
        request = urllib.request.Request("https://api.github.com" + path, headers={
            "Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        try:
            with self.opener.open(request, timeout=40) as response:
                raw = response.read(limit + 1)
        except urllib.error.HTTPError as error:
            raise Rejected(f"GitHub read request failed: HTTP {error.code}") from None
        require(len(raw) <= limit, "API response exceeds size limit")
        return raw

    def read(self, path):
        return json.loads(self.bytes(path))


@dataclass(frozen=True)
class Release:
    run_id: int
    number: int
    attempt: int
    revision: str
    images: dict

    def dictionary(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, value):
        release = cls(**{key: value[key] for key in ("run_id", "number", "attempt", "revision", "images")})
        validate_images(release.images, release.revision)
        require(all(type(x) is int and x > 0 for x in (release.run_id, release.number, release.attempt)), "Invalid publication identity")
        return release


def validate_images(images, revision):
    require(isinstance(revision, str) and bool(REVISION.fullmatch(revision)), "Invalid revision")
    require(isinstance(images, dict) and set(images) == {"backend", "frontend"}, "Expected exactly two images")
    for service, image in images.items():
        prefix = "ghcr.io/" + REPOSITORY.lower() + "-" + service + "@"
        require(isinstance(image, str) and image.startswith(prefix) and bool(DIGEST.fullmatch(image[len(prefix):])), "Image outside allowed registry/repository or not pinned by digest")


def read_report(raw, archive_digest):
    require(bool(DIGEST.fullmatch(archive_digest)) and "sha256:" + hashlib.sha256(raw).hexdigest() == archive_digest, "Artifact checksum mismatch")
    require(len(raw) <= 65536, "Artifact archive too large")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files = archive.infolist()
            require(len(files) == 1 and files[0].filename == "result.json" and files[0].file_size <= 16384, "Unexpected artifact content")
            require(not files[0].is_dir() and not files[0].flag_bits & 1, "Invalid artifact entry")
            report = json.loads(archive.read(files[0]))
    except (zipfile.BadZipFile, ValueError, KeyError):
        raise Rejected("Invalid publication report") from None
    require(isinstance(report, dict), "Invalid publication report type")
    return report


def validate_report(report, run):
    required = ("passed", "anonymous_pull_denied", "authenticated_pull", "compose_start", "login_dashboard_logout")
    require(all(report.get(key) is True for key in required), "Publication recipe did not fully pass")
    revision = run["head_sha"]
    require(report.get("revision") == revision, "Report revision mismatch")
    require(report.get("project") == f"stockpilot-publication-{run['id']}-{run['run_attempt']}", "Report publication identity mismatch")
    validate_images(report.get("images"), revision)
    packages = report.get("packages", {})
    require(isinstance(packages, dict) and set(packages) == {"backend", "frontend"}, "Invalid package report")
    for service, package in packages.items():
        require(package.get("visibility") == "private" and package.get("name") == "gestion-stocks-devops-" + service, "Report packages must be private")
    return Release(run["id"], run["run_number"], run["run_attempt"], revision, report["images"])


class Publications:
    def __init__(self, api):
        self.api = api
        self.base = "/repos/" + REPOSITORY

    def jobs_passed(self, run_id, names):
        jobs = self.api.read(self.base + f"/actions/runs/{run_id}/jobs?per_page=100")
        values = jobs["jobs"]
        require(jobs.get("total_count", len(values)) == len(values), "Incomplete job list")
        require(names <= {item["name"] for item in values} and all(item["status"] == "completed" and item["conclusion"] == "success" for item in values), "Workflow jobs are not fully successful")

    def release(self, run_id, require_latest=True):
        require(type(run_id) is int and run_id > 0, "Invalid publication run")
        run = self.api.read(self.base + f"/actions/runs/{run_id}")
        require(run.get("repository", {}).get("id") == REPOSITORY_ID and run.get("head_repository", {}).get("id") == REPOSITORY_ID, "Fork publication refused")
        require(run.get("head_branch") == "main" and run.get("path") == ".github/workflows/publish.yml", "Untrusted publication workflow or branch")
        require(run.get("event") in ("workflow_dispatch", "workflow_run") and run.get("actor", {}).get("id") == OWNER_ID, "Untrusted publication trigger or actor")
        require(run.get("status") == "completed" and run.get("conclusion") == "success", "Publication not successful")
        if require_latest:
            current = self.api.read(self.base + "/branches/main")["commit"]["sha"]
            require(current == run["head_sha"], "Publication is not the latest main")
        self.jobs_passed(run_id, {"publish"} | {"validation / " + job for job in CI_JOBS})
        approvals = self.api.read(self.base + f"/actions/runs/{run_id}/approvals")
        require(any(review.get("state") == "approved" and review.get("user", {}).get("id") == OWNER_ID and any(
            env.get("name") == "publication" for env in review.get("environments", [])) for review in approvals), "Owner approval of publication environment missing")
        cis = self.api.read(self.base + "/actions/workflows/ci.yml/runs?event=push&head_sha=" + run["head_sha"] + "&per_page=10")["workflow_runs"]
        require(bool(cis) and cis[0]["status"] == "completed" and cis[0]["conclusion"] == "success", "Source main CI not successful")
        self.jobs_passed(cis[0]["id"], CI_JOBS)
        artifacts = self.api.read(self.base + f"/actions/runs/{run_id}/artifacts?name=publication-verification&per_page=100")["artifacts"]
        artifacts = [item for item in artifacts if item["name"] == "publication-verification" and not item["expired"]]
        require(len(artifacts) == 1 and artifacts[0]["size_in_bytes"] <= 65536, "Publication artifact missing, ambiguous or oversized")
        artifact = artifacts[0]
        raw = self.api.bytes(self.base + f"/actions/artifacts/{artifact['id']}/zip", limit=65536)
        return validate_report(read_report(raw, artifact.get("digest", "")), run)

    def latest(self):
        current = self.api.read(self.base + "/branches/main")["commit"]["sha"]
        runs = self.api.read(self.base + "/actions/workflows/publish.yml/runs?status=success&branch=main&per_page=20")["workflow_runs"]
        for run in runs:
            if run["head_sha"] == current:
                return self.release(run["id"])
        raise Waiting("Waiting for an approved successful publication of current main")


def registry_check(release, api):
    validate_images(release.images, release.revision)
    proof = {}
    for service, image in release.images.items():
        base = "/users/R410BB/packages/container/gestion-stocks-devops-" + service
        package = api.read(base)
        require(package.get("visibility") == "private", "Current GHCR visibility must remain private")
        versions = api.read(base + "/versions?per_page=100")
        digest = image.split("@", 1)[1]
        matching = [value for value in versions if value["name"] == digest]
        require(len(matching) == 1, "Published digest not found in registry")
        tags = set(matching[0]["metadata"]["container"]["tags"])
        require({"sha-" + release.revision, f"run-{release.number}-{release.attempt}"} <= tags, "Registry tags do not match validated publication")
        name = REPOSITORY.lower() + "-" + service
        query = urllib.parse.urlencode({"service": "ghcr.io", "scope": "repository:" + name + ":pull"})
        try:
            with urllib.request.urlopen("https://ghcr.io/token?" + query, timeout=30) as response:
                token = json.load(response)["token"]
            request = urllib.request.Request("https://ghcr.io/v2/" + name + "/manifests/" + digest, headers={
                "Authorization": "Bearer " + token, "Accept": "application/vnd.oci.image.index.v1+json"})
            with urllib.request.urlopen(request, timeout=30):
                raise Rejected("Anonymous registry access unexpectedly allowed")
        except urllib.error.HTTPError as error:
            require(error.code in (401, 403), "Unexpected anonymous registry response")
        proof[service] = {"visibility": "private", "digest": digest, "tags": sorted(tags)}
    return proof

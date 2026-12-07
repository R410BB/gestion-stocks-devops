"""Local academic CD: approved GitHub publications -> private digests -> Compose.

No GitHub self-hosted runner is registered. No remote scripts are downloaded.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
from cd.deploy import Deployment, process_lock, utc, write_json
from cd.trust import GitHubRead, Publications, Rejected, Waiting, github_credential, package_credential, require


def context():
    entry = Path(__file__).resolve()
    metadata = entry.parent / "installation.json"
    if metadata.is_file():
        installation = json.loads(metadata.read_text(encoding="utf-8"))
        root = Path(installation["workspace"]).resolve()
        require(entry.parent == root / ".local" / "cd-agent" / "installed", "Unexpected installed controller location")
        for name, digest in installation["files"].items():
            path = entry.parent / name
            require(path.resolve().is_relative_to(entry.parent) and path.is_file(), "Installed controller file missing")
            require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "Installed controller modified; explicit reviewed reinstall required")
        return root, entry.parent / "compose.cd.yml", True
    return entry.parents[1], entry.parents[1] / "compose.cd.yml", False


def install(workspace):
    names = ["scripts/local_cd.py", "compose.cd.yml"] + [str(p.relative_to(workspace)).replace("\\", "/") for p in (workspace / "scripts/cd").glob("*.py")]
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", *names], cwd=workspace)
    require(not dirty.strip(), "Commit/review controller sources before installing the background agent")
    folder = workspace / ".local/cd-agent/installed"
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in names:
        relative = "runner.py" if name == "scripts/local_cd.py" else name.removeprefix("scripts/")
        destination = folder / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(workspace / name, destination)
        files[relative] = hashlib.sha256(destination.read_bytes()).hexdigest()
    write_json(folder / "installation.json", {"workspace": str(workspace), "files": files,
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=workspace).decode().strip()})
    print("Reviewed controller snapshot installed:", folder / "runner.py")


def services(root, compose, target):
    publications = Publications(GitHubRead(github_credential(root)))
    deployment = Deployment(root, compose, GitHubRead(package_credential()), target)
    return publications, deployment


def once(root, compose, target, run_id=None):
    publications, deployment = services(root, compose, target)
    with process_lock(deployment.folder):
        release = publications.release(run_id) if run_id else publications.latest()
        return deployment.deploy(release)


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "once", "watch", "status", "rollback", "resume", "start", "stop"))
    parser.add_argument("--target", choices=("academic", "exercise"), default="academic")
    parser.add_argument("--interval", type=int, default=30)
    args = parser.parse_args()
    root, compose, installed = context()
    if args.action == "install":
        require(not installed, "Use reviewed repository sources to install")
        install(root)
        return
    if args.action == "watch":
        require(installed and args.target == "academic", "Background watch requires an explicitly installed academic controller")
        require(30 <= args.interval <= 3600, "Polling interval must be between 30 and 3600 seconds")
        while True:
            try:
                context()  # Verify the installed bundle before every operation.
                once(root, compose, args.target)
            except Waiting:
                pass
            except Exception as error:
                folder = root / ".local/stockpilot-cd"
                folder.mkdir(parents=True, exist_ok=True)
                # No request headers, credentials, raw HTTP bodies or Compose config in logs.
                with (folder / "agent-errors.jsonl").open("a", encoding="utf-8") as output:
                    output.write(json.dumps({"at": utc(), "error": str(error) if isinstance(error, Rejected) else type(error).__name__}) + "\n")
            time.sleep(args.interval)
    elif args.action == "once":
        print(json.dumps(once(root, compose, args.target), ensure_ascii=False))
    else:
        if args.action == "rollback":
            publications, deployment = services(root, compose, args.target)
        else:
            deployment = Deployment(root, compose, None, args.target)
        with process_lock(deployment.folder):
            if args.action == "status":
                result = {"url": "http://localhost:" + str(deployment.port), "state": deployment.state(), "project": deployment.project}
                deployment.guard()
            elif args.action == "rollback":
                result = deployment.rollback(publications)
            elif args.action == "resume":
                result = deployment.resume()
            elif args.action == "start":
                result = deployment.start()
            else:
                result = deployment.stop()
            print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Waiting as error:
        if sys.stdout:
            print(str(error))
    except (Rejected, urllib.error.URLError, ValueError, KeyError, OSError) as error:
        if sys.stderr:
            print("Local CD refused: " + (str(error) if isinstance(error, Rejected) else type(error).__name__), file=sys.stderr)
        raise SystemExit(1)

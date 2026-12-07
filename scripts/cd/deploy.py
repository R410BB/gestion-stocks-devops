"""Fixed isolated Compose target, backups, health gates and data-preserving rollback."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from .trust import HIDDEN_PROCESS, Rejected, Release, registry_check, require

POSTGRES_IMAGE = "postgres:17-alpine@sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73"


def utc():
    return datetime.now(timezone.utc).isoformat()


def private_write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".writing-")
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
        output.write(value)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def write_json(path, value):
    private_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def migration_manifest(jar):
    manifest = {}
    with zipfile.ZipFile(jar) as archive:
        for entry in archive.infolist():
            if not entry.filename.startswith("BOOT-INF/classes/db/migration/") or entry.is_dir():
                continue
            require(bool(re.fullmatch(r"BOOT-INF/classes/db/migration/V[0-9]+__[A-Za-z0-9_]+\.sql", entry.filename)), "Unsupported migration format; automatic deployment refused")
            name = entry.filename.rsplit("/", 1)[1]
            require(entry.file_size <= 1_000_000 and name not in manifest, "Oversized or duplicate migration")
            manifest[name] = hashlib.sha256(archive.read(entry).replace(b"\r\n", b"\n")).hexdigest()
    require(bool(manifest) and len(manifest) <= 100, "Expected versioned SQL migrations missing")
    return manifest


@contextmanager
def process_lock(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "controller.lock").open("a+b") as handle:
        if os.fstat(handle.fileno()).st_size == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Rejected("Another local CD operation is running") from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


class Deployment:
    def __init__(self, workspace, compose_file, package_api, target="academic"):
        require(target in ("academic", "exercise"), "Unknown CD target")
        self.workspace, self.compose_file = Path(workspace).resolve(), Path(compose_file).resolve()
        self.project = "stockpilot-cd" if target == "academic" else "stockpilot-cd-exercise"
        self.port = 18083 if target == "academic" else 18084
        self.exercise = target == "exercise"
        self.folder = self.workspace / ".local" / self.project
        self.folder.mkdir(parents=True, exist_ok=True)
        require(self.folder.resolve().is_relative_to(self.workspace / ".local"), "Runtime folder outside workspace")
        self.package_api = package_api
        self.credentials_path = self.folder / "credentials.json"
        if not self.credentials_path.exists():
            # Never adopt a pre-existing project/volume under a newly generated identity.
            for kind in ("container", "volume", "network"):
                require(not self.command(["docker", kind, "ls", "-q", "--filter", "label=com.docker.compose.project=" + self.project]).strip(), "Refusing to adopt pre-existing CD resources without credentials")
            write_json(self.credentials_path, {"project": self.project, "port": self.port,
                "installation_id": uuid.uuid4().hex, "db_password": secrets.token_urlsafe(32),
                "username": "cd-admin", "password": secrets.token_urlsafe(24)})
        self.credentials = json.loads(self.credentials_path.read_text(encoding="utf-8"))
        require(self.credentials.get("project") == self.project and self.credentials.get("port") == self.port and self.credentials.get("username") == "cd-admin", "CD credentials target mismatch")
        require(bool(re.fullmatch(r"[0-9a-f]{32}", self.credentials.get("installation_id", ""))), "Invalid installation identity")
        require(all(bool(re.fullmatch(r"[A-Za-z0-9_-]{32,80}", self.credentials.get(k, ""))) for k in ("password", "db_password")), "Invalid private runtime secrets")

    def command(self, arguments, **kwargs):
        operation = kwargs.pop("operation", " ".join(arguments[:2]))
        kwargs.setdefault("creationflags", HIDDEN_PROCESS)
        try:
            result = subprocess.run(arguments, cwd=self.workspace, capture_output=True, timeout=kwargs.pop("timeout", 700), **kwargs)
        except (OSError, subprocess.TimeoutExpired):
            raise Rejected("Local Docker operation unavailable or timed out") from None
        require(result.returncode == 0, "Local Docker operation failed (" + operation + ", exit " + str(result.returncode) + ")")
        return result.stdout

    def event(self, kind, **data):
        entry = dict(at=utc(), event=kind, **data)
        with (self.folder / "events.jsonl").open("a", encoding="utf-8") as output:
            output.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def state(self):
        path = self.folder / "state.json"
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"current": None, "previous": None, "blocked_runs": [], "deployments": 0}
        for key in ("current", "previous"):
            if state.get(key):
                Release.from_dict(state[key]["release"])
        return state

    def save(self, state):
        write_json(self.folder / "state.json", state)

    def guard(self):
        context = json.loads(self.command(["docker", "context", "inspect"]))[0]
        endpoint = os.environ.get("DOCKER_HOST") or context["Endpoints"]["docker"]["Host"]
        require(endpoint.startswith(("npipe:", "unix:")), "Remote Docker engines refused")
        identity = self.credentials["installation_id"]
        for kind in ("container", "volume", "network"):
            identifiers = self.command(["docker", kind, "ls", "-q", "--filter", "label=com.docker.compose.project=" + self.project]).decode().split()
            for identifier in identifiers:
                value = json.loads(self.command(["docker", kind, "inspect", identifier]))[0]
                labels = value["Config"]["Labels"] if kind == "container" else value.get("Labels", {})
                require(labels.get("com.docker.compose.project") == self.project, "Resource project mismatch")
                require(labels.get("io.stockpilot.installation") == identity and labels.get("io.stockpilot.environment") == "academic-cd", "Resource belongs to another installation")
        for name in (self.project + "_application", self.project + "_database"):
            identifiers = self.command(["docker", "network", "ls", "-q", "--filter", "name=^" + name + "$"]).decode().split()
            for identifier in identifiers:
                labels = json.loads(self.command(["docker", "network", "inspect", identifier]))[0].get("Labels", {})
                require(labels.get("io.stockpilot.installation") == identity, "Network name already owned by another installation")
        volume = self.project + "_postgres_data"
        existing = self.command(["docker", "volume", "ls", "-q", "--filter", "name=^" + volume + "$"]).decode().split()
        if existing:
            labels = json.loads(self.command(["docker", "volume", "inspect", volume]))[0].get("Labels", {})
            require(labels.get("io.stockpilot.installation") == identity, "CD volume name already owned by another installation")

    def environment_file(self, release, name):
        Release.from_dict(release.dictionary())
        values = {"CD_BACKEND_IMAGE": release.images["backend"], "CD_FRONTEND_IMAGE": release.images["frontend"],
            "CD_PORT": str(self.port), "CD_INSTALLATION_ID": self.credentials["installation_id"],
            "CD_DB_PASSWORD": self.credentials["db_password"], "CD_ADMIN_PASSWORD": self.credentials["password"]}
        path = self.folder / name
        private_write(path, "\n".join(key + "=" + value for key, value in values.items()) + "\n")
        return path

    def compose(self, envfile, *arguments, fault=False):
        require(not fault or self.exercise, "Fault injection forbidden on academic deployment")
        environment = os.environ.copy()
        for key in list(environment):
            if key.startswith("CD_") or key in ("COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "COMPOSE_PROFILES"):
                environment.pop(key)
        command = ["docker", "compose", "-p", self.project, "--env-file", str(envfile), "-f", str(self.compose_file)]
        if fault:
            override = self.folder / "exercise-fault.json"
            write_json(override, {"services": {"backend": {"environment": {"PORT": "18099"}}}})
            command += ["-f", str(override)]
        return self.command(command + list(arguments), env=environment, operation="compose " + arguments[0])

    def validate_config(self, envfile, release, fault=False):
        config = json.loads(self.compose(envfile, "config", "--format", "json", fault=fault))
        require(config["name"] == self.project and set(config["services"]) == {"postgres", "backend", "frontend"}, "Unexpected Compose project/services")
        services = config["services"]
        require(services["postgres"]["image"] == POSTGRES_IMAGE, "Unexpected PostgreSQL image")
        require(config["volumes"]["postgres_data"]["name"] == self.project + "_postgres_data" and not config["volumes"]["postgres_data"].get("external"), "Unexpected CD volume")
        require(services["postgres"]["environment"]["POSTGRES_DB"] == "stockpilot_cd" and services["postgres"]["environment"]["POSTGRES_USER"] == "cd_user", "Unexpected database identity")
        require(services["postgres"]["volumes"][0]["source"] == "postgres_data" and services["postgres"]["volumes"][0]["target"] == "/var/lib/postgresql/data", "Unexpected database mount")
        for service in ("backend", "frontend"):
            value = services[service]
            require(value["image"] == release.images[service] and not value.get("build") and not value.get("volumes"), "Unexpected application image, build or host mount")
            require(value.get("read_only") is True and value.get("cap_drop") == ["ALL"], "Application isolation missing")
            expected_tmpfs = ["/tmp:size=100m,mode=1777"] if service == "backend" else ["/tmp:size=64m,mode=1777", "/var/lib/nginx/tmp:size=32m,mode=1777"]
            require(value.get("tmpfs") == expected_tmpfs, "Invalid application temporary filesystem")
        require(services["frontend"].get("command") == ["nginx", "-e", "/dev/stderr", "-g", "daemon off;"] and not services["backend"].get("command"), "Unexpected application command")
        for service in services.values():
            require(not any(service.get(key) for key in ("privileged", "network_mode", "extra_hosts", "links", "external_links", "devices")), "Unexpected privileged resource")
            require(service["labels"].get("io.stockpilot.installation") == self.credentials["installation_id"], "Installation label mismatch")
        require(not services["postgres"].get("ports") and not services["backend"].get("ports"), "Database/backend ports must remain private")
        ports = services["frontend"]["ports"]
        require(len(ports) == 1 and ports[0]["host_ip"] == "127.0.0.1" and str(ports[0]["published"]) == str(self.port) and ports[0]["target"] == 8080, "Only expected loopback frontend port allowed")
        backend = services["backend"]["environment"]
        require(backend["DB_URL"] == "jdbc:postgresql://postgres:5432/stockpilot_cd" and backend["DB_USERNAME"] == "cd_user" and backend["SPRING_PROFILES_ACTIVE"] == "dev", "Unexpected backend/database configuration")
        expected_schema = {"SPRING_JPA_HIBERNATE_DDL_AUTO": "validate", "SPRING_SQL_INIT_MODE": "never",
            "SPRING_FLYWAY_LOCATIONS": "classpath:db/migration", "SPRING_FLYWAY_BASELINE_ON_MIGRATE": "false", "SPRING_FLYWAY_CLEAN_DISABLED": "true"}
        require(all(backend.get(key) == value for key, value in expected_schema.items()), "Schema safety configuration missing")
        require(backend.get("PORT") == ("18099" if fault else None), "Unexpected backend port override")
        require(set(config["networks"]) == {"database", "application"} and config["networks"]["database"]["internal"] is True, "Unexpected networks")
        for key, network in config["networks"].items():
            require(network["name"] == self.project + "_" + key and not network.get("external"), "Shared/foreign network refused")

    def migrations(self, image):
        container = self.command(["docker", "create", "--network", "none", "--label", "io.stockpilot.cd-inspection=true", image]).decode().strip()
        jar = self.folder / "candidate.jar"
        try:
            self.command(["docker", "cp", container + ":/app/app.jar", str(jar)])
            return migration_manifest(jar)
        finally:
            self.command(["docker", "rm", container])
            jar.unlink(missing_ok=True)

    def prepare(self, release):
        self.guard()
        registry_check(release, self.package_api)
        for image in release.images.values():
            self.command(["docker", "pull", image])
            details = json.loads(self.command(["docker", "image", "inspect", image]))[0]
            require(details["Config"]["Labels"].get("org.opencontainers.image.revision") == release.revision, "Downloaded image revision mismatch")
            require(details["Config"].get("User") not in (None, "", "root", "0"), "Application images must run without root")
        return self.migrations(release.images["backend"])

    def backup(self, envfile):
        ids = self.compose(envfile, "ps", "-q", "postgres").decode().strip()
        if not ids:
            return None
        self.guard()
        folder = self.folder / "backups"
        folder.mkdir(exist_ok=True)
        path = folder / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(3) + ".dump")
        with path.open("xb") as output:
            if os.name != "nt":
                path.chmod(0o600)
            result = subprocess.run(["docker", "exec", ids, "pg_dump", "-U", "cd_user", "-d", "stockpilot_cd", "--format=custom", "--no-owner"], stdout=output, stderr=subprocess.PIPE, timeout=120, creationflags=HIDDEN_PROCESS)
        require(result.returncode == 0 and path.stat().st_size > 0, "Pre-deployment backup failed")
        with path.open("rb") as source:
            result = subprocess.run(["docker", "exec", "-i", ids, "pg_restore", "--list"], stdin=source, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60, creationflags=HIDDEN_PROCESS)
        require(result.returncode == 0, "Backup archive validation failed")
        return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}

    def health(self, envfile):
        self.guard()
        for service in ("postgres", "backend", "frontend"):
            identifier = self.compose(envfile, "ps", "-q", service).decode().strip()
            require(bool(identifier), "Missing CD service")
            container = json.loads(self.command(["docker", "inspect", identifier]))[0]
            require(container["State"]["Health"]["Status"] == "healthy", "Unhealthy CD service")
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        base = "http://127.0.0.1:" + str(self.port)
        with opener.open(base, timeout=30) as response:
            require("StockPilot" in response.read().decode(), "Frontend response invalid")
        with opener.open(base + "/api/auth/csrf", timeout=30) as response:
            csrf = json.load(response)
        request = urllib.request.Request(base + "/api/auth/login", method="POST",
            data=urllib.parse.urlencode({"username": "cd-admin", "password": self.credentials["password"]}).encode(),
            headers={csrf["headerName"]: csrf["token"], "Content-Type": "application/x-www-form-urlencoded"})
        with opener.open(request, timeout=30) as response:
            require(response.status == 200, "CD login failed")
        with opener.open(base + "/api/dashboard", timeout=30) as response:
            require(response.status == 200, "CD dashboard unavailable")
        with opener.open(base + "/api/auth/csrf", timeout=30) as response:
            csrf = json.load(response)
        request = urllib.request.Request(base + "/api/auth/logout", method="POST", data=b"", headers={csrf["headerName"]: csrf["token"]})
        with opener.open(request, timeout=30) as response:
            require(response.status == 204, "CD logout failed")

    def deploy(self, release, fault=False, rollback=False):
        require(not fault or self.exercise, "Failure drill limited to exercise target")
        state = self.state()
        if not rollback and (release.run_id in state["blocked_runs"] or (state["current"] and state["current"]["release"]["run_id"] == release.run_id)):
            return self.event("unchanged", run_id=release.run_id, blocked=release.run_id in state["blocked_runs"])
        schema = self.prepare(release)
        old = state["current"]
        if old and old["schema"] != schema:
            state["blocked_runs"] = sorted(set(state["blocked_runs"] + [release.run_id]))
            self.save(state)
            self.event("schema_blocked", run_id=release.run_id)
            raise Rejected("SQL migrations changed: automatic deployment/rollback refused; plan migration on a copy")
        candidate = self.environment_file(release, "candidate.env")
        self.validate_config(candidate, release, fault=fault)
        backup = self.backup(candidate)
        self.event("deploying", run_id=release.run_id, revision=release.revision, backup=backup)
        try:
            self.compose(candidate, "pull", "postgres")
            self.compose(candidate, "up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "35" if fault else "300", fault=fault)
            self.health(candidate)
        except (Rejected, urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as error:
            if old:
                previous = Release.from_dict(old["release"])
                previous_env = self.environment_file(previous, "recovery.env")
                self.validate_config(previous_env, previous)
                try:
                    self.compose(previous_env, "up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "300")
                    self.health(previous_env)
                except (Rejected, urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
                    state["blocked_runs"] = sorted(set(state["blocked_runs"] + [release.run_id]))
                    self.save(state)
                    self.event("recovery_failed", run_id=release.run_id)
                    raise Rejected("Candidate and automatic recovery failed; database retained; inspect local CD services") from None
                state["blocked_runs"] = sorted(set(state["blocked_runs"] + [release.run_id]))
                self.save(state)
                self.event("automatic_rollback", failed_run=release.run_id, restored_run=previous.run_id, backup=backup)
                raise Rejected("Candidate unhealthy; previous version restored automatically; failed publication held") from None
            self.compose(candidate, "stop", "backend", "frontend")
            state["blocked_runs"] = sorted(set(state["blocked_runs"] + [release.run_id]))
            self.save(state)
            raise Rejected("First deployment failed; application stopped and new CD database retained") from error
        state["previous"] = old
        state["current"] = {"release": release.dictionary(), "schema": schema, "deployed_at": utc(), "backup": backup}
        state["deployments"] += 1
        if rollback and old:
            state["blocked_runs"] = sorted(set(state["blocked_runs"] + [old["release"]["run_id"]]))
        self.environment_file(release, "active.env")
        self.save(state)
        return self.event("rolled_back" if rollback else "deployed", run_id=release.run_id, revision=release.revision, url="http://localhost:" + str(self.port), backup=backup)

    def rollback(self, publications):
        state = self.state()
        require(bool(state["previous"]), "No previous healthy version available")
        previous = Release.from_dict(state["previous"]["release"])
        validated = publications.release(previous.run_id, require_latest=False)
        require(previous == validated, "Previous publication changed")
        return self.deploy(previous, rollback=True)

    def resume(self):
        state = self.state()
        state["blocked_runs"] = []
        self.save(state)
        return self.event("resumed")

    def stop(self):
        self.guard()
        state = self.state()
        require(bool(state["current"]), "No CD deployment configured")
        envfile = self.environment_file(Release.from_dict(state["current"]["release"]), "active.env")
        self.compose(envfile, "stop")
        return self.event("stopped")

    def start(self):
        """Restart the last locally validated images without downloading anything."""
        self.guard()
        state = self.state()
        require(bool(state["current"]), "No locally validated deployment available")
        release = Release.from_dict(state["current"]["release"])
        for image in release.images.values():
            details = json.loads(self.command(["docker", "image", "inspect", image]))[0]
            require(details["Config"]["Labels"].get("org.opencontainers.image.revision") == release.revision, "Cached image revision mismatch")
        envfile = self.environment_file(release, "active.env")
        self.validate_config(envfile, release)
        self.compose(envfile, "up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "300")
        self.health(envfile)
        return self.event("started", run_id=release.run_id)

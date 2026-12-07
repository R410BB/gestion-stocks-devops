import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cd.deploy import Deployment, POSTGRES_IMAGE, migration_manifest, process_lock
from cd.trust import (CI_JOBS, OWNER_ID, REPOSITORY, REPOSITORY_ID, Publications,
                      Rejected, Release, SafeRedirect, read_report, validate_images, validate_report)


def release(number=1):
    return Release(number, number, 1, str(number) * 40, {
        service: "ghcr.io/" + REPOSITORY.lower() + "-" + service + "@sha256:" + str(number) * 64
        for service in ("backend", "frontend")})


def report(run):
    value = release()
    return {"passed": True, "anonymous_pull_denied": True, "authenticated_pull": True,
            "compose_start": True, "login_dashboard_logout": True, "revision": value.revision,
            "images": value.images, "project": f"stockpilot-publication-{run['id']}-{run['run_attempt']}",
            "packages": {service: {"name": "gestion-stocks-devops-" + service, "visibility": "private"}
                         for service in ("backend", "frontend")}}


def zip_report(value, name="result.json"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, json.dumps(value))
    raw = data.getvalue()
    return raw, "sha256:" + hashlib.sha256(raw).hexdigest()


class ArtifactSecurityTest(unittest.TestCase):
    def setUp(self):
        self.run = {"id": 1, "head_sha": release().revision, "run_number": 1, "run_attempt": 1}

    def test_validated_report_is_data_only(self):
        raw, digest = zip_report(report(self.run))
        self.assertEqual(validate_report(read_report(raw, digest), self.run), release())

    def test_checksum_and_zip_content_fail_closed(self):
        for name in ("../result.json", "scripts/deploy.py", "nested/result.json"):
            with self.subTest(name=name):
                raw, digest = zip_report(report(self.run), name)
                with self.assertRaises(Rejected):
                    read_report(raw, digest)
        raw, digest = zip_report(report(self.run))
        with self.assertRaises(Rejected):
            read_report(raw + b"tampered", digest)
        raw, digest = zip_report({"oversized": "x" * 20000})
        with self.assertRaises(Rejected):
            read_report(raw, digest)

    def test_foreign_mutable_or_injected_images_refused(self):
        for image in ("backend:latest", "ghcr.io/attacker/backend@sha256:" + "1" * 64,
                      release().images["backend"] + "; calc.exe", release().images["backend"].replace("@", ":")):
            with self.subTest(image=image):
                images = dict(release().images, backend=image)
                with self.assertRaises(Rejected):
                    validate_images(images, release().revision)

    def test_wrong_revision_public_packages_and_incomplete_recipe_refused(self):
        changes = (lambda r: r.update(revision="2" * 40),
                   lambda r: r["packages"]["backend"].update(visibility="public"),
                   lambda r: r.update(compose_start=1),
                   lambda r: r.update(project="stockpilot-validation"))
        for change in changes:
            value = report(self.run)
            change(value)
            with self.assertRaises(Rejected):
                validate_report(value, self.run)

    def test_redirect_drops_authorization_and_refuses_foreign_host(self):
        import urllib.request
        request = urllib.request.Request("https://api.github.com/artifact", headers={"Authorization": "Bearer synthetic-token"})
        redirected = SafeRedirect().redirect_request(request, None, 302, "Found", {}, "https://results.blob.core.windows.net/report")
        self.assertIsNone(redirected.get_header("Authorization"))
        with self.assertRaises(Rejected):
            SafeRedirect().redirect_request(request, None, 302, "Found", {}, "https://attacker.example/report")


class PublicationTrustTest(unittest.TestCase):
    def setUp(self):
        self.base = "/repos/" + REPOSITORY
        run = {"id": 1, "head_sha": release().revision, "run_number": 1, "run_attempt": 1,
               "repository": {"id": REPOSITORY_ID}, "head_repository": {"id": REPOSITORY_ID},
               "head_branch": "main", "path": ".github/workflows/publish.yml", "event": "workflow_dispatch",
               "actor": {"id": OWNER_ID}, "status": "completed", "conclusion": "success"}
        raw, digest = zip_report(report(run))
        def jobs(names):
            return {"total_count": len(names), "jobs": [{"name": name, "status": "completed", "conclusion": "success"} for name in names]}
        self.values = {
            self.base + "/actions/runs/1": run,
            self.base + "/branches/main": {"commit": {"sha": release().revision}},
            self.base + "/actions/runs/1/jobs?per_page=100": jobs({"publish"} | {"validation / " + name for name in CI_JOBS}),
            self.base + "/actions/runs/1/approvals": [{"state": "approved", "user": {"id": OWNER_ID}, "environments": [{"name": "publication"}]}],
            self.base + "/actions/workflows/ci.yml/runs?event=push&head_sha=" + release().revision + "&per_page=10": {"workflow_runs": [{"id": 2, "status": "completed", "conclusion": "success"}]},
            self.base + "/actions/runs/2/jobs?per_page=100": jobs(CI_JOBS),
            self.base + "/actions/runs/1/artifacts?name=publication-verification&per_page=100": {"artifacts": [{"id": 3, "name": "publication-verification", "expired": False, "size_in_bytes": len(raw), "digest": digest}]},
        }
        self.api = Mock()
        self.api.read.side_effect = lambda path: copy.deepcopy(self.values[path])
        self.api.bytes.return_value = raw
        self.publications = Publications(self.api)

    def test_complete_approved_main_publication_accepted(self):
        self.assertEqual(self.publications.release(1), release())

    def test_fork_pr_wrong_actor_and_old_main_refused(self):
        run = self.values[self.base + "/actions/runs/1"]
        for field, value in (("head_repository", {"id": 999}), ("event", "pull_request"),
                             ("head_branch", "feature"), ("actor", {"id": 999}), ("conclusion", "failure")):
            original = copy.deepcopy(run)
            run[field] = value
            with self.subTest(field=field), self.assertRaises(Rejected):
                self.publications.release(1)
            run.clear(); run.update(original)
        self.values[self.base + "/branches/main"]["commit"]["sha"] = "2" * 40
        with self.assertRaises(Rejected):
            self.publications.release(1)

    def test_approval_missing_or_wrong_reviewer_refused(self):
        path = self.base + "/actions/runs/1/approvals"
        for approvals in ([], [{"state": "approved", "user": {"id": 999}, "environments": [{"name": "publication"}]}]):
            self.values[path] = approvals
            with self.assertRaises(Rejected):
                self.publications.release(1)

    def test_any_failed_ci_job_or_expired_artifact_refused(self):
        jobs = self.values[self.base + "/actions/runs/2/jobs?per_page=100"]["jobs"]
        jobs[0]["conclusion"] = "failure"
        with self.assertRaises(Rejected):
            self.publications.release(1)
        jobs[0]["conclusion"] = "success"
        artifacts = self.values[self.base + "/actions/runs/1/artifacts?name=publication-verification&per_page=100"]["artifacts"]
        artifacts[0]["expired"] = True
        with self.assertRaises(Rejected):
            self.publications.release(1)


class ComposeGuardTest(unittest.TestCase):
    def setUp(self):
        self.deployment = Deployment.__new__(Deployment)
        self.deployment.project = "stockpilot-cd"
        self.deployment.port = 18083
        self.deployment.credentials = {"installation_id": "1" * 32}
        labels = {"io.stockpilot.installation": "1" * 32}
        services = {name: {"image": image, "labels": labels.copy(), "read_only": True, "cap_drop": ["ALL"]} for name, image in release().images.items()}
        services["backend"]["tmpfs"] = ["/tmp:size=100m,mode=1777"]
        services["frontend"]["tmpfs"] = ["/tmp:size=64m,mode=1777", "/var/lib/nginx/tmp:size=32m,mode=1777"]
        services["frontend"]["command"] = ["nginx", "-e", "/dev/stderr", "-g", "daemon off;"]
        services["backend"]["environment"] = {"DB_URL": "jdbc:postgresql://postgres:5432/stockpilot_cd", "DB_USERNAME": "cd_user", "SPRING_PROFILES_ACTIVE": "dev"}
        services["backend"]["environment"].update({"SPRING_JPA_HIBERNATE_DDL_AUTO": "validate", "SPRING_SQL_INIT_MODE": "never", "SPRING_FLYWAY_LOCATIONS": "classpath:db/migration", "SPRING_FLYWAY_BASELINE_ON_MIGRATE": "false", "SPRING_FLYWAY_CLEAN_DISABLED": "true"})
        services["frontend"]["ports"] = [{"host_ip": "127.0.0.1", "published": "18083", "target": 8080}]
        services["postgres"] = {"image": POSTGRES_IMAGE, "labels": labels.copy(), "environment": {"POSTGRES_DB": "stockpilot_cd", "POSTGRES_USER": "cd_user"}, "volumes": [{"source": "postgres_data", "target": "/var/lib/postgresql/data"}]}
        self.config = {"name": "stockpilot-cd", "services": services, "volumes": {"postgres_data": {"name": "stockpilot-cd_postgres_data"}}, "networks": {"database": {"name": "stockpilot-cd_database", "internal": True}, "application": {"name": "stockpilot-cd_application"}}}
        self.deployment.compose = Mock(side_effect=lambda *a, **k: json.dumps(self.config).encode())

    def test_isolated_config_accepted(self):
        self.deployment.validate_config("private.env", release())

    def test_shared_data_host_mounts_ports_builds_and_privileges_refused(self):
        mutations = [lambda c: c["volumes"]["postgres_data"].update(name="stockpilot-validation_postgres_data"),
                     lambda c: c["services"]["frontend"]["ports"][0].update(host_ip="0.0.0.0"),
                     lambda c: c["services"]["backend"].update(volumes=[{"source": "/var/run/docker.sock"}]),
                     lambda c: c["services"]["backend"].update(build={"context": "."}),
                     lambda c: c["services"]["backend"].update(privileged=True),
                     lambda c: c["services"]["backend"]["environment"].update(DB_URL="jdbc:postgresql://host.docker.internal/old"),
                     lambda c: c["networks"]["application"].update(external=True),
                     lambda c: c["services"]["backend"].update(tmpfs=["mode=1777"])]
        original = copy.deepcopy(self.config)
        for mutate in mutations:
            self.config = copy.deepcopy(original)
            mutate(self.config)
            with self.assertRaises(Rejected):
                self.deployment.validate_config("private.env", release())


class RecoveryTest(unittest.TestCase):
    def controller(self):
        controller = Deployment.__new__(Deployment)
        controller.exercise = True
        controller.port = 18084
        controller.folder = Path("unused-test-folder")
        controller.state = Mock(return_value={"current": {"release": release().dictionary(), "schema": {"V1.sql": "checksum"}}, "previous": None, "blocked_runs": [], "deployments": 1})
        controller.prepare = Mock(return_value={"V1.sql": "checksum"})
        controller.environment_file = Mock(side_effect=lambda rel, name: Path(name))
        controller.validate_config = Mock()
        controller.backup = Mock(return_value={"file": "backup.dump"})
        controller.event = Mock()
        controller.save = Mock()
        controller.health = Mock()
        controller.compose = Mock(return_value=b"")
        return controller

    def test_schema_change_never_reaches_database_or_compose_up(self):
        controller = self.controller()
        controller.prepare.return_value = {"V2.sql": "changed"}
        with self.assertRaises(Rejected):
            controller.deploy(release(2))
        controller.compose.assert_not_called()
        controller.backup.assert_not_called()

    def test_unhealthy_candidate_restores_old_images_and_holds_failed_release(self):
        controller = self.controller()
        def compose(env, *args, **kwargs):
            if args[0] == "up" and env.name == "candidate.env":
                raise Rejected("Unhealthy exercise candidate")
            return b""
        controller.compose.side_effect = compose
        with self.assertRaisesRegex(Rejected, "restored automatically"):
            controller.deploy(release(2), fault=True)
        state = controller.save.call_args.args[0]
        self.assertEqual(state["current"]["release"]["run_id"], 1)
        self.assertEqual(state["blocked_runs"], [2])
        self.assertTrue(any(call.args[0].name == "recovery.env" and call.args[1] == "up" for call in controller.compose.call_args_list))
        self.assertFalse(any("down" in call.args or "restore" in call.args for call in controller.compose.call_args_list))

    def test_current_or_held_release_is_idempotent(self):
        controller = self.controller()
        controller.deploy(release())
        controller.prepare.assert_not_called()
        controller.compose.assert_not_called()

    def test_fault_injection_refused_on_real_academic_target(self):
        controller = self.controller()
        controller.exercise = False
        with self.assertRaises(Rejected):
            controller.deploy(release(2), fault=True)
        controller.prepare.assert_not_called()


class LocalControllerTest(unittest.TestCase):
    def test_unversioned_repeatable_or_java_migration_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as temporary:
            jar = Path(temporary) / "candidate.jar"
            for extra in (None, "R__repeatable.sql", "V3__JavaMigration.class", "nested/V3__extra.sql"):
                with zipfile.ZipFile(jar, "w") as archive:
                    archive.writestr("BOOT-INF/classes/db/migration/V1__initial.sql", "CREATE TABLE example(id bigint);")
                    if extra:
                        archive.writestr("BOOT-INF/classes/db/migration/" + extra, "unsupported")
                if extra:
                    with self.assertRaises(Rejected):
                        migration_manifest(jar)
                else:
                    self.assertEqual(set(migration_manifest(jar)), {"V1__initial.sql"})

    def test_concurrent_operation_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            with process_lock(Path(temporary)):
                with self.assertRaises(Rejected):
                    with process_lock(Path(temporary)):
                        self.fail("Concurrent controller entered critical section")

    def test_installed_snapshot_modification_refused(self):
        import local_cd
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            installed = root / ".local/cd-agent/installed"
            installed.mkdir(parents=True)
            entry = installed / "runner.py"
            entry.write_text("# reviewed controller\n")
            compose = installed / "compose.cd.yml"
            compose.write_text("# reviewed compose\n")
            hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (entry, compose)}
            (installed / "installation.json").write_text(json.dumps({"workspace": str(root), "files": hashes}))
            with patch.object(local_cd, "__file__", str(entry)):
                self.assertTrue(local_cd.context()[2])
                compose.write_text("# changed after review\n")
                with self.assertRaises(Rejected):
                    local_cd.context()


if __name__ == "__main__":
    unittest.main()

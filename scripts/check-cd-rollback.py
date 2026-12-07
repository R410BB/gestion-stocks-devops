"""Real unhealthy-candidate drill on stockpilot-cd-exercise only (port 18084)."""
import argparse
import http.cookiejar
import json
from pathlib import Path
import sys
import urllib.parse
import urllib.request
from cd.deploy import Deployment, process_lock, write_json
from cd.trust import GitHubRead, Publications, Rejected, github_credential, package_credential, require


def session(deployment):
    base = "http://127.0.0.1:" + str(deployment.port)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(method, path, value=None):
        headers = {}
        if method != "GET":
            with opener.open(base + "/api/auth/csrf", timeout=30) as response:
                csrf = json.load(response)
            headers[csrf["headerName"]] = csrf["token"]
        if path == "/api/auth/login":
            data = urllib.parse.urlencode(value).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(value).encode() if value is not None else (b"" if method != "GET" else None)
            headers["Content-Type"] = "application/json"
        with opener.open(urllib.request.Request(base + path, method=method, data=data, headers=headers), timeout=30) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    request("POST", "/api/auth/login", {"username": "cd-admin", "password": deployment.credentials["password"]})
    return request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-run", type=int, required=True)
    parser.add_argument("--candidate-run", type=int, required=True)
    args = parser.parse_args()
    require(args.baseline_run != args.candidate_run, "Two distinct successful publications required")
    root = Path(__file__).resolve().parents[1]
    publications = Publications(GitHubRead(github_credential(root)))
    baseline = publications.release(args.baseline_run, require_latest=False)
    candidate = publications.release(args.candidate_run)
    deployment = Deployment(root, root / "compose.cd.yml", GitHubRead(package_credential()), "exercise")
    with process_lock(deployment.folder):
        try:
            deployment.resume()
            result = deployment.deploy(baseline)
            if result["event"] == "unchanged":
                # The previous drill deliberately stopped these services.
                deployment.start()
            request = session(deployment)
            reference = "CD-ROLLBACK-" + str(candidate.run_id)
            products = request("GET", "/api/produits/page?q=" + reference)["content"]
            if not products:
                request("POST", "/api/produits", {"nom": "Temoin de conservation CD", "reference": reference,
                    "description": "Uniquement dans la base d'exercice rollback", "prix": 19.95,
                    "quantite": 7, "seuilAlerte": 2})
            before = request("GET", "/api/produits/page?q=" + reference)["content"]
            request("POST", "/api/auth/logout")
            require(len(before) == 1 and before[0]["quantite"] == 7, "Exercise data invalid")
            try:
                deployment.deploy(candidate, fault=True)
                raise Rejected("Injected unhealthy candidate unexpectedly passed")
            except Rejected as error:
                require("restored automatically" in str(error), "Automatic rollback did not complete")
            state = deployment.state()
            require(state["current"]["release"]["run_id"] == baseline.run_id and candidate.run_id in state["blocked_runs"], "Rollback state/hold incorrect")
            request = session(deployment)
            after = request("GET", "/api/produits/page?q=" + reference)["content"]
            request("POST", "/api/auth/logout")
            require(before == after, "Exercise product changed during rollback")
            deployment.health(deployment.folder / "recovery.env")
            write_json(deployment.folder / "rollback-drill.json", {"passed": True, "project": deployment.project,
                "baseline_run": baseline.run_id, "unhealthy_candidate_run": candidate.run_id,
                "restored_run": state["current"]["release"]["run_id"], "product_preserved": True,
                "quantity": 7, "failed_release_held": True, "database_restored_or_deleted": False})
            print("Real automatic rollback passed: unhealthy candidate refused, baseline healthy, product/quantity preserved.")
        finally:
            if deployment.state()["current"]:
                deployment.stop()


if __name__ == "__main__":
    main()

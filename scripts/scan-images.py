"""Analyse des images OS et de toutes les dépendances Maven résolues (SBOM CycloneDX).
Exécuter backend/mvnw verify avant ce script. Aucun secret ni identifiant n'est monté.
"""
import json
import pathlib
import subprocess
import sys
sys.stdout.reconfigure(encoding="utf-8")
root = pathlib.Path(__file__).resolve().parents[1]
reports = root / ".local" / "security"
reports.mkdir(parents=True, exist_ok=True)
bom = root / "backend" / "target" / "bom.json"
if not bom.exists():
    raise SystemExit("Générer le SBOM avec backend/mvnw verify avant l'analyse.")
scanner = "ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"
base = ["docker", "run", "--rm", "--mount", "type=bind,source=" + str(reports) + ",target=/reports",
        "--mount", "type=volume,source=stockpilot-trivy-cache,target=/root/.cache"]
common = ["--scanners", "vuln", "--timeout", "15m", "--severity", "HIGH,CRITICAL", "--exit-code", "1", "--format", "json"]
failed = False
jobs = []
for service in ("backend", "frontend"):
    image = sys.argv[1].replace("{service}", service) if len(sys.argv) > 1 else "stockpilot-" + service + ":local"
    # Les JAR sont couverts par le SBOM complet, sans identification heuristique.
    command = base + ["--mount", "type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock",
        scanner, "image", "--pkg-types", "os", "--skip-files", "**/*.jar"] + common + ["--output", "/reports/" + service + ".json", image]
    jobs.append((service, command))
jobs.append(("maven", base + ["--mount", "type=bind,source=" + str(bom) + ",target=/bom.json,readonly",
    scanner, "sbom"] + common + ["--output", "/reports/maven.json", "/bom.json"]))
for name, command in jobs:
    path = reports / (name + ".json")
    if path.exists():
        path.replace(reports / (name + ".previous.json"))
    with (reports / (name + ".log")).open("w", encoding="utf-8") as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
    failed |= result.returncode != 0
    if path.exists():
        findings = [v for r in json.loads(path.read_text(encoding="utf-8")).get("Results", []) for v in r.get("Vulnerabilities", [])]
        print(name + ": " + str(len(findings)) + " vulnérabilité(s) HIGH/CRITICAL", flush=True)
        for v in findings:
            print(v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"], "=>", v.get("FixedVersion", "correctif non disponible"), flush=True)
    else:
        failed = True
        print(name + ": analyse non terminée ; consulter le journal .local/security/" + name + ".log", flush=True)
sys.exit(1 if failed else 0)

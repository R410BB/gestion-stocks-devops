"""Sauvegarde PostgreSQL en lecture seule via le client PostgreSQL 17 conteneurisé.
Configurer PGHOST (host.docker.internal pour le serveur local Windows), PGPORT,
PGDATABASE, PGUSER et PGPASSWORD dans l'environnement, sans les écrire dans Git.
"""
import datetime
import os
import pathlib
import subprocess
import sys
sys.stdout.reconfigure(encoding="utf-8")
required = ["PGHOST", "PGDATABASE", "PGUSER", "PGPASSWORD"]
if any(not os.environ.get(k) for k in required):
    raise SystemExit("Configurer les variables PGHOST, PGDATABASE, PGUSER et PGPASSWORD.")
root = pathlib.Path(__file__).resolve().parents[1]
folder = root / "backups"
folder.mkdir(exist_ok=True)
path = folder / (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".dump")
command = ["docker", "run", "--rm"]
for key in required + ["PGPORT"]:
    if os.environ.get(key):
        command += ["--env", key]
command += ["postgres:17-alpine", "pg_dump", "--format=custom", "--no-owner"]
with path.open("xb") as output:
    if os.name != "nt":
        path.chmod(0o600)
    subprocess.run(command, stdout=output, check=True)
with path.open("rb") as source:
    subprocess.run(["docker", "run", "--rm", "-i", "postgres:17-alpine", "pg_restore", "--list"], stdin=source, stdout=subprocess.DEVNULL, check=True)
print("Archive créée et lisible :", path)
print("Valider aussi une restauration sur une base isolée avant toute migration.")

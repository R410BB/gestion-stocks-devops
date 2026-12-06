"""Pile de validation indépendante. Ne se connecte jamais à la base de développement."""
import os
import pathlib
import secrets
import subprocess
import sys
sys.stdout.reconfigure(encoding="utf-8")

root = pathlib.Path(__file__).resolve().parents[1]
env = root / ".local" / "validation.env"
action = sys.argv[1] if len(sys.argv) > 1 else "up"
if action not in ("up", "down", "status", "logs"):
    raise SystemExit("Usage: python scripts/validation.py [up|down|status|logs]")
if not env.exists():
    if action != "up":
        raise SystemExit("Aucune pile de validation initialisée.")
    env.parent.mkdir(exist_ok=True)
    env.write_text("\n".join([
        "APP_PROFILE=dev", "APP_PORT=18080", "DB_NAME=stockpilot_validation",
        "DB_USERNAME=validation", "DB_PASSWORD=" + secrets.token_urlsafe(32),
        "BOOTSTRAP_ADMIN_USERNAME=validation-admin", "BOOTSTRAP_ADMIN_PASSWORD=" + secrets.token_urlsafe(24),
        "API_DOCS_ENABLED=true",
    ]) + "\n", encoding="utf-8")
    if os.name != "nt":
        env.chmod(0o600)
command = ["docker", "compose", "--project-name", "stockpilot-validation", "--env-file", str(env), "-f", str(root / "compose.yml")]
arguments = {"up": ["up", "--build", "-d", "--wait", "--wait-timeout", "600"], "down": ["down"], "status": ["ps"], "logs": ["logs", "--tail", "100"]}
subprocess.run(command + arguments[action], cwd=root, check=True)
if action == "up":
    print("Validation: http://localhost:18080 ; identifiants dans .local/validation.env (ignoré par Git).")

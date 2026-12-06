"""Environnement de démonstration local, isolé, non destructif et idempotent.

Usage : python scripts/demo.py [up|seed|verify|check-idempotence|status|down] [--build] [--as-of ISO_UTC]
Aucune URL ni connexion PostgreSQL arbitraire n'est acceptée.
"""
import argparse
from datetime import datetime, timezone
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from demo_catalogue import VERSION, build_dataset, digest, statistics

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local" / "demo"
PROJECT = "stockpilot-demo"
DATABASE = "stockpilot_demo"
DB_USER = "demo"
PORT = 18081
URL = f"http://127.0.0.1:{PORT}"
USERS = {"ADMIN": "demo-admin", "GESTIONNAIRE": "demo-gestionnaire", "LECTEUR": "demo-lecteur"}
FIXED = {
    "APP_PROFILE": "dev", "APP_PORT": str(PORT), "DB_NAME": DATABASE, "DB_USERNAME": DB_USER,
    "BOOTSTRAP_ADMIN_USERNAME": USERS["ADMIN"], "API_DOCS_ENABLED": "true",
    "BACKEND_IMAGE": "stockpilot-demo-backend:local", "FRONTEND_IMAGE": "stockpilot-demo-frontend:local",
}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def private_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")

def read_settings(create=False):
    file = LOCAL / "credentials.json"
    if not file.exists():
        require(create, "Démonstration non initialisée : lancer demo.py up.")
        private_json(file, {
            "environment": "demonstration", "project": PROJECT, "database": DATABASE, "port": PORT,
            "db_password": secrets.token_urlsafe(32),
            "users": [{"username": username, "role": role, "password": secrets.token_urlsafe(24)}
                      for role, username in USERS.items()],
        })
    settings = json.loads(file.read_text(encoding="utf-8"))
    require((settings.get("environment"), settings.get("project"), settings.get("database"), settings.get("port"))
            == ("demonstration", PROJECT, DATABASE, PORT), "Fichier local destiné à un autre environnement : refus.")
    require({u["role"]: u["username"] for u in settings["users"]} == USERS, "Comptes locaux inattendus : refus.")
    require(len(settings["users"]) == 3 and all(len(u["password"]) >= 12 for u in settings["users"]),
            "Identifiants locaux incomplets.")
    values = dict(FIXED, DB_PASSWORD=settings["db_password"],
                  BOOTSTRAP_ADMIN_PASSWORD=next(u["password"] for u in settings["users"] if u["role"] == "ADMIN"))
    content = "\n".join(f"{key}={value}" for key, value in values.items()) + "\n"
    env_file = LOCAL / "demo.env"
    if not env_file.exists():
        require(create, "Configuration Compose locale absente.")
        fd = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(content)
    require(env_file.read_text(encoding="utf-8") == content, "Configuration demo.env modifiée : refus de cibler une autre base.")
    return settings, values

def validate_config(config):
    require(config.get("name") == PROJECT, "Projet Compose non autorisé.")
    services = config["services"]
    require(set(services) == {"postgres", "backend", "frontend"}, "Services inattendus.")
    for service in services.values():
        require(service.get("labels", {}).get("io.stockpilot.environment") == "demonstration", "Label démonstration manquant.")
    require(set(config["networks"]) == {"application", "database"}, "Réseau supplémentaire non autorisé.")
    for name, service in services.items():
        wanted = {"database"} if name == "postgres" else {"application", "database"} if name == "backend" else {"application"}
        require(set(service.get("networks", {})) == wanted, "Réseaux de service non isolés.")
        require(not any(service.get(key) for key in ("extra_hosts", "network_mode", "links", "external_links")),
                "Redirection réseau non autorisée.")
    database = services["postgres"]
    require(not database.get("ports") and not services["backend"].get("ports"), "Un port interne est publié.")
    require(database["environment"]["POSTGRES_DB"] == DATABASE and database["environment"]["POSTGRES_USER"] == DB_USER,
            "La cible PostgreSQL n'est pas celle de démonstration.")
    require(database["environment"]["STOCKPILOT_ENVIRONMENT"] == "demonstration", "Marqueur PostgreSQL absent.")
    require(database["volumes"] == [{"type": "volume", "source": "postgres_data",
                                     "target": "/var/lib/postgresql/data", "volume": {}}],
            "Montage PostgreSQL inattendu.")
    require(config["volumes"]["postgres_data"]["name"] == PROJECT + "_postgres_data", "Volume externe ou partagé : refus.")
    require(services["backend"]["environment"]["DB_URL"] == f"jdbc:postgresql://postgres:5432/{DATABASE}",
            "URL backend non autorisée.")
    require(services["backend"]["environment"]["SPRING_PROFILES_ACTIVE"] == "dev", "Profil autre que dev : refus.")
    require(services["backend"]["environment"].get("SERVER_SERVLET_SESSION_COOKIE_NAME") == "STOCKPILOT_DEMO_SESSION", "Cookie de session non isole : refus.")
    require(len(services["frontend"]["ports"]) == 1, "Publication frontend inattendue.")
    port = services["frontend"]["ports"][0]
    require(port.get("host_ip") == "127.0.0.1" and str(port["published"]) == str(PORT) and port["target"] == 8080,
            "La démonstration doit rester sur 127.0.0.1:18081.")
    require(config["networks"]["database"].get("internal") is True, "Réseau base non interne.")
    for name in ("application", "database"):
        require(config["networks"][name]["name"] == PROJECT + "_" + name, "Réseau partagé : refus.")

class DemoEnvironment:
    def __init__(self, create=False):
        self.settings, values = read_settings(create)
        self.environment = dict(os.environ)
        for name in values:
            self.environment.pop(name, None)
        self.environment.pop("COMPOSE_FILE", None)
        self.environment.pop("COMPOSE_PROJECT_NAME", None)
        self.command = ["docker", "compose", "--project-name", PROJECT, "--env-file", str(LOCAL / "demo.env"),
                        "-f", str(ROOT / "compose.yml"), "-f", str(ROOT / "compose.demo.yml")]

    def run(self, args, capture=False, input_text=None):
        return subprocess.run(args, cwd=ROOT, env=self.environment, check=True,
                              input=input_text, text=True, encoding="utf-8",
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.PIPE if capture else None).stdout

    def preflight(self):
        endpoint = self.environment.get("DOCKER_HOST")
        if not endpoint:
            context = self.run(["docker", "context", "show"], True).strip()
            endpoint = json.loads(self.run(["docker", "context", "inspect", context], True))[0]["Endpoints"]["docker"]["Host"]
        require(endpoint.startswith(("npipe://", "unix://")), "Démonstration réservée à un moteur Docker local.")
        config = json.loads(self.run(self.command + ["config", "--format", "json"], True))
        validate_config(config)

    def guard_database(self):
        self.preflight()
        container = self.run(self.command + ["ps", "-q", "postgres"], True).strip()
        require(bool(container) and "\n" not in container, "Un unique PostgreSQL de démonstration doit être démarré.")
        info = json.loads(self.run(["docker", "inspect", container], True))[0]
        labels = info["Config"]["Labels"]
        require(labels.get("com.docker.compose.project") == PROJECT and labels.get("com.docker.compose.service") == "postgres"
                and labels.get("io.stockpilot.environment") == "demonstration", "Conteneur PostgreSQL étranger : refus.")
        mounts = [m for m in info["Mounts"] if m["Destination"] == "/var/lib/postgresql/data"]
        require(len(mounts) == 1 and mounts[0].get("Name") == PROJECT + "_postgres_data", "Volume non réservé à la démonstration.")
        for service in ("backend", "frontend"):
            identifier = self.run(self.command + ["ps", "-q", service], True).strip()
            require(bool(identifier) and "\n" not in identifier, "Service de démonstration absent : " + service)
            actual = json.loads(self.run(["docker", "inspect", identifier], True))[0]
            service_labels = actual["Config"]["Labels"]
            require(service_labels.get("com.docker.compose.project") == PROJECT
                    and service_labels.get("com.docker.compose.service") == service
                    and service_labels.get("io.stockpilot.environment") == "demonstration",
                    "Service API étranger : refus.")
            if service == "backend":
                variables = dict(value.split("=", 1) for value in actual["Config"]["Env"])
                require(variables.get("DB_URL") == f"jdbc:postgresql://postgres:5432/{DATABASE}"
                        and variables.get("DB_USERNAME") == DB_USER
                        and variables.get("SPRING_PROFILES_ACTIVE") == "dev"
                        and variables.get("SERVER_SERVLET_SESSION_COOKIE_NAME") == "STOCKPILOT_DEMO_SESSION",
                        "Le backend réel ne cible pas la démonstration isolée.")
            else:
                bindings = actual["NetworkSettings"]["Ports"].get("8080/tcp", [])
                require(bindings == [{"HostIp": "127.0.0.1", "HostPort": str(PORT)}],
                        "Le port API réel n'est pas celui de démonstration.")
        require(self.sql("SELECT current_database() || ':' || current_user;").strip() == DATABASE + ":" + DB_USER,
                "Identité SQL non autorisée.")

    def sql(self, statement):
        return self.run(self.command + ["exec", "-T", "-e", "PGCLIENTENCODING=UTF8", "postgres",
                        "psql", "-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-U", DB_USER, "-d", DATABASE],
                        True, statement)

    def metadata(self):
        if self.sql("SELECT to_regclass('public.stockpilot_demo_seed') IS NOT NULL;").strip() == "f":
            return None
        raw = self.sql("SELECT json_build_object('version',version,'as_of',as_of,'digest',digest) FROM stockpilot_demo_seed WHERE singleton;").strip()
        return json.loads(raw) if raw else None

    def up(self, rebuild=False):
        self.preflight()
        for service in ("backend", "frontend"):
            image = FIXED[service.upper() + "_IMAGE"]
            found = subprocess.run(["docker", "image", "inspect", image], env=self.environment,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
            if not found and not rebuild:
                self.run(self.command + ["build", service])
        if rebuild:
            self.run(self.command + ["build"])
        self.run(self.command + ["up", "-d", "--no-build", "--wait", "--wait-timeout", "600"])
        self.guard_database()

class Session:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = None

    def request(self, method, path, data=None, form=False):
        require(path.startswith("/api/") and not path.startswith("//"), "Chemin API non autorisé.")
        headers = {}
        if method not in ("GET", "HEAD", "OPTIONS"):
            if self.csrf is None:
                self.csrf = self.request("GET", "/api/auth/csrf")[1]
            headers[self.csrf["headerName"]] = self.csrf["token"]
        if data is None:
            body = None
        elif form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(URL + path, body, headers, method=method)
        try:
            response = self.opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read().decode("utf-8-sig")
            result = json.loads(raw) if "application/json" in response.headers.get("Content-Type", "") and raw else raw
            return response.status, result

    def login(self, user):
        for attempt in range(12):
            status, _ = self.request("POST", "/api/auth/login",
                                     {"username": user["username"], "password": user["password"]}, form=True)
            if status != 429:
                break
            time.sleep(6)
        require(status == 200, f"Connexion de {user['username']} refusée (HTTP {status}). Aucun mot de passe réinitialisé.")
        self.csrf = self.request("GET", "/api/auth/csrf")[1]
        status, profile = self.request("GET", "/api/auth/me")
        require(status == 200 and profile["role"] == user["role"], "Rôle du compte incohérent.")
        return self

def accounts(env):
    admin = Session().login(next(u for u in env.settings["users"] if u["role"] == "ADMIN"))
    status, users = admin.request("GET", "/api/admin/utilisateurs")
    require(status == 200, "Administration inaccessible.")
    existing = {u["username"]: u for u in users}
    require(set(existing).issubset(USERS.values()), "Des comptes étrangers existent déjà : aucune modification.")
    for user in env.settings["users"]:
        found = existing.get(user["username"])
        if found:
            require(found["role"] == user["role"] and found["actif"], "Un compte a été modifié : aucun remplacement.")
        else:
            require(admin.request("POST", "/api/admin/utilisateurs", user)[0] == 201, "Création d'un compte démo refusée.")
    return admin

def seed(env, as_of=None):
    env.guard_database()
    metadata = env.metadata()
    if metadata:
        require(metadata["version"] == VERSION, "Version de jeu inconnue : aucune mise à jour destructive.")
        anchor = datetime.fromisoformat(metadata["as_of"])
        require(as_of is None or as_of == anchor, "La date initiale est conservée ; aucun historique n'est déplacé.")
    else:
        anchor = as_of or datetime.now(timezone.utc).replace(second=0, microsecond=0)
        require(anchor <= datetime.now(timezone.utc), "La date d'ancrage ne peut pas être future.")
    dataset = build_dataset(anchor)
    fingerprint = digest(dataset)
    require(metadata is None or metadata["digest"] == fingerprint, "Catalogue modifié depuis le chargement : aucune réécriture.")
    if metadata is None:
        require(env.sql("SELECT (SELECT count(*) FROM produits)+(SELECT count(*) FROM categories)+(SELECT count(*) FROM mouvements_stock);").strip() == "0",
                "Catalogue non vide sans marqueur demo : aucun compte ni produit modifie.")
    admin = accounts(env)
    payload = json.dumps(dataset, ensure_ascii=True)
    require("$demo_payload$" not in payload, "Délimiteur SQL non autorisé.")
    sql = """
BEGIN;
SET LOCAL TIME ZONE 'UTC';
SELECT pg_advisory_xact_lock(842020);
DO $guard$
BEGIN
 IF current_database()<>'stockpilot_demo' OR current_user<>'demo' THEN
  RAISE EXCEPTION 'Cible non autorisee';
 END IF;
END $guard$;
CREATE TABLE IF NOT EXISTS stockpilot_demo_seed (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 version integer NOT NULL, as_of text NOT NULL, digest text NOT NULL
);
DO $seed$
DECLARE
 payload jsonb := $demo_payload$PAYLOAD$demo_payload$::jsonb;
 item jsonb;
 product_id bigint;
 product_name text;
BEGIN
 IF EXISTS(SELECT 1 FROM stockpilot_demo_seed) THEN
  IF NOT EXISTS(SELECT 1 FROM stockpilot_demo_seed WHERE version=VERSION AND digest='DIGEST') THEN
   RAISE EXCEPTION 'Jeu existant incompatible, aucune reecriture';
  END IF;
  RETURN;
 END IF;
 IF EXISTS(SELECT 1 FROM produits) OR EXISTS(SELECT 1 FROM categories) OR EXISTS(SELECT 1 FROM mouvements_stock) THEN
  RAISE EXCEPTION 'Catalogue non vide sans marqueur demo : import refuse';
 END IF;
 FOR item IN SELECT * FROM jsonb_array_elements(payload->'categories') LOOP
  INSERT INTO categories(nom) VALUES(item #>> '{}');
 END LOOP;
 FOR item IN SELECT * FROM jsonb_array_elements(payload->'produits') LOOP
  INSERT INTO produits(nom,reference,description,prix,quantite,seuil_alerte,categorie_id,archive,version)
  SELECT item->>'nom',item->>'reference',item->>'description',(item->>'prix')::numeric,
    (item->>'quantite')::integer,(item->>'seuilAlerte')::integer,c.id,false,0
  FROM categories c WHERE c.nom=item->>'categorie';
 END LOOP;
 FOR item IN SELECT * FROM jsonb_array_elements(payload->'mouvements') LOOP
  SELECT id,nom INTO STRICT product_id,product_name FROM produits WHERE reference=item->>'reference';
  INSERT INTO mouvements_stock(produit_id,type,quantite,date_heure,quantite_avant,quantite_apres,motif,auteur,produit_nom,produit_reference)
  VALUES(product_id,item->>'type',(item->>'quantite')::integer,
    (item->>'date')::timestamptz AT TIME ZONE 'UTC',(item->>'avant')::integer,
    (item->>'apres')::integer,item->>'motif',item->>'auteur',product_name,item->>'reference');
 END LOOP;
 INSERT INTO stockpilot_demo_seed(singleton,version,as_of,digest) VALUES(true,VERSION,payload->>'as_of','DIGEST');
END $seed$;
COMMIT;
""".replace("PAYLOAD", payload).replace("VERSION", str(VERSION)).replace("DIGEST", fingerprint)
    env.sql(sql)
    private_summary = dict(statistics(dataset), as_of=dataset["as_of"], digest=fingerprint)
    (LOCAL / "dataset-summary.json").write_text(json.dumps(private_summary, indent=2), encoding="utf-8")
    print("Jeu déjà chargé, aucune réécriture." if metadata else "25 produits et 775 mouvements chargés atomiquement.")
    return dataset, admin

def database_fingerprint(env):
    env.guard_database()
    return env.sql("""
SELECT md5(json_build_array(
 (SELECT json_agg(p ORDER BY p.id) FROM produits p),
 (SELECT json_agg(c ORDER BY c.id) FROM categories c),
 (SELECT json_agg(m ORDER BY m.id) FROM mouvements_stock m),
 (SELECT json_agg(u ORDER BY u.id) FROM utilisateurs u),
 (SELECT json_agg(s) FROM stockpilot_demo_seed s))::text);
""").strip()

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("up", "seed", "verify", "check-idempotence", "status", "down"), default="up")
    parser.add_argument("--build", action="store_true", help="Reconstruire explicitement les images de démo.")
    parser.add_argument("--as-of", type=lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")),
                        help="Date UTC fixe pour un premier chargement reproductible, jamais future.")
    args = parser.parse_args()
    require(not args.build or args.action == "up", "--build s'utilise uniquement avec up.")
    require(args.as_of is None or args.as_of.tzinfo is not None, "--as-of doit préciser UTC.")
    require(args.as_of is None or args.action in ("up", "seed"), "--as-of s'utilise uniquement au chargement.")
    env = DemoEnvironment(create=args.action == "up")
    if args.action == "up":
        env.up(args.build)
    if args.action in ("up", "seed"):
        dataset, admin = seed(env, args.as_of)
        if args.action == "up":
            from demo_verify import verify
            verify(env, dataset, admin)
        else:
            admin.request("POST", "/api/auth/logout")
    elif args.action == "verify":
        env.guard_database()
        metadata = env.metadata()
        require(metadata is not None, "Aucun jeu chargé.")
        from demo_verify import verify
        verify(env, build_dataset(datetime.fromisoformat(metadata["as_of"])))
    elif args.action == "check-idempotence":
        env.guard_database()
        require(env.metadata() is not None, "Charger la démonstration avant ce contrôle.")
        before = database_fingerprint(env)
        for iteration in range(2):
            _, session = seed(env)
            require(session.request("POST", "/api/auth/logout")[0] == 204, "Déconnexion refusée.")
        after = database_fingerprint(env)
        require(before == after, "Les deux relances ont changé les données.")
        (LOCAL / "idempotence.json").write_text(json.dumps({
            "passed": True, "repetitions": 2, "fingerprint_before": before, "fingerprint_after": after,
            "project": PROJECT, "database": DATABASE,
        }, indent=2), encoding="utf-8")
        print("Idempotence vérifiée : deux relances, empreinte SQL inchangée.")
    elif args.action in ("status", "down"):
        env.preflight()
        env.run(env.command + (["ps"] if args.action == "status" else ["down"]))
    if args.action in ("up", "seed", "verify", "check-idempotence"):
        print("Démonstration : http://localhost:18081")
        print("Comptes et mots de passe : .local/demo/credentials.json (hors Git).")

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, urllib.error.URLError, ValueError, KeyError) as error:
        # Ne jamais afficher les sorties Compose config ni le contenu des requêtes de connexion.
        print("Échec démonstration : " + (str(error) if isinstance(error, RuntimeError) else type(error).__name__), file=sys.stderr)
        sys.exit(1)

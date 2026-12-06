"""Recette non destructive de la démonstration via les API et un contrôle SQL en lecture seule."""
import csv
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
import json
import urllib.parse

from demo_catalogue import CATEGORIES, statistics

def verify(env, dataset, admin=None):
    # Import local : demo.py peut aussi être exécuté comme script principal.
    from demo import LOCAL, Session, USERS, database_fingerprint, require
    env.guard_database()
    before = database_fingerprint(env)
    results = []

    def check(condition, label):
        require(condition, label)
        results.append(label)

    def query(path, **values):
        return path + "?" + urllib.parse.urlencode({k: v for k, v in values.items() if v is not None and v != ""})

    def get(session, path):
        status, body = session.request("GET", path)
        check(status == 200, "GET " + path.split("?")[0])
        return body

    def all_pages(session, path, **filters):
        first = get(session, query(path, size=100, page=0, **filters))
        content = list(first["content"])
        for page in range(1, first["totalPages"]):
            content.extend(get(session, query(path, size=100, page=page, **filters))["content"])
        check(len(content) == first["totalElements"], "Pagination complète " + path)
        return content

    sessions = {}
    for user in env.settings["users"]:
        session = admin if user["role"] == "ADMIN" and admin else Session().login(user)
        sessions[user["role"]] = session
        check(get(session, "/api/auth/me") == {"username": user["username"], "role": user["role"]},
              "Authentification " + user["role"])
    reader = sessions["LECTEUR"]
    categories = get(reader, "/api/categories")
    check({c["nom"] for c in categories} == set(CATEGORIES), "Cinq catégories exactes")
    category_ids = {c["nom"]: c["id"] for c in categories}
    products = all_pages(reader, "/api/produits/page")
    check(len(products) == 25 and len({p["reference"] for p in products}) == 25, "25 références uniques")
    expected = {p["reference"]: p for p in dataset["produits"]}
    actual = {p["reference"]: p for p in products}
    check(set(actual) == set(expected), "Catalogue de démonstration complet")
    for reference, product in actual.items():
        check(product["nom"] == expected[reference]["nom"] and product["description"] == expected[reference]["description"]
              and Decimal(str(product["prix"])) == Decimal(expected[reference]["prix"]),
              "Produit et prix MAD " + reference)
    statuses = {
        "DISPONIBLE": [p for p in products if p["quantite"] > p["seuilAlerte"]],
        "FAIBLE": [p for p in products if 0 < p["quantite"] <= p["seuilAlerte"]],
        "RUPTURE": [p for p in products if p["quantite"] == 0],
    }
    for status, selected in statuses.items():
        filtered = get(reader, query("/api/produits/page", statut=status, size=100))
        check({p["id"] for p in filtered["content"]} == {p["id"] for p in selected},
              "Filtre et alertes " + status)
    for name, identifier in category_ids.items():
        filtered = get(reader, query("/api/produits/page", categorie=identifier))
        check(filtered["totalElements"] == 5 and all(p["categorieNom"] == name for p in filtered["content"]),
              "Filtre catégorie " + name)
    combined = get(reader, query("/api/produits/page", categorie=category_ids["Informatique"], statut="RUPTURE"))
    check(combined["totalElements"] == 1, "Filtres catégorie et rupture combinés")
    search = get(reader, query("/api/produits/page", q=dataset["produits"][0]["reference"].lower()))
    check(search["totalElements"] == 1, "Recherche insensible à la casse par référence")
    check(get(reader, query("/api/produits/page", q="Lenovo"))["totalElements"] == 1, "Recherche par nom")
    for direction in ("asc", "desc"):
        sorted_products = get(reader, query("/api/produits/page", sort="prix", direction=direction, size=100))["content"]
        prices = [Decimal(str(p["prix"])) for p in sorted_products]
        check(prices == sorted(prices, reverse=direction == "desc"), "Tri prix " + direction)
    small_pages = [get(reader, query("/api/produits/page", page=i, size=7)) for i in range(4)]
    identifiers = [p["id"] for page in small_pages for p in page["content"]]
    check(len(identifiers) == 25 and len(set(identifiers)) == 25, "Pagination 7 lignes sans doublon")
    check(sessions["ADMIN"].request("GET", query("/api/produits/page", statut="INCONNU"))[0] == 400,
          "Filtre invalide refusé")

    movements = all_pages(reader, "/api/mouvements")
    check(len(movements) >= len(dataset["mouvements"]), "Historique initial conservé")
    groups = defaultdict(list)
    for movement in movements:
        groups[movement["produitReference"]].append(movement)
    for reference, product in actual.items():
        previous = 0
        ordered = sorted(groups[reference], key=lambda m: (m["dateHeure"], m["id"]))
        check(ordered[0]["type"] == "INITIAL" and ordered[0]["quantiteAvant"] == 0, "Solde initial " + reference)
        for movement in ordered:
            delta = movement["quantiteApres"] - movement["quantiteAvant"]
            check(movement["quantiteAvant"] == previous and movement["quantiteApres"] >= 0
                  and abs(delta) == movement["quantite"]
                  and (movement["type"] not in ("ENTREE", "INITIAL") or delta > 0)
                  and (movement["type"] != "SORTIE" or delta < 0),
                  "Chaîne de stock " + str(movement["id"]))
            check(movement["auteur"] in USERS.values() and bool(movement["motif"]), "Auteur et motif " + str(movement["id"]))
            previous = movement["quantiteApres"]
        check(previous == product["quantite"], "Solde final " + reference)
        if len(movements) == len(dataset["mouvements"]):
            check(previous == expected[reference]["quantite"], "Solde du plan initial " + reference)
    dates = {m["dateHeure"][:10] for m in movements}
    check(len(dates) >= 14, "Mouvements répartis sur 14 jours")
    for kind in ("ENTREE", "SORTIE", "AJUSTEMENT", "INITIAL"):
        subset = all_pages(reader, "/api/mouvements", type=kind)
        check(len(subset) == sum(m["type"] == kind for m in movements), "Filtre mouvement " + kind)
    product = actual[dataset["produits"][0]["reference"]]
    per_product = all_pages(reader, "/api/mouvements", produit=product["id"])
    check(len(per_product) == len(groups[product["reference"]]), "Filtre par produit")
    middle = (datetime.fromisoformat(dataset["as_of"]).date() - timedelta(days=7)).isoformat()
    per_day = all_pages(reader, "/api/mouvements", debut=middle, fin=middle)
    check(len(per_day) == sum(m["dateHeure"].startswith(middle) for m in movements)
          and all(m["dateHeure"].startswith(middle) for m in per_day), "Filtre de dates inclusives")
    check(reader.request("GET", query("/api/mouvements", debut="2030-01-01", fin="2020-01-01"))[0] == 400,
          "Intervalle de dates invalide refusé")

    dashboard = get(reader, "/api/dashboard")
    quantity = sum(p["quantite"] for p in products)
    value = sum((Decimal(str(p["prix"])) * p["quantite"] for p in products), Decimal("0"))
    check(dashboard["produits"] == 25 and dashboard["quantite"] == quantity
          and Decimal(str(dashboard["valeur"])) == value, "Indicateurs réels du dashboard")
    check(dashboard["faibles"] == len(statuses["FAIBLE"]) and dashboard["ruptures"] == len(statuses["RUPTURE"]),
          "Compteurs d'alertes et ruptures")
    check({c["nom"]: c["produits"] for c in dashboard["categories"]} == {name: 5 for name in CATEGORIES},
          "Graphique catégories alimenté")
    earliest = (datetime.now(timezone.utc).date() - timedelta(days=13)).isoformat()
    daily = defaultdict(lambda: {"entrees": 0, "sorties": 0})
    for movement in movements:
        day = movement["dateHeure"][:10]
        if day >= earliest and movement["type"] in ("ENTREE", "SORTIE"):
            daily[day]["entrees" if movement["type"] == "ENTREE" else "sorties"] += movement["quantite"]
    check({d["jour"]: {"entrees": d["entrees"], "sorties": d["sorties"]} for d in dashboard["flux"]} == dict(daily),
          "Graphique entrées/sorties cohérent avec le registre")
    check(len(daily) > 0 and all(d["entrees"] > 0 and d["sorties"] > 0 for d in daily.values()),
          "Entrées et sorties présentes chaque jour du graphique")
    check(len(dashboard["derniers"]) == 6, "Derniers mouvements alimentés")

    def csv_rows(path):
        status, text = reader.request("GET", path)
        check(status == 200 and isinstance(text, str), "Export CSV " + path.split("?")[0])
        return list(csv.reader(io.StringIO(text), delimiter=";"))
    rows = csv_rows("/api/produits/export")
    check(len(rows) == 26 and {row[0] for row in rows[1:]} == set(actual), "CSV catalogue complet")
    rows = csv_rows(query("/api/produits/export", categorie=category_ids["Informatique"], statut="RUPTURE"))
    check(len(rows) == 2 and rows[1][0] == combined["content"][0]["reference"], "CSV respecte les filtres produits")
    rows = csv_rows("/api/mouvements/export")
    check(len(rows) == len(movements) + 1 and all(len(row) == 9 for row in rows), "CSV mouvements complet")
    rows = csv_rows(query("/api/mouvements/export", type="ENTREE", debut=middle, fin=middle))
    check(len(rows) == sum(m["type"] == "ENTREE" for m in per_day) + 1, "CSV respecte type et dates")

    # Un refus métier 409 démontre l'accès à l'écriture sans modifier le stock.
    # Le lecteur doit recevoir 403 avant toute validation ou exécution métier.
    path = f"/api/produits/{product['id']}/sortie-stock"
    for role, session in sessions.items():
        expected_status = 403 if role == "LECTEUR" else 409
        status, _ = session.request("PATCH", path, {"quantite": product["quantite"] + 1, "motif": "Vérification de refus"})
        check(status == expected_status, "Sortie excessive et droits " + role)
        status, _ = session.request("POST", "/api/categories", {"nom": ""})
        check(status == (403 if role == "LECTEUR" else 400), "Droit écriture catégorie " + role)
        status, users = session.request("GET", "/api/admin/utilisateurs")
        check(status == (200 if role == "ADMIN" else 403), "Droit administration " + role)
        if role == "ADMIN":
            check({u["username"]: u["role"] for u in users} == {u["username"]: u["role"] for u in env.settings["users"]},
                  "Trois comptes et rôles exacts")
    anonymous = Session()
    check(anonymous.request("GET", "/api/dashboard")[0] == 401, "Anonyme refusé")
    for session in sessions.values():
        check(session.request("POST", "/api/auth/logout")[0] == 204, "Déconnexion")
    after = database_fingerprint(env)
    check(before == after, "Recette sans modification des données")
    report = {"as_of": dataset["as_of"], "checks": len(results), "passed": True,
              "dataset": statistics(dataset), "actual_movements": len(movements),
              "statuses": {name: len(rows) for name, rows in statuses.items()},
              "flux_days": len(daily), "fingerprint_before": before, "fingerprint_after": after,
              "assertions": results}
    (LOCAL / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Recette réussie : {len(results)} contrôles, données inchangées.")
    return report

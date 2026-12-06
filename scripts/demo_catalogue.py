"""Catalogue public de démonstration ; aucune donnée ou aucun secret de production."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json

VERSION = 1
CATEGORIES = ("Informatique", "Accessoires", "Fournitures", "Réseau", "Mobilier")
# Catégorie, référence, désignation, description, prix MAD.
CATALOGUE = (
    (0, "INF", "Ordinateur portable Lenovo ThinkBook 14", "Intel Core i5, 16 Go de RAM, SSD 512 Go, écran 14 pouces ; poste de travail professionnel.", "8990.00"),
    (0, "INF", "Écran Dell 24 pouces Full HD", "Moniteur IPS réglable en hauteur, connectique HDMI et DisplayPort, adapté aux bureaux.", "1890.00"),
    (0, "INF", "Mini PC professionnel HP Pro Mini", "Unité compacte avec 16 Go de RAM et SSD 512 Go, livrée avec alimentation.", "6490.00"),
    (0, "INF", "Imprimante laser Brother réseau", "Impression monochrome recto verso, Ethernet et Wi-Fi pour groupe de travail.", "2490.00"),
    (0, "INF", "SSD NVMe Kingston 1 To", "Stockage interne M.2 PCIe pour renouvellement du parc informatique.", "890.00"),
    (1, "ACC", "Souris sans fil Logitech M185", "Souris optique compacte avec récepteur USB et pile fournie.", "149.00"),
    (1, "ACC", "Clavier Logitech AZERTY", "Clavier de bureau filaire, disposition française et touches silencieuses.", "349.00"),
    (1, "ACC", "Casque micro USB Jabra Evolve", "Casque filaire pour visioconférence avec micro antibruit et commandes intégrées.", "499.00"),
    (1, "ACC", "Webcam Logitech Full HD", "Caméra USB 1080p avec micro et cache de confidentialité.", "599.00"),
    (1, "ACC", "Station d'accueil USB-C", "Station multiports HDMI, Ethernet, USB et alimentation pass-through.", "899.00"),
    (2, "FOU", "Ramette papier A4 80 g", "500 feuilles blanches pour imprimante et photocopieur ; conditionnement par ramette.", "55.00"),
    (2, "FOU", "Cartouche toner compatible laser", "Toner noir pour imprimante de bureau ; rendement annoncé de 2 000 pages.", "399.00"),
    (2, "FOU", "Boîte de stylos bleus", "Boîte de 12 stylos à bille pour accueil et administration.", "39.00"),
    (2, "FOU", "Classeur à levier A4", "Classeur dos 80 mm avec porte-étiquette et couverture rigide.", "29.00"),
    (2, "FOU", "Étiquettes adhésives A4", "Boîte de 100 planches compatibles laser et jet d'encre pour classement et colis.", "79.00"),
    (3, "RES", "Routeur TP-Link professionnel", "Routeur double bande avec réseau invité et gestion des accès.", "1190.00"),
    (3, "RES", "Switch réseau 24 ports Gigabit", "Commutateur administrable rackable pour desserte des postes de travail.", "2490.00"),
    (3, "RES", "Câble réseau RJ45 Cat 6 3 m", "Cordon Ethernet blindé avec connecteurs moulés pour baie et postes.", "49.00"),
    (3, "RES", "Borne Wi-Fi plafond", "Point d'accès double bande avec alimentation PoE et kit de fixation.", "1590.00"),
    (3, "RES", "Onduleur APC 650 VA", "Protection électrique du routeur et des équipements réseau, prises secourues.", "1790.00"),
    (4, "MOB", "Chaise de bureau ergonomique", "Fauteuil réglable avec soutien lombaire, accoudoirs et roulettes.", "1390.00"),
    (4, "MOB", "Bureau professionnel 140 cm", "Plateau finition chêne, piètement métallique et passe-câbles.", "2490.00"),
    (4, "MOB", "Caisson de rangement mobile", "Caisson trois tiroirs verrouillable, destiné aux postes de travail.", "890.00"),
    (4, "MOB", "Support double écran articulé", "Bras réglable pour deux écrans VESA, fixation par pince sur bureau.", "449.00"),
    (4, "MOB", "Armoire de classement métallique", "Armoire à portes battantes et quatre tablettes réglables, finition gris clair.", "3290.00"),
)

def build_dataset(as_of):
    if as_of.tzinfo is None:
        raise ValueError("La date d'ancrage doit préciser son fuseau UTC.")
    as_of = as_of.astimezone(timezone.utc)
    first = as_of.date() - timedelta(days=13)
    products, movements = [], []
    for index, (category, prefix, name, description, price) in enumerate(CATALOGUE):
        position = index % 5
        final = (18 + 2 * category, 35 + 3 * category, 12 + category, 2 + category % 2, 0)[position]
        threshold = (5, 10, 4, 5, 4)[position]
        reference = f"DEMO-{prefix}-{position + 1:03d}"
        operations = []
        for day in range(14):
            entry = 2 + (index + day) % 3
            exit_quantity = entry + 1 + (index + 2 * day) % 3
            operations.extend(((day, 8 + index % 3, "ENTREE", entry, "Réception fournisseur — bon de livraison démo"),
                               (day, 14 + index % 3, "SORTIE", -exit_quantity, "Mise à disposition des équipes — demande interne démo")))
            if day in (4, 10):
                delta = 1 if day == 4 else -1
                operations.append((day, 17, "AJUSTEMENT", delta,
                                   "Inventaire : unité retrouvée" if delta > 0 else "Inventaire : unité endommagée"))
        initial = final - sum(operation[3] for operation in operations)
        product = {"reference": reference, "nom": name, "description": description,
                   "prix": price, "quantite": final, "seuilAlerte": threshold, "categorie": CATEGORIES[category]}
        products.append(product)

        def timestamp(day, hour):
            date = first + timedelta(days=day)
            start = datetime.combine(date, datetime.min.time(), timezone.utc)
            elapsed = timedelta(hours=hour, seconds=index)
            # Les événements du jour restent tous antérieurs à l'ancrage, même avant 18 h.
            if date == as_of.date() and as_of - start < timedelta(hours=18):
                elapsed *= (as_of - start).total_seconds() / (18 * 3600)
            return (start + elapsed).replace(microsecond=0).isoformat().replace("+00:00", "Z")

        balance = initial
        movements.append({"reference": reference, "type": "INITIAL", "quantite": initial, "avant": 0,
                          "apres": initial, "date": timestamp(0, 7), "motif": "Inventaire d'ouverture du dépôt de démonstration", "auteur": "demo-admin"})
        for day, hour, kind, delta, reason in operations:
            before, balance = balance, balance + delta
            if balance < 0:
                raise ValueError("Le plan contient un stock négatif.")
            movements.append({"reference": reference, "type": kind, "quantite": abs(delta), "avant": before,
                              "apres": balance, "date": timestamp(day, hour), "motif": reason,
                              "auteur": "demo-admin" if kind == "AJUSTEMENT" else "demo-gestionnaire"})
        if balance != final:
            raise ValueError("Le plan ne rejoint pas le stock final.")
    return {"version": VERSION, "as_of": as_of.isoformat(), "categories": list(CATEGORIES),
            "produits": products, "mouvements": movements}

def digest(dataset):
    return hashlib.sha256(json.dumps(dataset, sort_keys=True, ensure_ascii=True).encode()).hexdigest()

def statistics(dataset):
    products = dataset["produits"]
    return {"produits": len(products), "quantite": sum(p["quantite"] for p in products),
            "valeur": str(sum((Decimal(p["prix"]) * p["quantite"] for p in products), Decimal("0"))),
            "faibles": sum(0 < p["quantite"] <= p["seuilAlerte"] for p in products),
            "ruptures": sum(p["quantite"] == 0 for p in products),
            "disponibles": sum(p["quantite"] > p["seuilAlerte"] for p in products),
            "mouvements": len(dataset["mouvements"])}

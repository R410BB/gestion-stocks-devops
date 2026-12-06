# Démonstration professionnelle de StockPilot

Cet environnement est exclusivement local et indépendant de la base historique et de la validation E2E. Le design approuvé est conservé, avec une correction ciblée empêchant la coupure du montant et de son unité dans la carte de valorisation.

## Accès et lancement

Depuis la racine du dépôt :

```sh
python scripts/demo.py up
```

Application : **http://localhost:18081** (également accessible sur http://127.0.0.1:18081).

Les identifiants et mots de passe générés sont dans **.local/demo/credentials.json** :

| Rôle | Identifiant |
|---|---|
| Administrateur | demo-admin |
| Gestionnaire | demo-gestionnaire |
| Lecteur | demo-lecteur |

Les mots de passe ne sont ni prédéfinis ni affichés dans les journaux. Ils restent dans ce fichier local ignoré par Git. Le fichier Compose privé .local/demo/demo.env contient les paramètres de cette seule base. Sous Linux/macOS, ces fichiers sont créés avec les permissions 0600 ; sous Windows, ils héritent des droits du dossier utilisateur.

Prérequis : Python 3, Docker Desktop avec moteur Linux et Docker Compose. Les images de démonstration sont construites au premier lancement. Pour reconstruire explicitement après un changement de code :

```sh
python scripts/demo.py up --build
```

## Isolation

| Élément | Démonstration | Validation E2E |
|---|---|---|
| Projet Compose | stockpilot-demo | stockpilot-validation |
| Base | stockpilot_demo | stockpilot_validation |
| Volume | stockpilot-demo_postgres_data | stockpilot-validation_postgres_data |
| Port local | 18081 | 18080 |
| Images applicatives | stockpilot-demo-*:local | stockpilot-*:local |
| Configuration privée | .local/demo/ | .local/validation.env |
| Cookie de session | STOCKPILOT_DEMO_SESSION | JSESSIONID |

Les réseaux de démonstration sont également distincts. Seul le frontend est publié, sur 127.0.0.1. Le script n'accepte aucune URL de base arbitraire. Il contrôle le contexte Docker local, la configuration Compose, les labels et montages des conteneurs réels, le port du frontend et l'identité SQL avant le chargement. Les moteurs Docker distants et les cibles de validation/production sont refusés.

L'ancienne base PostgreSQL n'est jamais contactée par le script.

## Jeu de données

- **25 produits**, 5 par catégorie : Informatique, Accessoires, Fournitures, Réseau, Mobilier.
- Références DEMO-INF-001 à DEMO-MOB-005, noms, descriptions et prix en MAD.
- **15 produits disponibles**, **5 en stock faible**, **5 en rupture**.
- **775 mouvements** : 25 stocks initiaux, 350 entrées, 350 sorties et 50 ajustements.
- **397 unités** au stock final du jeu initial.
- Mouvements répartis sur les 14 jours calendaires précédant l'ancrage, jour d'ancrage compris.
- Des entrées et sorties chaque jour, cinq catégories alimentées et des mouvements récents pour tous les graphiques.
- Chaque mouvement conserve le stock avant/après, le motif et l'auteur. Aucun solde intermédiaire n'est négatif et le dernier solde correspond au produit.
- Les mouvements du jour sont placés avant l'heure d'ancrage : aucune date future n'est fabriquée.

Les références et valeurs du catalogue sont dans scripts/demo_catalogue.py. Les premières quantités sont calculées à rebours du solde final, puis le registre est déroulé chronologiquement pour vérifier sa cohérence.

Le script utilise un import SQL transactionnel contrôlé pour dater les mouvements de démonstration, car les API métier n'autorisent pas la rétrodatation. Les comptes sont créés par les API sécurisées et leurs mots de passe sont hachés par BCrypt côté backend. Cet import n'est pas une migration de production.

## Idempotence et conservation des données

```sh
python scripts/demo.py seed
```

Une relance n'ajoute pas de produit, de catégorie, de mouvement ou de compte en double. La table privée stockpilot_demo_seed conserve la version, l'ancrage UTC et l'empreinte du catalogue. Le chargement des produits et mouvements est atomique et protégé par un verrou de transaction.

Un catalogue non vide sans marqueur de démonstration est refusé. Une version, un catalogue ou un ancrage incompatible est refusé plutôt que remplacé. Les mots de passe ne sont pas régénérés sur une relance. Aucune commande de remise à zéro, DELETE ou TRUNCATE n'est fournie.

Les opérations manuelles réalisées pendant une présentation sont conservées. seed ne remet pas le stock à sa valeur initiale. La recette signale les écarts avec le catalogue attendu et contrôle toujours le registre. Pour maintenir un historique reproductible, les dates sont figées au premier chargement : elles ne sont pas déplacées chaque jour. Le dashboard conserve son fonctionnement normal sur les 14 derniers jours courants ; sa fenêtre évolue donc avec le calendrier. Pour un nouvel ancrage, préparer une nouvelle instance isolée sans écraser celle-ci.

Pour reproduire exactement un premier ancrage sur une base de démo vierge :

```sh
python scripts/demo.py up --as-of 2026-12-06T12:00:00Z
```

Cette date doit être passée et préciser son fuseau. Un environnement déjà chargé refuse tout changement de date.

## Vérifications

Recette API, sans modifier les données :

```sh
python scripts/demo.py verify
```

Elle vérifie :

- Les 25 références, catégories, descriptions et prix.
- Les recherches, filtres combinés, tri et pagination.
- Chaque liaison de stock avant/après et les soldes finaux.
- Les filtres de mouvements, types et dates.
- Les compteurs d'alertes, ruptures, valorisation et graphiques comparés au registre.
- Les exports CSV complets et filtrés, avec contrôle du contenu.
- Les trois authentifications et leurs permissions.
- Le refus des sorties excessives : HTTP 409 pour les rôles autorisés, HTTP 403 pour le lecteur.
- Le refus de l'administration au gestionnaire et au lecteur.
- Une empreinte SQL identique avant et après la recette.

Les tests d'écriture utilisent des requêtes volontairement invalides ou des sorties excessives : ils vérifient l'autorisation et le refus métier sans créer de mouvements parasites.

Tests du générateur et des garde-fous :

```sh
python -m unittest discover -s scripts/tests -v
```

Vérifications navigateur dédiées à la démonstration, séparées des tests E2E de validation :

```sh
cd frontend
npx playwright test --config playwright.demo.config.js
```

Sous PowerShell, utiliser npx.cmd si nécessaire. Ces tests se connectent avec chacun des rôles, vérifient les contrôles visibles, les filtres et le téléchargement CSV, puis se déconnectent. Ils ne créent aucun produit ou mouvement. Les captures sont dans .local/demo/screenshots et les résultats dans .local/demo/browser-results.

Rapports locaux, hors Git :

- .local/demo/dataset-summary.json : ancrage, catalogue et totaux.
- .local/demo/verification.json : assertions de la dernière recette et empreintes.
- .local/demo/idempotence.json : résultat de la comparaison de relances lors de la préparation.
- .local/demo/validation-isolation.json : comparaison en lecture seule de la base E2E.

## Scénario de présentation, environ six minutes

1. **Administrateur — tableau de bord.** Montrer les 25 références, la valeur du stock, les alertes, les flux sur 14 jours et les cinq catégories.
2. **Catalogue.** Rechercher Lenovo, filtrer Réseau puis Stock faible ; expliquer le seuil et afficher ensuite les ruptures.
3. **Export.** Télécharger le CSV filtré et montrer qu'il contient les mêmes résultats que la sélection.
4. **Traçabilité.** Ouvrir les mouvements, filtrer par type et dates ; expliquer les stocks avant/après, les motifs et les auteurs.
5. **Gestionnaire.** Montrer les actions d'entrée et sortie et l'absence d'administration. Une quantité excessive est refusée sans changer le stock.
6. **Lecteur.** Montrer la consultation et l'export, avec absence des actions d'écriture.
7. **Administrateur.** Terminer par les trois comptes et leurs rôles, puis se déconnecter.

Pour conserver le jeu initial entre les démonstrations, privilégier les recherches, filtres et exports ; toute opération métier validée restera naturellement enregistrée.

## Arrêt

```sh
python scripts/demo.py status
python scripts/demo.py down
```

down arrête uniquement le projet de démonstration et conserve son volume et ses identifiants. Ne pas utiliser docker compose down -v sur des données à conserver. Aucune publication ou mise en ligne n'est effectuée.

## Corrections techniques limitées

La préparation a révélé un encodage Latin-1 dans les réponses JSON écrites manuellement lors de la connexion. Le charset UTF-8 est maintenant explicite, avec test des octets de la réponse. La déconnexion respecte aussi le nom de cookie configuré, afin de ne pas effacer le cookie de validation depuis la démonstration.

La capture du montant réel a révélé une coupure de « MAD » dans la carte de valorisation. Seule cette valeur utilise maintenant une taille responsive et une ligne insécable ; la disposition, les couleurs et les autres composants sont conservés. Une assertion navigateur contrôle le débordement sur bureau et à 390 px.

## Résultats de la préparation

- 25 produits, 5 catégories, 775 mouvements et 3 comptes.
- 397 unités, valorisées à **665 462,00 MAD**.
- 15 disponibles, 5 en stock faible, 5 en rupture.
- Ancrage initial : **2026-12-06T12:07:00+00:00** ; 14 jours effectivement visibles dans le graphique.
- **10 tests Python réussis**, dont les cibles de validation/production refusées et l'absence de date future.
- **8 tests de sécurité backend réussis**, avec assertions UTF-8 et expiration du cookie configuré.
- **13 tests frontend réussis**, lint et build réussis.
- **1 760 contrôles de recette API réussis**, avec empreinte SQL identique avant/après.
- **3 parcours navigateur réussis**, un par rôle ; affichage du montant vérifié sur bureau et à 390 px.
- Deux relances réelles du seed : même empreinte complète des données.
- Empreinte de la base E2E identique avant/après les opérations de démonstration.
- Trois services de démonstration sains, sans port public PostgreSQL/backend.
- Aucun secret généré dans les fichiers suivis ou non ignorés par Git.
- Au terme de cette phase de préparation : aucun commit, push, publication externe ou déploiement en ligne. La finalisation Git ultérieure est consultable dans l’historique du dépôt et GitHub Actions.

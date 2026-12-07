# StockPilot — Gestion des stocks

Application de gestion des stocks en français : catalogue, catégories, entrées/sorties, ajustements tracés, tableau de bord et administration des accès. Java 17 / Spring Boot 4.1.2, React 19 / Vite 8, PostgreSQL 17, Docker Compose et GitHub Actions.

## Fonctionnalités

- Authentification par session serveur, cookie HttpOnly, CSRF et mots de passe BCrypt.
- Trois rôles : ADMIN (tous les droits), GESTIONNAIRE (catalogue et stock), LECTEUR (consultation et export).
- Produits recherchables par nom/référence, filtres catégorie/statut, tri et pagination.
- Catégories : création, renommage, suppression si inutilisées.
- Stock initial des nouveaux produits, entrées, sorties et ajustements avec motif.
- Verrouillage pessimiste des écritures et version de produit pour refuser une édition obsolète.
- Quantités avant/après, identité du produit, date UTC et auteur dans les nouveaux mouvements.
- Archivage à la place de la suppression physique ; consultation des archives et de leur historique.
- Historique global avec filtres produit/type/dates et exports CSV protégés contre les formules.
- Indicateurs réels : produits actifs, unités, valeur catalogue, alertes et ruptures ; flux et catégories.
- Interface responsive, navigation clavier, fenêtres modales, notifications et erreurs explicites.
- Migrations Flyway, tests PostgreSQL isolés, JaCoCo, tests React et parcours Playwright.

Aucun mouvement n'est inventé pour le stock des produits déjà existants. Les informations historiques inconnues sont indiquées comme telles. La devise d'affichage est MAD ; il ne s'agit pas d'une comptabilité multi-devises.

## Architecture

```text
Navigateur React
       │ même origine, session + CSRF
       ▼
Nginx :8080 ── /api ──► Spring Boot :8081 ──► PostgreSQL :5432
       │                    │
       └─ fichiers statiques└─ services transactionnels, DTO, repositories, Flyway
```

Seul Nginx est publié, sur 127.0.0.1. PostgreSQL reste dans un réseau interne. La configuration cible une instance backend ; plusieurs instances nécessitent des sessions et une limitation de débit partagées.

## Prérequis

- Java 17, Maven via le wrapper fourni.
- Node.js 22.18 ou supérieur de la branche 22 et npm.
- Docker Desktop avec moteur Linux et Docker Compose v2.
- Python 3 pour les scripts de validation et de sauvegarde.
- PostgreSQL 17 pour le développement hors Compose.

Sous PowerShell, utiliser `npm.cmd`, `npx.cmd` et `.\\mvnw.cmd` si l'exécution des scripts .ps1 est désactivée.

## Lancement rapide sans toucher à la base existante

Depuis la racine :

```sh
python scripts/validation.py up
```

Ouvrir **http://localhost:18080**. Le script génère des identifiants uniques dans `.local/validation.env`, ignoré par Git, et utilise exclusivement le projet Compose `stockpilot-validation` et son volume séparé. Consulter ce fichier localement pour se connecter ; ne pas le partager.

```sh
python scripts/validation.py status
python scripts/validation.py logs
python scripts/validation.py down
```

L'arrêt conserve le volume. Ne pas utiliser `down -v` sur une base à conserver.

## Docker Compose pour votre environnement

1. Copier `.env.example` vers `.env`.
2. Définir un mot de passe PostgreSQL unique, un identifiant administrateur et un mot de passe initial d'au moins 12 caractères (72 octets maximum).
3. Pour un essai HTTP local, garder APP_PROFILE=dev. Pour la production, utiliser prod derrière HTTPS.
4. Exécuter :

```sh
docker compose up --build -d --wait
docker compose ps
```

Application : http://localhost:8080. Le premier administrateur est créé uniquement si la table utilisateurs est vide et si ses paramètres sont fournis. Aucune inscription publique et aucun mot de passe par défaut. Après création, retirer le secret initial de la configuration.

## Installation locale sans conteneuriser les applications

Utiliser une **nouvelle base** pour un premier essai. Pour adopter la base actuelle du projet, suivre [la procédure de migration](docs/MIGRATION.md) : inspection, sauvegarde, restauration isolée puis baseline explicite.

Configurer DB_URL, DB_USERNAME, DB_PASSWORD, BOOTSTRAP_ADMIN_USERNAME et BOOTSTRAP_ADMIN_PASSWORD dans l'environnement du terminal backend. Les fichiers .env ne sont pas chargés automatiquement par Spring Boot.

```sh
cd backend
./mvnw spring-boot:run
```

Dans un autre terminal :

```sh
cd frontend
npm ci
npm run dev
```

Le proxy de développement Vite transmet /api au backend sur localhost:8081. L'accès au backend utilise le même navigateur/origine via ce proxy ; aucune origine CORS tierce n'est nécessaire.

## Variables

| Variable | Usage |
|---|---|
| DB_URL | URL JDBC hors Compose ; dans Compose, construite à partir du service postgres |
| DB_NAME / DB_USERNAME / DB_PASSWORD | Base et compte PostgreSQL |
| BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD | Création ponctuelle du premier administrateur |
| APP_PROFILE | Profil Compose : dev pour HTTP local, prod pour HTTPS |
| SPRING_PROFILES_ACTIVE | Profil pour une exécution Java directe |
| APP_PORT | Port Nginx local ; 8080 par défaut |
| API_DOCS_ENABLED | Documentation en production désactivée par défaut |
| BACKEND_IMAGE / FRONTEND_IMAGE | Images locales ou images GHCR immuables |
| PORT | Port du backend hors Compose, 8081 par défaut |
| VITE_CURRENCY | Devise frontend à la compilation, MAD par défaut |
| TEST_DB_* | Réservées aux tests ; Testcontainers injecte ses propres valeurs |

Les secrets sont exclus de Git à la racine. Ne pas stocker de données métier ou sauvegardes dans les images.

## API

En développement, se connecter puis ouvrir `/api/docs` ; description OpenAPI : `/api/openapi`. Les ressources Swagger /swagger-ui sont transmises par Nginx. Documentation générée avec springdoc 3.1.1, compatible Spring Boot 4.

| Endpoint | Fonction |
|---|---|
| GET /api/auth/csrf | Jeton CSRF de session : token et headerName |
| POST /api/auth/login | Formulaire username/password ; CSRF obligatoire |
| GET /api/auth/me | Profil courant |
| POST /api/auth/logout | Déconnexion ; CSRF obligatoire |
| GET /api/produits/page | q, categorie, statut, archives, page, size, sort, direction |
| POST /api/produits | Création |
| GET, PUT, DELETE /api/produits/{id} | Consultation, modification versionnée, archivage |
| PATCH /api/produits/{id}/entree-stock ou sortie-stock | Quantité positive et motif facultatif |
| GET /api/produits/{id}/mouvements | Historique produit, y compris après archivage |
| GET /api/mouvements | produit, type, debut, fin, page, size |
| GET /api/dashboard | Statistiques et derniers mouvements |
| GET /api/produits/export, /api/mouvements/export | Export des résultats filtrés, maximum 10 000 lignes |
| GET, POST /api/categories | Consultation/création |
| PUT, DELETE /api/categories/{id} | Renommage/suppression d'une catégorie inutilisée |
| GET, POST /api/admin/utilisateurs | Liste/création de comptes, ADMIN |
| PUT /api/admin/utilisateurs/{id} | Rôle, activation et mot de passe, ADMIN |

GET /api/produits reste disponible pour compatibilité avec le premier frontend. Privilégier /page pour les catalogues volumineux. Une modification de produit doit envoyer la dernière version lue ; un changement de quantité exige un motif. DELETE ne supprime plus physiquement le produit.

Les dates des nouveaux mouvements sont UTC. Les filtres de dates sont inclusifs au jour UTC. Le statut FAIBLE exclut les ruptures. Le compteur d'alertes peut être obtenu en additionnant faibles et ruptures.

## Tests et qualité

Backend — Docker doit être disponible ; aucune connexion à la base de développement :

```sh
cd backend
./mvnw verify
```

Rapports : target/surefire-reports et target/site/jacoco/index.html. Les tests incluent droits, CSRF, authentification réelle, stock concurrent, archivage, ajustement, limites numériques et migration d'un ancien schéma représentatif.

Frontend :

```sh
cd frontend
npm ci
npm run lint
npm test
npm run build
npm audit
```

Parcours réels, après lancement de la pile de validation :

```sh
cd frontend
npx playwright install chromium
npm run test:e2e
```

Ces tests créent leurs propres produits de validation dans la base séparée, puis les archivent. Les captures sont dans test-results, ignoré par Git. Les traces sont désactivées pour ne pas conserver les requêtes de connexion dans les artefacts CI.

## CI/CD

- Validation : audit des secrets et des workflows, tests des garde-fous Python, Maven verify avec PostgreSQL Testcontainers et JaCoCo ; npm ci/lint/test/build/audit ; construction et scan Trivy des images.
- Publication GHCR privée : déclenchée après une CI `push` réussie sur le dernier `main` (ou manuellement avec PUBLIER), avec approbation de l'environnement publication et secret GHCR_PUBLISH_TOKEN ; recette des images par digest.
- Déploiement continu **local**, sur http://localhost:18083 : agent de lecture GitHub, sauvegarde, contrôles de santé et rollback, dans un projet Compose isolé. Aucun Self-hosted Runner n'est exposé aux workflows du dépôt public.
- Aucun hébergement externe, tunnel ou achat. Voir [le guide CI/CD local](docs/CD_LOCAL.md) pour l'installation, l'accès, les tests et les limites.

Voir [déploiement et rollback](docs/DEPLOIEMENT.md), [migration et sauvegarde](docs/MIGRATION.md), et le [rapport d'implémentation](docs/RAPPORT_IMPLEMENTATION.md) pour les résultats réellement exécutés.

## Organisation

- backend/src/main/java : API, DTO, métier, sécurité, persistance.
- backend/src/main/resources/db/migration : schéma versionné.
- backend/src/test : tests unitaires, HTTP, sécurité et PostgreSQL.
- frontend/src/pages : connexion, dashboard, produits, mouvements, administration.
- frontend/src/components : éléments d'interface et tableaux.
- frontend/src/services : HTTP, CSRF et chargement des données.
- scripts : validation isolée, inspection, sauvegarde et contrôleur CD local.
- compose.cd.yml : déploiement local des seuls digests validés, sans reconstruction.
- .github/workflows : validation et publication privée approuvée.

## Portée de la présentation académique

La cible du projet est locale : installation de l'agent avec `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/install-local-cd.ps1`, puis déploiement automatique après publication approuvée. L'administrateur CD et son mot de passe généré sont dans `.local/stockpilot-cd/credentials.json`, hors Git. Les environnements existants et la base historique restent séparés. Un hébergement Internet et un domaine ne sont pas requis pour terminer ce module ; les procédures d'exploitation externe sont conservées uniquement comme référence future.

## Démonstration professionnelle isolée

Lancer `python scripts/demo.py up` pour charger 25 produits, 5 catégories, 775 mouvements sur 14 jours et trois comptes générés, sur **http://localhost:18081**. Cette base est distincte de la validation E2E et de la base historique. Voir [le guide de démonstration](docs/DEMONSTRATION.md) pour les identifiants locaux, les garde-fous, les tests et le scénario de présentation.

# Rapport d’implémentation — StockPilot

Date : 6 décembre 2026.

Ce rapport consigne la phase d’implémentation avant la finalisation Git. Les mentions « aucun push » et « workflows non déclenchés » décrivent cet état initial. Pour les exécutions ultérieures, consulter [GitHub Actions](https://github.com/R410BB/gestion-stocks-devops/actions).

## Résultat et préservation

- Sauvegarde locale du travail de semaine 3 : commit **74f0107**, 14 fichiers sources/tests vérifiés, sans secret ni artefact généré.
- Aucun push, aucune publication GHCR et aucun déploiement externe.
- La base PostgreSQL existante n’a été ni migrée, ni réinitialisée, ni modifiée.
- Les tests backend utilisent des PostgreSQL Testcontainers éphémères.
- La pile complète utilise uniquement le projet **stockpilot-validation**, son volume séparé et le port local **18080**. Ses produits de test sont identifiés par des références E2E et archivés.
- Les modifications d’implémentation restent disponibles dans l’arborescence Git pour revue ; seul le commit de sauvegarde a été créé.

## Fonctionnalités livrées

### Métier et API

- CRUD produits conservé ; suppression remplacée par archivage, avec conservation des données et de l’historique.
- Références uniques, DTO de requête sans identifiant imposable par le client, validation de longueur, prix, entiers et quantités.
- Verrouillage pessimiste des écritures ; version pour détecter une édition périmée.
- Entrées et sorties atomiques avec leur mouvement ; refus du stock insuffisant et des dépassements numériques.
- Stock initial positif des nouveaux produits et ajustements de quantité historisés ; motif requis pour une correction.
- Quantités avant/après, identité du produit, motif, auteur et date UTC pour les nouveaux mouvements.
- Aucun mouvement artificiel créé pour les anciennes données ; soldes historiques inconnus conservés à NULL.
- Catégories : création, renommage et suppression si inutilisées.
- Recherche nom/référence, filtres de catégorie/statut/archives, tri et pagination.
- Historique global et par produit, filtres produit/type/dates.
- Statistiques calculées en base et graphiques alimentés par les données réelles.
- Exports CSV filtrés, limités à 10 000 lignes, avec neutralisation des formules.
- Documentation OpenAPI et Swagger, compatible avec Spring Boot 4.

### Sécurité

- Session serveur ; cookie HttpOnly, SameSite=Lax et Secure en production.
- CSRF conservé, y compris pour la connexion ; rotation du jeton après connexion et déconnexion.
- Mots de passe BCrypt, coût 12, aucun compte ou mot de passe de production par défaut.
- ADMIN, GESTIONNAIRE, LECTEUR ; autorisations imposées côté serveur et reflétées dans l’interface.
- Administration des comptes, rôles, activation et mots de passe.
- Rôle et état du compte revérifiés sur chaque requête ; révocation des sessions après changement de mot de passe.
- Protection contre la désactivation/rétrogradation du propre administrateur ; sérialisation des changements administratifs et conservation d’un administrateur actif.
- Aucune origine CORS tierce autorisée : frontend et API sont servis sur la même origine.
- Limitation des tentatives de connexion dans Nginx ; détails techniques des erreurs masqués.
- Secrets, sauvegardes et artefacts locaux exclus de Git.

### Interface

- Connexion, tableau de bord, catalogue, mouvements et administration entièrement en français.
- Navigation avec icônes, cartes, graphiques, badges, filtres, tri et pagination.
- Formulaires en fenêtres modales, confirmations d’archivage, notifications et erreurs associées aux champs.
- Gestion des chargements et erreurs sans afficher de statistiques fictives.
- Fenêtres natives avec gestion du clavier, focus visible, libellés accessibles et réduction des animations.
- Affichage vérifié à 1280 px et 390 px ; captures réelles dans frontend/test-results.

### Données et exploitation

- Flyway V1/V2, validation Hibernate, configurations dev/test/prod.
- Refus de baseliner automatiquement une base existante ; procédure documentée dans MIGRATION.md.
- Dockerfiles multi-stage, Nginx et Java exécutés sans privilèges.
- Image Nginx minimale avec paquet corrigé 1.30.8 ; mises à jour des paquets système pendant les constructions.
- Compose : réseaux séparés, stockage PostgreSQL persistant, healthchecks et attente de disponibilité ; PostgreSQL non publié.
- Scripts de validation indépendante, inspection SQL en lecture seule, sauvegarde et déploiement manuel.
- CI : tests, couverture, build, audit npm, SBOM, scans système et parcours navigateur.
- Publication GHCR exclusivement manuelle, après validation et confirmation ; procédure de déploiement/rollback préparée.

## Vérifications réellement exécutées

| Contrôle | Résultat final |
|---|---|
| Maven Wrapper, Java 17 | Fonctionnel |
| Maven clean verify | **48 tests, 0 échec, 0 erreur, 0 ignoré** ; JAR construit |
| JaCoCo | **251/316 lignes, soit 79,4 %** ; **91/196 branches, soit 46,4 %** |
| SBOM CycloneDX | **113 composants Maven résolus**, génération validée |
| Tests Node du service HTTP | **7/7 réussis** |
| Tests React/Vitest | **6/6 réussis** |
| ESLint | Réussi |
| Build Vite | Réussi, également dans l’image Docker |
| Parcours Playwright | **2/2 réussis** sur les images finales, bureau et mobile (17,0 s) |
| Docker Compose | Trois services sains ; base et backend sans port publié |
| Audit npm après correctifs compatibles | **0 vulnérabilité signalée** |
| Trivy système backend | **0 HIGH/CRITICAL** |
| Trivy système frontend | **0 HIGH/CRITICAL** après correction Nginx |
| Trivy SBOM Maven | **0 HIGH/CRITICAL** |
| Workflows GitHub Actions | Validés localement avec actionlint ; non déclenchés sur GitHub |
| git diff --check | Réussi ; avertissements de conversion LF/CRLF uniquement |

Les scans décrivent l’état de la base de vulnérabilités à leur date d’exécution ; ils ne constituent pas une garantie d’absence de toute vulnérabilité. Les JAR sont analysés à partir du SBOM Maven complet ; le scan des images cible leurs paquets système. Les rapports et journaux sont dans .local/security.

La couverture de branches reste à renforcer lors des évolutions futures. Les tests couvrent notamment concurrence des entrées et sorties, rollback réel en base, erreurs métier, archivage, ajustement versionné, adoption d’un ancien schéma, authentification, CSRF, droits et révocation de session.

### Corrections issues des vérifications

- Import BCrypt corrigé après la première compilation.
- Organisation des exports React corrigée pour ESLint ; tests HTTP adaptés aux en-têtes normalisés.
- Vulnérabilités npm corrigées avec npm audit fix, sans mise à jour majeure forcée.
- Révocation de session corrigée après un test initial en échec ; le test est conservé et passe.
- Délai du healthcheck Java adapté au démarrage observé.
- Paquets système et Nginx corrigés après les premiers scans ; aucune exception CVE n’a été ajoutée.
- Analyse Java fondée sur le SBOM pour éviter une identification heuristique coûteuse des JAR.
- Assertions navigateur renforcées pour attendre les données chargées et contrôler les quantités exactes.

## Commandes principales exécutées

Depuis la racine, sauf indication :

```text
git status --short
git diff, git diff --cached, git ls-files
git add -- backend/src/main backend/src/test frontend/src frontend/tests
git commit -m "chore: sauvegarde locale du travail semaine 3"
backend : mvn.cmd -B -DskipTests compile
backend : mvn.cmd -B verify
backend : .\mvnw.cmd -version
backend : .\mvnw.cmd -B clean verify
backend : .\mvnw.cmd -B cyclonedx:makeAggregateBom
frontend : npm.cmd install --save-dev vitest @testing-library/react @testing-library/user-event @testing-library/jest-dom jsdom @playwright/test
frontend : npm.cmd audit, npm.cmd audit fix
frontend : npm.cmd run lint
frontend : npm.cmd test
frontend : npm.cmd run build
frontend : npx.cmd playwright install chromium
frontend : npm.cmd run test:e2e
python scripts/validation.py up
docker compose --project-name stockpilot-validation --env-file .local/validation.env build
docker compose --project-name stockpilot-validation --env-file .local/validation.env up -d --no-build --wait --wait-timeout 600
python scripts/scan-images.py
docker compose ... ps, logs ; docker inspect ; nginx -v
docker run ... rhysd/actionlint:1.7.7 -color
git diff --check
```

Les builds Docker assemblent le JAR sans rejouer les tests à l’intérieur du build : la suite complète, qui nécessite Docker/Testcontainers, est exécutée séparément et dans la CI. Aucun test n’a été désactivé dans les vérifications.

## Démarrage et vérification

```sh
python scripts/validation.py up
```

Application : **http://localhost:18080**. Identifiants générés dans **.local/validation.env**, à consulter localement et à ne pas partager. L’arrêt avec python scripts/validation.py down conserve les données du volume.

Pour les tests :

```sh
cd backend
./mvnw verify
```

```sh
cd frontend
npm ci
npm run lint
npm test
npm run build
npm run test:e2e
```

Sous PowerShell : .\\mvnw.cmd, npm.cmd et npx.cmd si les scripts .ps1 sont bloqués.

## Ce qui reste avant la production

1. Inspecter et sauvegarder la base existante ; valider une restauration sur une copie, comparer son schéma et faire approuver le baseline approprié. Cette migration réelle n’a pas été exécutée.
2. Choisir l’hôte et le domaine, configurer HTTPS et le proxy de confiance, notamment les en-têtes de transfert et les adresses IP autorisées.
3. Fournir les secrets de production, créer les comptes initiaux et retirer le secret de bootstrap après initialisation.
4. Protéger les branches et environnements GitHub, puis autoriser explicitement un push et une publication GHCR si souhaité.
5. Définir supervision, rétention des sauvegardes, alertes et exercices de restauration.
6. Pour plusieurs instances backend, externaliser les sessions et la limitation de débit. La configuration livrée cible une instance.

Les workflows ont été vérifiés localement ; leur succès sur l’infrastructure GitHub ne peut être affirmé avant une exécution autorisée. Aucun domaine ni hébergeur n’a été choisi à votre place.

## Inventaire des fichiers

L’inventaire ci-dessous est généré à partir de Git après l’implémentation, hors fichiers générés et secrets ignorés.

### Fichiers modifiés (28)

- [.github/workflows/ci.yml](../.github/workflows/ci.yml)
- [backend/pom.xml](../backend/pom.xml)
- [backend/src/main/java/com/gestionstocks/backend/controller/ProduitController.java](../backend/src/main/java/com/gestionstocks/backend/controller/ProduitController.java)
- [backend/src/main/java/com/gestionstocks/backend/dto/MouvementStockDto.java](../backend/src/main/java/com/gestionstocks/backend/dto/MouvementStockDto.java)
- [backend/src/main/java/com/gestionstocks/backend/entity/MouvementStock.java](../backend/src/main/java/com/gestionstocks/backend/entity/MouvementStock.java)
- [backend/src/main/java/com/gestionstocks/backend/entity/Produit.java](../backend/src/main/java/com/gestionstocks/backend/entity/Produit.java)
- [backend/src/main/java/com/gestionstocks/backend/entity/TypeMouvement.java](../backend/src/main/java/com/gestionstocks/backend/entity/TypeMouvement.java)
- [backend/src/main/java/com/gestionstocks/backend/exception/GlobalExceptionHandler.java](../backend/src/main/java/com/gestionstocks/backend/exception/GlobalExceptionHandler.java)
- [backend/src/main/java/com/gestionstocks/backend/repository/MouvementStockRepository.java](../backend/src/main/java/com/gestionstocks/backend/repository/MouvementStockRepository.java)
- [backend/src/main/java/com/gestionstocks/backend/repository/ProduitRepository.java](../backend/src/main/java/com/gestionstocks/backend/repository/ProduitRepository.java)
- [backend/src/main/java/com/gestionstocks/backend/service/ProduitService.java](../backend/src/main/java/com/gestionstocks/backend/service/ProduitService.java)
- [backend/src/main/resources/application.properties](../backend/src/main/resources/application.properties)
- [backend/src/test/java/com/gestionstocks/backend/BackendApplicationTests.java](../backend/src/test/java/com/gestionstocks/backend/BackendApplicationTests.java)
- [backend/src/test/java/com/gestionstocks/backend/controller/ProduitControllerTest.java](../backend/src/test/java/com/gestionstocks/backend/controller/ProduitControllerTest.java)
- [backend/src/test/java/com/gestionstocks/backend/service/MouvementStockServiceTest.java](../backend/src/test/java/com/gestionstocks/backend/service/MouvementStockServiceTest.java)
- [backend/src/test/java/com/gestionstocks/backend/service/ProduitServiceTest.java](../backend/src/test/java/com/gestionstocks/backend/service/ProduitServiceTest.java)
- [frontend/README.md](../frontend/README.md)
- [frontend/eslint.config.js](../frontend/eslint.config.js)
- [frontend/index.html](../frontend/index.html)
- [frontend/package-lock.json](../frontend/package-lock.json)
- [frontend/package.json](../frontend/package.json)
- [frontend/public/favicon.svg](../frontend/public/favicon.svg)
- [frontend/src/App.css](../frontend/src/App.css)
- [frontend/src/App.jsx](../frontend/src/App.jsx)
- [frontend/src/GestionStock.jsx](../frontend/src/GestionStock.jsx)
- [frontend/src/index.css](../frontend/src/index.css)
- [frontend/src/services/mouvementsStock.js](../frontend/src/services/mouvementsStock.js)
- [frontend/tests/mouvementsStock.test.mjs](../frontend/tests/mouvementsStock.test.mjs)

### Fichiers créés (61)

- [.env.example](../.env.example)
- [.gitattributes](../.gitattributes)
- [.github/workflows/publish.yml](../.github/workflows/publish.yml)
- [.gitignore](../.gitignore)
- [README.md](../README.md)
- [backend/.dockerignore](../backend/.dockerignore)
- [backend/Dockerfile](../backend/Dockerfile)
- [backend/src/main/java/com/gestionstocks/backend/controller/AdminController.java](../backend/src/main/java/com/gestionstocks/backend/controller/AdminController.java)
- [backend/src/main/java/com/gestionstocks/backend/controller/AuthController.java](../backend/src/main/java/com/gestionstocks/backend/controller/AuthController.java)
- [backend/src/main/java/com/gestionstocks/backend/controller/CategorieController.java](../backend/src/main/java/com/gestionstocks/backend/controller/CategorieController.java)
- [backend/src/main/java/com/gestionstocks/backend/controller/ConsultationController.java](../backend/src/main/java/com/gestionstocks/backend/controller/ConsultationController.java)
- [backend/src/main/java/com/gestionstocks/backend/dto/ProduitDto.java](../backend/src/main/java/com/gestionstocks/backend/dto/ProduitDto.java)
- [backend/src/main/java/com/gestionstocks/backend/dto/ProduitRequete.java](../backend/src/main/java/com/gestionstocks/backend/dto/ProduitRequete.java)
- [backend/src/main/java/com/gestionstocks/backend/entity/Categorie.java](../backend/src/main/java/com/gestionstocks/backend/entity/Categorie.java)
- [backend/src/main/java/com/gestionstocks/backend/entity/Utilisateur.java](../backend/src/main/java/com/gestionstocks/backend/entity/Utilisateur.java)
- [backend/src/main/java/com/gestionstocks/backend/exception/MetierException.java](../backend/src/main/java/com/gestionstocks/backend/exception/MetierException.java)
- [backend/src/main/java/com/gestionstocks/backend/repository/CategorieRepository.java](../backend/src/main/java/com/gestionstocks/backend/repository/CategorieRepository.java)
- [backend/src/main/java/com/gestionstocks/backend/repository/UtilisateurRepository.java](../backend/src/main/java/com/gestionstocks/backend/repository/UtilisateurRepository.java)
- [backend/src/main/java/com/gestionstocks/backend/security/BootstrapAdmin.java](../backend/src/main/java/com/gestionstocks/backend/security/BootstrapAdmin.java)
- [backend/src/main/java/com/gestionstocks/backend/security/SecurityConfig.java](../backend/src/main/java/com/gestionstocks/backend/security/SecurityConfig.java)
- [backend/src/main/java/com/gestionstocks/backend/security/SessionAccountFilter.java](../backend/src/main/java/com/gestionstocks/backend/security/SessionAccountFilter.java)
- [backend/src/main/java/com/gestionstocks/backend/service/ConsultationService.java](../backend/src/main/java/com/gestionstocks/backend/service/ConsultationService.java)
- [backend/src/main/resources/application-dev.properties](../backend/src/main/resources/application-dev.properties)
- [backend/src/main/resources/application-prod.properties](../backend/src/main/resources/application-prod.properties)
- [backend/src/main/resources/db/migration/V1__schema_historique.sql](../backend/src/main/resources/db/migration/V1__schema_historique.sql)
- [backend/src/main/resources/db/migration/V2__stock_securise.sql](../backend/src/main/resources/db/migration/V2__stock_securise.sql)
- [backend/src/test/java/com/gestionstocks/backend/MigrationIntegrationTest.java](../backend/src/test/java/com/gestionstocks/backend/MigrationIntegrationTest.java)
- [backend/src/test/java/com/gestionstocks/backend/SecurityIntegrationTest.java](../backend/src/test/java/com/gestionstocks/backend/SecurityIntegrationTest.java)
- [backend/src/test/java/com/gestionstocks/backend/StockIntegrationTest.java](../backend/src/test/java/com/gestionstocks/backend/StockIntegrationTest.java)
- [backend/src/test/java/com/gestionstocks/backend/service/CsvTest.java](../backend/src/test/java/com/gestionstocks/backend/service/CsvTest.java)
- [backend/src/test/resources/application-test.properties](../backend/src/test/resources/application-test.properties)
- [compose.yml](../compose.yml)
- [docs/DEPLOIEMENT.md](../docs/DEPLOIEMENT.md)
- [docs/MIGRATION.md](../docs/MIGRATION.md)
- [docs/RAPPORT_IMPLEMENTATION.md](../docs/RAPPORT_IMPLEMENTATION.md)
- [frontend/.dockerignore](../frontend/.dockerignore)
- [frontend/.nvmrc](../frontend/.nvmrc)
- [frontend/Dockerfile](../frontend/Dockerfile)
- [frontend/nginx-main.conf](../frontend/nginx-main.conf)
- [frontend/nginx.conf](../frontend/nginx.conf)
- [frontend/playwright.config.js](../frontend/playwright.config.js)
- [frontend/src/components/Categories.jsx](../frontend/src/components/Categories.jsx)
- [frontend/src/components/MouvementsTable.jsx](../frontend/src/components/MouvementsTable.jsx)
- [frontend/src/components/ui.jsx](../frontend/src/components/ui.jsx)
- [frontend/src/format.js](../frontend/src/format.js)
- [frontend/src/pages/Administration.jsx](../frontend/src/pages/Administration.jsx)
- [frontend/src/pages/Dashboard.jsx](../frontend/src/pages/Dashboard.jsx)
- [frontend/src/pages/Login.jsx](../frontend/src/pages/Login.jsx)
- [frontend/src/pages/Mouvements.jsx](../frontend/src/pages/Mouvements.jsx)
- [frontend/src/pages/Produits.jsx](../frontend/src/pages/Produits.jsx)
- [frontend/src/services/api.js](../frontend/src/services/api.js)
- [frontend/src/services/useResource.js](../frontend/src/services/useResource.js)
- [frontend/tests/e2e/stock.spec.js](../frontend/tests/e2e/stock.spec.js)
- [frontend/tests/setup.js](../frontend/tests/setup.js)
- [frontend/tests/ui/parcours.test.jsx](../frontend/tests/ui/parcours.test.jsx)
- [frontend/vitest.config.js](../frontend/vitest.config.js)
- [scripts/backup.py](../scripts/backup.py)
- [scripts/deploy.sh](../scripts/deploy.sh)
- [scripts/inspect-existing.sql](../scripts/inspect-existing.sql)
- [scripts/scan-images.py](../scripts/scan-images.py)
- [scripts/validation.py](../scripts/validation.py)

# Publication, déploiement et reprise

## Publication

Le workflow Validation compile et teste le backend sur PostgreSQL Testcontainers, exécute lint/tests/build/audit npm, construit les deux images et lance Trivy sur leurs dépendances système et applicatives. Le workflow Publication manuelle GHCR n'est déclenché par aucun push : il exige workflow_dispatch avec confirmation PUBLIER. Configurer l'environnement GitHub publication avec approbation d'un responsable et protection des branches avant de l'utiliser.

Les images sont nommées ghcr.io/<organisation>/<depot>-backend:sha-<commit> et frontend:sha-<commit>. Un push ou une pull request déclenche uniquement la validation CI ; la publication reste manuelle. Aucun déploiement distant n'est configuré vers un hôte implicite.

La publication est réservée à `main`, après la validation complète et l'approbation de l'environnement `publication`. Le propriétaire peut approuver sa propre exécution ; son accès administrateur reste conservé. Les protections de `main` exigent les six jobs CI et interdisent force push et suppression, avec possibilité de dérogation administrateur.

Chaque image reçoit un tag `sha-<commit-complet>`, un tag `run-<numero-publication>-<tentative>` et les labels OCI URL/révision. Aucun tag `latest` n'est publié. Le label `org.opencontainers.image.source` est omis afin de ne pas demander un rattachement implicite au dépôt public. Pour un déploiement strictement reproductible, privilégier le digest `sha256` consigné dans le résumé du workflow.

La publication exige désormais que les deux packages existent déjà et que leur visibilité privée soit vérifiée par l'API avant tout envoi applicatif ; un package absent ou public bloque le workflow. La visibilité par défaut à la création n'est pas une garantie suffisante. Le workflow vérifie après publication la visibilité privée, le refus du téléchargement anonyme et le téléchargement authentifié des deux images par digest. Il démarre ensuite ces images sans reconstruction dans un projet Compose neuf `stockpilot-publication-<run>-<tentative>`, sur une base de test dédiée au runner, et vérifie frontend, connexion, rôle administrateur, dashboard et déconnexion. Il arrête cette pile après le contrôle ; aucune base locale ni aucun hébergement externe n'est concerné. L'artefact `publication-verification` contient uniquement le résultat sans secret.

Le jeton temporaire `GITHUB_TOKEN` possède `packages: write` uniquement dans le job de publication ; les permissions par défaut du dépôt restent en lecture. Pour télécharger localement un package privé, utiliser un PAT classique doté de `read:packages`, saisir ce PAT à l'invite de `docker login ghcr.io -u R410BB`, puis utiliser `docker pull <image>@<digest>`. Ne jamais placer ce PAT dans Git, une commande enregistrée ou une conversation. Les identifiants Git existants peuvent ne pas inclure ce droit de lecture des packages.

### État de la première tentative — 6 décembre 2026

La [publication n° 1](https://github.com/R410BB/gestion-stocks-devops/actions/runs/47663613779), commit `c032f7d3fac478152d6e61a829a492e53f47f700`, a envoyé les deux images avec les tags `sha-c032f7d3fac478152d6e61a829a492e53f47f700` et `run-1-2`. Le contrôle final a constaté une visibilité publique et a refusé la recette. Cette publication n'est pas validée.

Les deux nouveaux packages ont été retirés par le [workflow de retrait ciblé](https://github.com/R410BB/gestion-stocks-devops/actions/runs/47664801035), réussi. Le téléchargement anonyme des deux images a ensuite été contrôlé : HTTP 403. Aucun déploiement applicatif ni aucune modification de base existante n'a été effectué. La cause exacte de la visibilité publique à la création n'est pas confirmée.

Pour poursuivre, créer un PAT classique dédié avec `read:packages` et `write:packages`, puis exécuter `docker login ghcr.io -u R410BB` et saisir le PAT à l'invite masquée. Ne pas transmettre le PAT dans une conversation. Cette authentification permettra de préparer et contrôler les packages privés avant d'y envoyer l'application. Dans chaque package privé, vérifier **Package settings → Manage Actions access** et donner accès au dépôt `R410BB/gestion-stocks-devops`, en conservant la visibilité **Private** et sans hériter de droits publics. Si un package est public, ne pas y pousser l'application : GitHub ne permet pas de le rendre privé après coup. Les accès Packages de l'identifiant Git courant sont insuffisants pour cette préparation ; la publication privée et sa recette restent en attente.

## Première mise en service

1. Choisir explicitement l'hôte, le domaine, le stockage et la politique de sauvegarde.
2. Installer Docker/Compose ; définir .env avec des valeurs uniques et droits de lecture restreints. Utiliser APP_PROFILE=prod et API_DOCS_ENABLED=false.
3. Pour une base existante, suivre MIGRATION.md et valider la restauration d'abord. Un nouveau volume Compose est indépendant de la base native locale.
4. Définir les deux variables d'images immuables, puis docker compose pull backend frontend et docker compose up -d --no-build --wait.
5. Terminer HTTPS avec un proxy de confiance devant 127.0.0.1:8080. Le cookie Secure du profil prod nécessite HTTPS. Transmettre Host et X-Forwarded-Proto et conserver les ports internes privés.
6. Vérifier connexion, rôles, création, mouvement, historique, export, santé et déconnexion.
7. Retirer BOOTSTRAP_ADMIN_PASSWORD après création du premier compte (la configuration Compose accepte une valeur vide pour un environnement déjà initialisé). Créer au moins un second administrateur et stocker les accès dans un gestionnaire de secrets.

PostgreSQL et le backend n'ont aucun port publié par Compose. Nginx applique une limite aux tentatives de connexion. Pour plusieurs instances backend, prévoir un stockage de session partagé et une limitation de débit distribuée. La configuration livrée cible une instance backend.

## Mise à jour

Garder le couple d'images précédent, les versions de migration et une sauvegarde vérifiée. Suspendre les écritures si nécessaire, examiner les migrations, puis utiliser scripts/deploy.sh manuellement sur l'hôte autorisé. Le script fait une sauvegarde avant le remplacement des images ; il ne décide pas de la compatibilité d'un changement de schéma.

## Rollback

Rétablir BACKEND_IMAGE et FRONTEND_IMAGE avec le dernier couple validé, puis docker compose up -d --no-build --wait, uniquement si le schéma reste compatible. Une ancienne image ne peut pas annuler une migration. En cas de restauration, restaurer sur un nouveau volume/base et basculer après comparaison des données ; conserver la base d'origine.

## Exploitation

- Surveiller disponibilité HTTPS, taux d'erreurs, latence, saturation mémoire/disque et âge de la dernière sauvegarde.
- L'endpoint interne /actuator/health inclut la connectivité base ; les détails sont masqués.
- Centraliser les journaux sans mots de passe, cookies ou en-têtes CSRF.
- Sauvegardes quotidiennes au minimum selon le besoin, copies chiffrées hors hôte et exercices de restauration réguliers.
- Arrêter avec docker compose down si nécessaire ; ne pas utiliser down -v sur des données à conserver.
- Faire tourner les mots de passe et vérifier les dépendances/images avant chaque promotion.

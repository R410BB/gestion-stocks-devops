# Publication, déploiement et reprise

La cible retenue pour le module DevOps est le **déploiement continu local**, décrit dans [CD_LOCAL.md](CD_LOCAL.md). Aucun hébergement Internet n'est prévu. Les sections de mise en service externe ci-dessous sont une référence facultative, hors du périmètre académique.

## Publication

Le workflow Validation compile et teste le backend sur PostgreSQL Testcontainers, exécute lint/tests/build/audit npm, construit les deux images et lance Trivy sur leurs dépendances système et applicatives. La publication privée se déclenche après une CI `push` réussie sur `main`, avec vérification du dernier SHA et approbation obligatoire de l'environnement `publication`. Le déclenchement manuel `workflow_dispatch` avec confirmation PUBLIER reste disponible. Les PR et forks ne sont pas éligibles.

Les images sont nommées ghcr.io/<organisation>/<depot>-backend:sha-<commit> et frontend:sha-<commit>. Une fois la publication et sa recette réussies, l'agent local déploie automatiquement les digests validés. Aucun déploiement distant n'est configuré vers un hôte implicite.

La publication est réservée à `main`, après la validation complète et l'approbation de l'environnement `publication`. Le propriétaire peut approuver sa propre exécution ; son accès administrateur reste conservé. Les protections de `main` exigent les six jobs CI et interdisent force push et suppression, avec possibilité de dérogation administrateur.

Chaque image reçoit un tag `sha-<commit-complet>`, un tag `run-<numero-publication>-<tentative>` et les labels OCI URL/révision. Aucun tag `latest` n'est publié. Le label `org.opencontainers.image.source` est omis afin de ne pas demander un rattachement implicite au dépôt public. Pour un déploiement strictement reproductible, privilégier le digest `sha256` consigné dans le résumé du workflow.

La publication exige désormais que les deux packages existent déjà et que leur visibilité privée soit vérifiée par l'API avant tout envoi applicatif ; un package absent ou public bloque le workflow. La visibilité par défaut à la création n'est pas une garantie suffisante. Le workflow vérifie après publication la visibilité privée, le refus du téléchargement anonyme et le téléchargement authentifié des deux images par digest. Il démarre ensuite ces images sans reconstruction dans un projet Compose neuf `stockpilot-publication-<run>-<tentative>`, sur une base de test dédiée au runner, et vérifie frontend, connexion, rôle administrateur, dashboard et déconnexion. Il arrête cette pile après le contrôle ; aucune base locale ni aucun hébergement externe n'est concerné. L'artefact `publication-verification` contient uniquement le résultat sans secret.

Les packages privés sont indépendants du dépôt public. Le workflow utilise le secret `GHCR_PUBLISH_TOKEN` de l'environnement protégé `publication`, pour la connexion GHCR et les contrôles API. Il s'agit d'un PAT dédié aux Packages, chiffré avec la clé publique GitHub avant enregistrement ; sa valeur n'est jamais écrite dans le dépôt ni dans les rapports. Le `GITHUB_TOKEN` du workflow conserve uniquement `contents: read`. Le secret Packages n'est disponible qu'après approbation du job de publication. Le renouveler avant son expiration et supprimer l'ancien jeton après remplacement.

Pour télécharger localement un package privé, utiliser un PAT classique doté de `read:packages`, saisir ce PAT à l'invite de `docker login ghcr.io -u R410BB`, puis utiliser `docker pull <image>@<digest>`. Ne jamais placer ce PAT dans Git, une commande enregistrée ou une conversation. Les identifiants Git existants peuvent ne pas inclure ce droit de lecture des packages.

### État de la première tentative — 6 décembre 2026

La [publication n° 1](https://github.com/R410BB/gestion-stocks-devops/actions/runs/47663613779), commit `c032f7d3fac478152d6e61a829a492e53f47f700`, a envoyé les deux images avec les tags `sha-c032f7d3fac478152d6e61a829a492e53f47f700` et `run-1-2`. Le contrôle final a constaté une visibilité publique et a refusé la recette. Cette publication n'est pas validée.

Les deux nouveaux packages ont été retirés par le [workflow de retrait ciblé](https://github.com/R410BB/gestion-stocks-devops/actions/runs/47664801035), réussi. Le téléchargement anonyme des deux images a ensuite été contrôlé : HTTP 403. Aucun déploiement applicatif ni aucune modification de base existante n'a été effectué. La cause exacte de la visibilité publique à la création n'est pas confirmée.

À la fin de cette première tentative, la publication privée et sa recette restaient en attente d'une authentification Packages. Ce constat décrit cette phase et ne remplace pas les résultats des exécutions ultérieures.

### Reprise avec des packages privés préparés

Après la connexion Docker du propriétaire, les deux packages ont été recréés avec le tag `bootstrap-private`, contenant uniquement une image vide sans application, fichier ni secret. L'API GitHub a confirmé **Private** pour les deux packages et l'accès anonyme a été refusé avant toute publication applicative. Ce tag d'amorçage ne doit jamais être utilisé pour démarrer StockPilot.

Le secret d'environnement décrit ci-dessus permet de publier sans lier les packages au dépôt public ni hériter de ses permissions. Une migration ultérieure vers le `GITHUB_TOKEN` nécessiterait un accès explicite sous **Package settings → Manage Actions access**, en conservant **Private**, puis le retrait du PAT d'environnement. Pour l'état réel de la publication et ses digests, consulter le résumé du dernier workflow réussi et son artefact `publication-verification`.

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

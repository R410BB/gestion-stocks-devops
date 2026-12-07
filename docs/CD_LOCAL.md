# CI/CD local pour la présentation académique

L'application reste sur la machine de présentation. Aucun hébergement, domaine, tunnel, port entrant Internet ou service payant n'est nécessaire. GitHub héberge la CI et GHCR les images **privées** ; seul le navigateur local accède à StockPilot.

## Chaîne livrée

```mermaid
flowchart LR
    P[Push sur main] --> C[CI sur runners GitHub]
    C --> G[Contrôle du dernier main et de la CI]
    G --> A[Approbation publication par le propriétaire]
    A --> R[Images privées GHCR et recette par digest]
    R --> L[Agent local : lecture API toutes les 30 s]
    L --> S[Sauvegarde et contrôle des migrations]
    S --> D[Compose local :18083]
    D --> H[Santé + connexion + dashboard]
    H -->|échec| B[Retour aux images précédentes]
```

Les pull requests exécutent la CI sur les runners **hébergés par GitHub**, mais ne déclenchent pas de publication ni de déploiement local. Une CI `push` réussie sur `main` déclenche automatiquement `publish.yml`. Le contrôle `gate` vérifie que son commit est encore le dernier `main` et que les six jobs CI ont réussi. Une ancienne CI ne peut pas publier un nouveau commit non testé. La commande manuelle `workflow_dispatch` avec `PUBLIER` reste disponible.

La publication rejoue les validations, attend l'approbation de l'environnement `publication`, vérifie les packages privés, publie les tags `sha-<commit>` / `run-<numéro>-<tentative>`, puis télécharge les digests et démarre une pile de recette neuve. Une publication qui échoue n'est jamais déployée par l'agent local.

## Pourquoi aucun Self-hosted Runner dans ce dépôt public

GitHub [déconseille les runners auto-hébergés sur les dépôts publics](https://docs.github.com/en/actions/reference/security/secure-use), car des workflows non fiables peuvent compromettre durablement la machine. Un label de runner et un `if` dans un workflow ne constituent pas une frontière d'isolation. Les groupes de runners limités à certains workflows ne sont pas une protection disponible ici pour ce compte personnel.

La solution retenue est un **agent CD local par interrogation**, pas un runner GitHub :

- aucun runner enregistré et aucun job GitHub exécuté sur cette machine ;
- aucun webhook ou serveur de commande entrant ;
- aucune extraction de code, aucun `git pull`, `checkout`, `npm`, Maven ou script téléchargé ;
- seul un rapport JSON borné, authentifié et vérifié est lu depuis GitHub ;
- seul le contrôleur installé et explicitement revu peut lancer le Compose local fixe.

Ce choix réalise une livraison continue avec approbation de publication, suivie d'un déploiement local automatique. Il ne faut pas présenter l'approbation comme une étape automatique.

## Politique d'acceptation d'une version

Le contrôleur vérifie le dépôt et son identifiant, le propriétaire, `main`, le workflow `publish.yml`, le type d'événement, tous ses jobs, la CI `push` du même SHA et l'approbation réelle de l'environnement `publication` par le propriétaire. Les forks, pull requests, versions anciennes lors d'un déploiement normal et rapports incomplets sont refusés.

L'artefact `publication-verification` doit être unique, non expiré, inférieur à 64 Kio et correspondre à son SHA-256 fourni par GitHub. Son ZIP doit contenir uniquement `result.json`, de moins de 16 Kio. Aucune extraction sur disque ni exécution de son contenu n'a lieu. Les identifiants de publication, le SHA, les deux noms d'images et tous les résultats de recette sont contrôlés.

Enfin, l'API Packages doit confirmer **Private**, les deux tags doivent correspondre au digest attendu, et l'accès anonyme doit être refusé. Les images sont téléchargées par digest ; leur label de révision et leur utilisateur non privilégié sont inspectés. Un tag mutable, un autre registre ou un autre dépôt ne sont jamais acceptés.

## Installation locale

Prérequis : Windows, Python 3.12, Git Credential Manager connecté au dépôt, Docker Desktop avec moteur Linux, connexion GHCR (`docker login ghcr.io -u R410BB`) et accès Internet sortant à GitHub/GHCR. Aucun jeton ne doit être collé dans une commande enregistrée ou une conversation.

Depuis une copie revue et propre du dépôt :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/install-local-cd.ps1
```

Le contournement de stratégie ne s'applique qu'à ce processus PowerShell et ne change pas la politique globale de Windows. L'installation copie exclusivement le contrôleur et `compose.cd.yml` dans `.local/cd-agent/installed`, avec un manifeste de leurs empreintes. Une modification ultérieure des fichiers installés provoque un refus ; un `git pull` ne met pas à jour ce contrôleur. Pour mettre à jour sa logique, revoir les changements puis relancer explicitement l'installateur.

La tâche **StockPilot-Local-CD** exécute `pythonw.exe` dans la session de l'utilisateur, sans élévation à l'exécution et sans fenêtre, à l'ouverture de session. Elle démarre aussi immédiatement après installation. Le code peut être lancé ponctuellement pour inspection :

```powershell
python scripts/local_cd.py once
python scripts/local_cd.py status
```

Les appels concurrents sont refusés par un verrou interprocessus ; attendre la fin d'une opération et réessayer. Si la création de tâche est interdite par Windows, exécuter l'installation du contrôleur puis son mode surveillant dans un terminal dédié :

```powershell
python scripts/local_cd.py install
python .local/cd-agent/installed/runner.py watch --interval 30
```

Dans ce dernier cas, le terminal doit rester ouvert. Pour l'automatisme après redémarrage, ouvrir Docker Desktop et vérifier la tâche Windows. Le processus attend une publication valide lorsqu'il n'y en a pas encore pour le dernier `main` ; la version locale courante continue de fonctionner.

## Accès et isolation des données

| Environnement | Accès local | Projet / volume PostgreSQL |
|---|---|---|
| Démonstration métier, conservée | localhost:18081 | stockpilot-demo / stockpilot-demo_postgres_data |
| Validation E2E, conservée | localhost:18080 | stockpilot-validation / stockpilot-validation_postgres_data |
| Déploiement CD académique | **localhost:18083** | stockpilot-cd / stockpilot-cd_postgres_data |
| Exercice de rollback uniquement | localhost:18084 pendant le test | stockpilot-cd-exercise / stockpilot-cd-exercise_postgres_data |

La base native historique n'est jamais contactée. La base CD est créée vide : les produits et comptes de démonstration ne sont pas copiés. L'administrateur CD est `cd-admin` ; son mot de passe aléatoire est dans **.local/stockpilot-cd/credentials.json**, hors Git. Aucun mot de passe ne doit être publié dans les diapositives.

Le Compose CD ne contient aucun `build`, montage de répertoire hôte ou socket Docker. Seul le frontend publie `127.0.0.1:18083`. PostgreSQL reste sur un réseau interne et les trois services possèdent leurs réseaux, volume et identité d'installation dédiés. Des ressources existantes étrangères portant les mêmes noms sont refusées. Les conteneurs applicatifs sont sans privilèges, sans capacités Linux et avec racine en lecture seule ; les écritures temporaires passent par des `tmpfs` bornés. Les limites mémoire évitent une croissance non bornée.

Les jetons restent en mémoire après lecture de Git Credential Manager / du coffre Docker. Le contrôleur n'effectue que des **GET** GitHub. Un jeton lecteur dédié via `STOCKPILOT_GITHUB_TOKEN` est préférable à un accès Git de développement plus large ; il doit pouvoir lire contenu, Actions/artefacts et approbations. Pour GHCR, `read:packages` suffit au déploiement local. Le jeton de publication demeure séparé dans le secret chiffré de l'environnement GitHub `publication`. Les identifiants runtime, états, sauvegardes et journaux restent sous `.local/`, ignoré par Git.

## Santé, sauvegarde et rollback

Avant chaque remplacement, le contrôleur :

1. vérifie l'identité des ressources et les digests ;
2. lit les SQL du JAR sans l'exécuter et compare leur manifeste à celui de la version courante ;
3. crée un `pg_dump` de la seule base CD et vérifie sa lisibilité avec `pg_restore --list` ;
4. démarre Compose sans reconstruction et attend les trois healthchecks ;
5. vérifie frontend, CSRF, connexion, dashboard authentifié et déconnexion ;
6. enregistre la nouvelle version comme courante seulement après réussite.

Les sauvegardes sont dans `.local/stockpilot-cd/backups`. Elles sont locales, non chiffrées par ce script, et ne sont jamais envoyées à GitHub. La comparaison des migrations est volontairement stricte : tout ajout ou changement de SQL versionné bloque l'automatisme. Les autres formats (scripts répétables, migrations Java ou emplacements imbriqués) sont refusés, jamais ignorés. Le Compose impose Hibernate `validate`, désactive l'initialisation SQL, le baseline et le nettoyage Flyway, et fixe l'emplacement des migrations. Une évolution de schéma nécessite une procédure séparée sur une copie ; aucune restauration automatique de données n'est tentée.

Si le candidat n'est pas sain, les **anciens digests** sont redémarrés automatiquement sur la même base, puis revérifiés. Le candidat est placé en attente pour éviter une boucle de redéploiement. Si le premier déploiement échoue, les services applicatifs sont arrêtés et la nouvelle base est conservée. Si la récupération échoue elle aussi, l'état et les sauvegardes restent disponibles pour intervention ; aucune base n'est effacée.

Pour un rollback opérateur vers la précédente version saine :

```powershell
python scripts/local_cd.py rollback
python scripts/local_cd.py status
```

Le rollback place la version quittée en attente. Le prochain sondage ne la redéploie pas automatiquement. Pour l'autoriser à nouveau :

```powershell
python scripts/local_cd.py resume
```

Une publication ultérieure distincte peut être déployée normalement. Aucun `down -v`, `prune` ou `pg_restore` de données n'est utilisé. Pour arrêter l'agent tout en conservant l'application :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/install-local-cd.ps1 -Stop
```

Pour arrêter aussi les seuls services CD, puis redémarrer les images déjà validées en cache, même sans nouveau téléchargement :

```powershell
python scripts/local_cd.py stop
python scripts/local_cd.py start
```

## Vérifications reproductibles

```powershell
python -m unittest discover -s scripts/tests -v
```

Les tests couvrent les artefacts piégés ou altérés, les images étrangères/injectées, les forks/PR, l'absence d'approbation, une CI échouée, les volumes/réseaux partagés, les ports publics, les montages hôte, les migrations incompatibles, l'idempotence et la récupération d'un candidat non sain.

Exercice réel avec deux publications réussies, sur la cible d'exercice uniquement :

```powershell
python scripts/check-cd-rollback.py --baseline-run <ancienne-publication> --candidate-run <publication-du-main-courant>
```

Ce test démarre l'ancienne version, crée un produit témoin de quantité 7, injecte une mauvaise configuration de port dans le candidat et attend l'échec de santé. Il vérifie le rollback réel, la disponibilité de l'ancienne version et la conservation exacte du produit. Les services d'exercice sont arrêtés à la fin ; leur volume reste conservé. Le rapport est `.local/stockpilot-cd-exercise/rollback-drill.json`.

La vérification complète de la chaîne consiste à pousser un commit, constater la CI verte et le déclenchement automatique de publication, approuver `publication`, puis attendre l'événement `deployed` de l'agent sans lancer `once`. Vérifier également un rollback opérateur et sa mise en attente, puis `resume` et le redéploiement automatique. Les preuves locales sont `state.json`, `events.jsonl`, les sauvegardes et le rapport d'exercice.

## Étapes manuelles et limites

- **Manuel, une fois :** authentifications Git/GHCR, installation revue du contrôleur et de la tâche ; accès Windows au planificateur si nécessaire.
- **Manuel par publication :** approbation de l'environnement protégé `publication` ; `PUBLIER` est seulement l'alternative au déclenchement après CI.
- **Automatique ensuite :** téléchargement par digest, sauvegarde, contrôle de schéma, déploiement, santé et rollback sur échec.
- **Disponibilité locale :** machine allumée, session ouverte et Docker Desktop actif. Internet est nécessaire pour recevoir une nouvelle version ; l'application déjà déployée peut fonctionner hors ligne.
- **Limites :** courte indisponibilité possible pendant le remplacement ; instance unique ; pas de haute disponibilité ni de migration de schéma automatique. Les artefacts GitHub ont une durée de rétention : une ancienne publication expirée n'est pas revalidable pour un rollback distant. Conserver les sauvegardes et les images nécessaires à la présentation.
- **Périmètre terminé :** présentation académique locale. L'hébergement public, un domaine, HTTPS public et les achats restent hors périmètre.

# Adoption de la base existante

Aucune migration n'a été appliquée à la base existante pendant l'implémentation. Par défaut, Flyway refuse un schéma non vide sans historique. Ne pas activer automatiquement le baseline dans les configurations communes.

## Préparation obligatoire

1. Arrêter les écritures de l'ancienne application et conserver sa version ainsi que ses paramètres.
2. Relever la version de PostgreSQL, le schéma, les contraintes et les comptages avec `scripts/inspect-existing.sql` (lecture seule). Vérifier aussi les mouvements : types connus ENTREE/SORTIE, quantités positives, liens produits existants ou NULL.
3. Sauvegarder la base avec PostgreSQL 17 ou un client compatible avec le serveur. Le script `python scripts/backup.py` utilise PGHOST, PGPORT, PGDATABASE, PGUSER et PGPASSWORD de l'environnement ; il produit une archive ignorée par Git. Sous Windows, un PostgreSQL local est accessible depuis ce conteneur via PGHOST=host.docker.internal si sa configuration réseau l'autorise.
4. Restaurer cette archive dans une **nouvelle base isolée**, puis vérifier les comptages et les totaux. Ne pas utiliser pg_restore --clean sur la base d'origine.
5. Comparer son schéma à V1 : noms de tables/colonnes, types, identités/séquences, unicité de référence, clés étrangères et contrainte de type de mouvement. Corriger les écarts sur la copie avant de prévoir une migration réelle.

## Choix du baseline, sur la copie d'abord

- Produits **et** mouvements déjà présents et compatibles avec V1 : démarrage ponctuel avec SPRING_FLYWAY_BASELINE_ON_MIGRATE=true et SPRING_FLYWAY_BASELINE_VERSION=1.
- Seule la table produits existe : après comparaison complète de cette table, utiliser ponctuellement baseline version 0. V1 crée uniquement les tables absentes ; il ne corrige pas les structures existantes.
- Base vierge : aucun baseline ; V1 puis V2 s'appliquent normalement.
- Si un autre nom de contrainte limite les types de mouvements, l'identifier pendant l'inspection et préparer une migration complémentaire explicite. V2 remplace le nom standard Hibernate mouvements_stock_type_check.

V2 ajoute des colonnes et contraintes, une table catégories et les comptes. Il conserve toutes les lignes produits et mouvements. Les quantités avant/après, auteurs et motifs inconnus restent NULL. Les identités encore connues des produits sont copiées dans les mouvements existants, sans créer d'opération artificielle. Les dates historiques sont conservées telles quelles ; leur fuseau d'origine doit être identifié avant de les comparer aux nouvelles dates UTC.

Après le test : comparer produits, quantités, prix, références et nombre de mouvements avant/après ; essayer création, entrée, sortie, ajustement, recherche et archivage. Faire valider le résultat avant la migration réelle.

Retirer ensuite les deux paramètres de baseline. Conserver ddl-auto=validate, ne jamais revenir à update pour contourner un problème. Le test MigrationIntegrationTest valide l'adoption d'un ancien schéma représentatif ; il ne remplace pas l'inspection de votre base.

## Retour arrière

V2 n'a pas de migration destructive automatique inverse. Revenir uniquement à une image dont la compatibilité avec le schéma est confirmée. Si une restauration est nécessaire, la réaliser sur une **nouvelle base**, comparer les données et basculer explicitement l'application. Les écritures postérieures à la sauvegarde doivent être prises en compte ; ne pas écraser la base active.

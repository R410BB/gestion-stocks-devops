-- Lecture seule, à exécuter avant toute adoption de la base existante.
BEGIN READ ONLY;
SELECT table_name,column_name,data_type,is_nullable,column_default
FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position;
SELECT conrelid::regclass,conname,pg_get_constraintdef(oid) FROM pg_constraint
WHERE connamespace='public'::regnamespace ORDER BY conrelid,conname;
SELECT id,reference FROM produits WHERE quantite<0 OR prix<0 OR seuil_alerte<0
 OR nom IS NULL OR reference IS NULL;
SELECT reference,COUNT(*) FROM produits GROUP BY reference HAVING COUNT(*)>1;
SELECT COUNT(*) AS produits, SUM(quantite) AS stock, SUM(prix*quantite) AS valeur FROM produits;
COMMIT;

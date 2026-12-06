# Frontend StockPilot

Interface React en français : connexion, tableau de bord, produits, catégories, mouvements et administration.

Voir le [README du projet](../README.md) pour les variables, les rôles, la base de données et Docker.

```sh
npm ci
npm run dev
npm run lint
npm test
npm run build
```

Le serveur Vite transmet les appels /api au backend local sur le port 8081. En production, Nginx sert le build et assure ce proxy sur la même origine. Les mots de passe et les cookies de session ne sont pas stockés dans localStorage.

Pour les parcours navigateur : démarrer `python scripts/validation.py up` depuis la racine, installer Chromium avec `npx playwright install chromium`, puis lancer `npm run test:e2e`. Les tests utilisent uniquement la base de validation séparée.

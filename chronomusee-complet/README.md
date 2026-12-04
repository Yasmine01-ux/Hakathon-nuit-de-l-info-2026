# ChronoMusée 2046

Application Next.js (App Router) du musée fictif des inventions et réussites de 2006 à 2046.

## Installation

1. Installer Node.js 20 ou plus récent.
2. Décompresser le projet puis ouvrir un terminal dans `chronomusee/`.
3. Installer les dépendances : `npm install`.
4. Copier `.env.example` vers `.env.local` et renseigner `LLM_API_KEY` pour activer le copilote IA.
5. Lancer : `npm run dev`, puis ouvrir http://localhost:3000.

Sans clé IA, le copilote répond en mode dégradé à partir des fiches locales. Le mode IA utilise une API compatible OpenAI configurée avec `LLM_BASE_URL` et `LLM_MODEL`.

## Administration et données

- Les fiches sont dans `data/exhibits.json`.
- La base SQLite `data/logs.db` est créée automatiquement au premier accès aux logs.
- La page `/admin/logs` affiche les 200 derniers événements enregistrés.
- Protégez `/admin/logs` par une authentification avant toute mise en production.

## Organisation du code

- `app/` : pages, routes API et mise en page Next.js.
- `components/chat/` : interface du copilote.
- `components/layout/` : composants communs de présentation et gestion des erreurs.
- `components/museum/` : éléments propres au musée.
- `lib/data/` : chargement et recherche des fiches du musée.
- `lib/server/` : base SQLite, journaux et gestion centralisée des erreurs API.

## Déploiement

`better-sqlite3` nécessite un environnement Node.js avec disque persistant. Vercel et les plateformes serverless sans volume persistant ne conviennent pas à la conservation des logs SQLite. Utilisez un VPS ou un service Node.js avec stockage persistant.

## Remarques

Ce projet est un socle fonctionnel à personnaliser : les fiches sont des contenus de démonstration fictifs. Remplacez-les par les données validées du musée avant publication.

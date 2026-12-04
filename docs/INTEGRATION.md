# Brancher le projet du sujet général sur Café-Logs

## Prérequis

Café-Logs doit être démarré et accessible depuis votre application.

- `LOGS_URL` : URL du service Café-Logs (ex. `http://localhost:8000`).
- `INGEST_KEY` : clé secrète d'ingestion, configurée côté serveur dans l'environnement.
- Pour les intégrations backend, définir également `CAFE_LOGS_INGEST_KEY` avec la même clé dans l'environnement du service client.

**Important :** ne jamais intégrer `INGEST_KEY` dans le code frontend, le HTML ou un dépôt public.

Ajoutez dans le **projet du sujet général** les éléments suivants, puis reportez les chemins réels et les numéros de lignes dans la dernière colonne.

| Niveau | Fichier à ajouter / modifier dans votre projet | Rôle | Ce que ça capte |
|---|---|---|---|
| Frontend | `public/index.html` (ou `index.html`) : balise `<script>` ci-dessous | Charge la capture globale | `window.onerror`, promesses rejetées, `fetch` en échec |
| Frontend React | `src/ErrorBoundary.jsx` + enveloppe dans `src/main.jsx` | Erreurs de rendu des composants | Exceptions React avec nom du composant |
| Backend Python | `main.py` : initialisation `install(...)` | Middleware + handler `logging` | Exceptions, HTTP ≥ 400, `logging.error` |
| Backend Node | `server.js` : middleware Express | Capture des erreurs backend | Exceptions et erreurs HTTP |
| Base de données | Autour des requêtes SQL | `log.db_error(exc, requête)` | Erreurs SQL, connexion refusée, deadlock |
| Serveur web | `scripts/ship_log.py` lancé à côté de Nginx | Lit `error.log` | `[error]`, `[crit]`, `[warn]` Nginx |

## 1. Frontend (JavaScript ou React)

Copiez `static/errorlog-client.js` dans votre projet ou chargez-le depuis Café-Logs :

```html
<script
  src="LOGS_URL/static/errorlog-client.js"
  data-url="LOGS_URL"
  data-service="mon-front">
</script>
```

Le script doit être chargé **avant** votre code applicatif, car il enveloppe `fetch`.

Le navigateur envoie les événements vers :

`POST LOGS_URL/api/ingest/browser`

Aucune clé secrète n'est nécessaire côté navigateur. Le serveur impose lui-même la source `frontend` et applique des limites de taille et de fréquence.

Pour signaler manuellement une erreur :

```javascript
ErrorLog.capture(new Error("Erreur de test"), {
  component: "ui/Cart",
  context: { page: "/cart" }
});
```

**React** : créez `src/ErrorBoundary.jsx` :

```jsx
import React from 'react';

export default class ErrorBoundary extends React.Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error, info) {
    window.ErrorLog?.capture(error, {
      component: 'react/ErrorBoundary',
      context: { componentStack: info.componentStack }
    });
  }

  render() {
    return this.state.failed
      ? <p>Une erreur est survenue.</p>
      : this.props.children;
  }
}
```

Puis dans `src/main.jsx` :

```jsx
<ErrorBoundary>
  <App />
</ErrorBoundary>
```

## 2. Backend FastAPI

Copiez `sdk/errorlog_sdk.py` à côté de votre `main.py`.

Configurez la variable d'environnement `CAFE_LOGS_INGEST_KEY` avec votre clé secrète, puis initialisez le SDK :

```python
import os
from errorlog_sdk import install

log = install(
    app,
    url=os.environ["LOGS_URL"],
    key=os.environ["CAFE_LOGS_INGEST_KEY"],
    service="mon-api"
)
```

Le `request_id` envoyé par le frontend dans `X-Request-ID` est repris par le backend pour corréler les événements.

Ne placez jamais la clé directement dans le code source.

## 3. Base de données

Encadrez vos requêtes SQL :

```python
try:
    cur.execute(sql, params)
except Exception as exc:
    log.db_error(exc, sql)
    raise
```

SQLAlchemy : utilisez `@event.listens_for(engine, "handle_error")` pour appeler `log.db_error(ctx.original_exception, ctx.statement)`.

## 4. Backend Node / Express (`server.js`)

Configurez `CAFE_LOGS_INGEST_KEY` dans l'environnement du serveur Node.

```javascript
const LOGS = process.env.LOGS_URL + '/api/ingest';
const KEY = process.env.CAFE_LOGS_INGEST_KEY;

if (!KEY) {
  throw new Error('Missing CAFE_LOGS_INGEST_KEY');
}

const report = (rec) =>
  fetch(LOGS, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': KEY
    },
    body: JSON.stringify({ service: 'mon-api', ...rec })
  }).catch(() => {});

app.use((req, res, next) => {
  req.rid = req.get('x-request-id') || require('crypto').randomUUID();
  res.set('X-Request-ID', req.rid);
  next();
});

// ... vos routes ...

app.use((err, req, res, next) => {
  report({
    source: 'backend',
    component: req.route?.path || req.path,
    message: `${err.name}: ${err.message}`,
    stack_trace: err.stack,
    request_id: req.rid,
    http_status: 500,
    endpoint: `${req.method} ${req.path}`
  });

  res.status(500).json({
    detail: 'Erreur interne',
    request_id: req.rid
  });
});
```

## 5. Serveur web (Nginx)

Définissez `CAFE_LOGS_INGEST_KEY` dans l'environnement du processus qui lance le script, puis exécutez :

```bash
python scripts/ship_log.py /var/log/nginx/error.log --url LOGS_URL
```

Le script récupère la clé depuis `CAFE_LOGS_INGEST_KEY`.

Option `--from-start` pour rejouer le fichier existant.

## 6. Format d'ingestion (tout langage)

Pour les sources backend, API, base de données et serveur web :

`POST LOGS_URL/api/ingest`

En-tête obligatoire :

`X-API-Key: <INGEST_KEY>`

Le corps accepte un objet JSON ou une liste de 100 objets maximum.

Champs disponibles :

- `source` : `frontend`, `backend`, `database`, `api` ou `webserver`
- `component`
- `message`
- `level` : `WARN`, `ERROR` ou `CRITICAL`
- `stack_trace`
- `request_id`
- `http_status`
- `endpoint`
- `user_id`
- `service`
- `context`

Les valeurs sensibles telles que `password`, `token`, `secret`, `authorization`, `cookie` et `api_key` font l'objet d'un masquage côté serveur.

Pour le frontend, utilisez exclusivement :

`POST LOGS_URL/api/ingest/browser`

Cette route accepte un seul objet JSON, sans clé partagée.

## 7. Vérifier l'intégration

1. Démarrez Café-Logs.
2. Provoquez une erreur dans votre application.
3. Ouvrez le tableau de bord.
4. Filtrez par `service` ou recherchez le message.
5. Vérifiez que l'événement apparaît et que le `request_id` permet de retrouver les événements associés.

## À rendre au jury : tableau « fichier / ligne / rôle »

Copiez le tableau du début dans le dépôt du sujet général en remplaçant les chemins génériques par vos chemins réels et les numéros de lignes.

Exemple :

`src/ErrorBoundary.jsx:1-20 — capture les erreurs de rendu React et les envoie à Café-Logs.`

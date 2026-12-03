# Déploiement

Cible : **Railway** (Docker + PostgreSQL managé) pour une URL publique unique, sans CORS
inter-domaines grâce au proxy same-origin du frontend.

## Architecture de production

```
Internet
  │
  ▼
web (Next.js, port $PORT)
  ├── pages / assets
  └── /api/v1/*  ──proxy──►  api (FastAPI, port 8000)
                                  │
                                  ▼
                            PostgreSQL (plugin Railway)
```

Le navigateur n'appelle que le domaine du site web. Le cookie de session reste **first-party** et
`SameSite=Lax` ; aucun CORS n'est nécessaire en production. Le proxy Next ajoute
`X-Forwarded-For`, transmis au limiteur de connexion de l'API.

## Prérequis

- Compte Railway et dépôt GitHub public.
- `railway` CLI (ou le dashboard web).

## 1. Créer le projet et la base

```bash
railway login
railway init --name learnhub
railway add --plugin postgresql
```

Railway expose `DATABASE_URL` au service API. Le driver attendu est `postgresql+psycopg://` :

```bash
# dans les variables du service api
DATABASE_URL=postgresql+psycopg://${{Postgres.PGUSER}}:${{Postgres.PGPASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}
```

## 2. Service API

- Source : dépôt GitHub, **Root Directory** `backend`.
- Builder : Dockerfile (`backend/Dockerfile`).
- Variables :

| Variable | Valeur |
|---|---|
| `ENVIRONMENT` | `production` |
| `LOG_LEVEL` | `INFO` |
| `JWT_SECRET` | secret aléatoire ≥ 32 caractères (`openssl rand -hex 32`) |
| `JWT_EXPIRES_MINUTES` | `10080` |
| `COOKIE_SECURE` | `true` |
| `CORS_ORIGINS` | `["https://<domaine-web>"]` |
| `ARTIFACTS_DIR` | `/app/artifacts` |
| `CACHE_TTL_SECONDS` | `600` |
| `SEED` | `42` |
| `SEED_ANCHOR` | `2026-11-01` |
| `HYBRID_WEIGHTS` | `{"content":0.15,"tfidf":0.15,"embeddings":0.15,"item_cf":0.30,"svd":0.25}` |

`entrypoint.sh` applique Alembic, exécute le seed **si la base est vide**, puis entraîne les
modèles (`r{run_id}`). Les artefacts sont écrits dans `/app/artifacts` : attacher un **volume**
Railway à ce chemin pour survivre aux redéploiements, sinon les modèles sont réentraînés au
démarrage.

## 3. Service Web

- Source : même dépôt, **Root Directory** `web`.
- Builder : Dockerfile (`web/Dockerfile`).
- Variables :

| Variable | Valeur |
|---|---|
| `API_INTERNAL_URL` | URL privée du service API, ex. `http://api.railway.internal:8000` |
| `NEXT_PUBLIC_API_URL` | *(vide)* — le navigateur utilise `/api/v1` same-origin |

Le `Dockerfile` web produit un build `standalone` et écoute `$PORT`.

## 4. Domaine et vérifications

```bash
railway domain            # service web
curl -fsS https://<domaine>/api/v1/categories | head
curl -fsS https://<domaine>/health
```

Points de contrôle après déploiement :

1. `/` et `/catalogue` répondent 200.
2. Connexion `admin@learnhub.dev` / `Admin123!`, puis `/admin` affiche la comparaison.
3. Le laboratoire exécute un test live (sans cache) sur un apprenant.
4. Le tableau de bord change d'algorithme et affiche des raisons.
5. Les en-têtes `X-Content-Type-Options`, `X-Frame-Options` et `Cache-Control: no-store` sur
   `/api/v1/auth/*` sont présents.

## Sécurité production

L'API refuse de démarrer si, hors développement :

- `JWT_SECRET` est absent, trop court (< 32 caractères) ou commence par `dev-only` ;
- `COOKIE_SECURE` n'est pas `true`.

Le limiteur de connexion est en mémoire (5 échecs / 15 min / IP+email). En multi-réplicas,
compléter par un rate-limit au niveau du proxy. Les mots de passe sont hachés en Argon2 ; les
cookies sont `HttpOnly`, `Secure` et `SameSite=Lax`.

## Développement local (rappel)

```bash
cp .env.example .env
docker compose up --build      # db + api + web sur :3000 et :8000
```

Sans Docker : PostgreSQL accessible, puis `alembic upgrade head`, `python -m app.seed`,
`python -m app.recommendations.train`, `uvicorn app.main:app`, et `npm run dev` côté web.

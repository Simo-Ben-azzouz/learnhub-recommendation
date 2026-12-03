# LearnHub

Plateforme d’apprentissage en ligne (type Coursera) avec un moteur de recommandation **multi-algorithmes comparables**, livrée comme projet académique « Algorithmes de recommandation ».

## Fonctionnalités livrées

- **Authentification** : inscription, connexion, déconnexion, profil (`/auth/me`), JWT en cookie `HttpOnly` + Bearer, centres d’intérêt (onboarding), RBAC apprenant/admin.
- **Catalogue** : recherche (échappée), filtres catégorie/niveau/langue, tri (pertinence, popularité, note, nouveautés, durée), pagination bornée, détail cours avec leçons, avis, couvertures SVG déterministes servies par l’API.
- **Apprentissage** : inscription idempotente, consultation dédupliquée (24 h), complétion de leçons, progression, notation en upsert avec recalcul des agrégats, tableau de bord.
- **Recommandation** (6 algorithmes derrière la même interface) : `popularity`, `content` (TF-IDF), `item_cf`, `user_cf`, `mf` (FunkSVD biaisée/SGD, prédiction de note), `hybrid` (poids configurables). Cold-start, exclusion des cours vus/inscrits, raison explicite en français, cache PostgreSQL (TTL + invalidation), entraînement hors requête HTTP, artefacts versionnés `r{run_id}`.
- **Évaluation hors ligne réelle** (non fabriquée) : split temporel 80/20 par utilisateur (≥ 5 interactions), Precision/Recall/NDCG@5/10, MAP@10, Coverage@10, Diversity@10, RMSE/MAE (MF). Résultats générés dans [`EVALUATION.md`](EVALUATION.md) et `backend/evaluation_results/`.
- **Administration** : vue d’ensemble, catalogue d’algorithmes, comparaison des métriques d’évaluation, historique des runs, réentraînement asynchrone (202) avec polling.
- **Frontend** : Next.js 16 (App Router), React 19, TypeScript 6, Tailwind 4, design system clair/sombre (Inter, tokens sémantiques, mobile-first, focus/labels/états vides/squelettes), page `/design`.

## Stack (versions épinglées)

| Couche | Technologie |
|---|---|
| Web | Next.js 16.4.5, React 19.3.1, TypeScript 6.0.3, Tailwind 4.3.5, Recharts 3.10.1 |
| API | FastAPI 0.162.2, SQLAlchemy 2.1.8, Alembic 1.20.1, Pydantic 2.14.3, psycopg 3.3.8, joblib 1.6.0 |
| ML | scikit-learn 1.9.1, NumPy 2.5.4, SciPy 1.18.1, pandas 3.1.1 |
| Données | PostgreSQL 18.6 (image Compose) |
| Runtime | Python 3.14, Node 24 |

## Démarrage rapide — Docker (cible Windows 11)

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Sous macOS/Linux : `cp .env.example .env && docker compose up --build`.

Services : web http://localhost:3000 · API http://localhost:8000 · docs http://localhost:8000/docs · santé http://localhost:8000/health · Postgres `localhost:5432`.

Au premier démarrage, l’API applique les migrations, exécute le seed déterministe (300 cours, 2 000 utilisateurs, 30 000 interactions, ~2 min) puis entraîne les 6 modèles (`artifacts/r*.joblib`). Les fins de ligne sont normalisées (`.gitattributes` + `Dockerfile`).

> Validation effectuée ici : `docker compose config` OK, builds/tests natifs OK. L’exécution runtime Docker Desktop n’a pas été lancée sur cet hôte macOS ; elle est à exécuter sur Windows 11.

## Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| Administrateur | `admin@learnhub.dev` | `Admin123!` |
| Apprenant actif | `simo@learnhub.dev` | `Learner123!` |
| Apprenant cold-start | `cold@learnhub.dev` | `Learner123!` |

## Développement natif

Prérequis : Python 3.14 + `uv`, Node 24, PostgreSQL accessible (`DATABASE_URL`).

```bash
# Backend
cd backend
uv sync
export DATABASE_URL="postgresql+psycopg://learnhub@127.0.0.1:55432/learnhub"
alembic upgrade head
python -m app.seed --force
python -m app.recommendations.train --force
uvicorn app.main:app --reload --port 8000

# Frontend (autre terminal)
cd web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

CORS dev accepte `http://localhost:3000` et `http://127.0.0.1:3000`.

## Évaluation (résultats réels)

```bash
cd backend
python scripts/evaluate.py --output-dir evaluation_results --copy-to ../EVALUATION.md
```

Produit `evaluation.csv`, `evaluation.json`, `evaluation.md`. Le rapport racine [`EVALUATION.md`](EVALUATION.md) est issu d’une exécution réelle (M4) — ne pas remplacer par des valeurs manuelles.

## Tests et qualité

```bash
cd backend
pytest                     # 106 passed (DB test : TEST_DATABASE_URL / learnhub_test)
ruff check app scripts tests && ruff format --check app scripts tests
mypy                       # strict, 63 fichiers

cd ../web
npm run typecheck
npm run build
```

## Structure

```text
backend/                 API FastAPI, domaine, recsys pur, adaptateur, seed, scripts d'évaluation
  app/recsys/            6 algorithmes, split/métriques/évaluation (pur : sans FastAPI/SQLAlchemy)
  app/recommendations/   dataset SQL, cache, entraînement, service, routes
  evaluation_results/    artefacts CSV/JSON/MD (exécution réelle)
web/                     Next.js 16 (App Router), design system, parcours apprenant, admin
docker-compose.yml       db + api + web
EVALUATION.md            rapport d'évaluation réel
ARCHITECTURE.md          décisions et invariants
PROJECT_MAP.md           avancement, vérifications, éléments en attente
```

## Hors périmètre

Paiement, certificats, chat, hébergement vidéo réel, notifications/e-mails, OAuth, import CSV externe, re-ranking MMR, tests statistiques. Lighthouse a11y ≥ 95 à mesurer en navigateur.

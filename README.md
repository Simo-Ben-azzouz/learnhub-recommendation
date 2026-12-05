# LearnHub

Plateforme d’apprentissage en ligne (type Coursera) avec un moteur de recommandation
**multi-algorithmes comparables**, livrée comme projet académique « Algorithmes de
recommandation ».

## Fonctionnalités livrées

- **Authentification** : inscription, connexion, déconnexion, profil (`/auth/me`), JWT en cookie
  `HttpOnly` + Bearer, centres d’intérêt (onboarding), deux rôles seulement : `admin` et
  `learner`. Limitation des tentatives de connexion (5 échecs / 15 min / IP+email).
- **Catalogue** : recherche (échappée), filtres catégorie/niveau/langue, tri (pertinence,
  popularité, note, nouveautés, durée), pagination bornée, détail cours avec leçons, avis,
  couvertures SVG déterministes servies par l’API.
- **Apprentissage** : inscription idempotente, consultation dédupliquée (24 h), complétion de
  leçons, progression, notation en upsert avec recalcul des agrégats, tableau de bord.
- **Recommandation** : six algorithmes derrière la même interface — `content` (catégoriel),
  `tfidf` (mots/bigrammes), `embeddings` (TF-IDF de caractères → SVD tronquée, LSA local),
  `item_cf` (item-item), `svd` (FunkSVD biaisée, prédiction de note), `hybrid` (5 composants
  pondérés) — plus `popularity` comme **baseline** explicite. Cold-start, exclusion des cours
  vus/inscrits, raison en français, cache PostgreSQL (TTL + invalidation), entraînement hors
  requête HTTP, artefacts versionnés `r{run_id}`. Détail des principes et formules dans
  [`ALGORITHMS.md`](ALGORITHMS.md).
- **Laboratoire admin** : comparaison des métriques réelles, fiche pédagogique par algorithme
  (formule, étapes, complexité, limites, paramètres, code source en lecture seule), test live
  sans cache sur un apprenant réel avec poids d’hybride personnalisables, historique des runs et
  réentraînement asynchrone.
- **Évaluation hors ligne réelle** (non fabriquée) : split temporel 80/20 par utilisateur
  (≥ 5 interactions), Precision/Recall/NDCG@5/10, MAP@10, Coverage@10, Diversity@10, RMSE/MAE
  (SVD). Résultats dans [`EVALUATION.md`](EVALUATION.md) et `backend/evaluation_results/`.
- **Frontend** : Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, design system
  clair/sombre (Inter, tokens sémantiques, mobile-first, focus/labels/états vides/squelettes),
  navigation mobile, en-têtes de sécurité.
- **Déploiement** : Docker Compose en local. Déploiement public gratuit (sans carte) : frontend Vercel (https://learnhub-phi-six.vercel.app) + backend FastAPI Vercel + base Neon Postgres (Free). Voir [DEPLOYMENT.md](DEPLOYMENT.md).

## Stack (versions épinglées)

| Couche | Technologie |
|---|---|
| Web | Next.js 16.4.5, React 19.3.1, TypeScript 6.0.3, Tailwind 4.3.5, Recharts 3.10.1 |
| API | FastAPI 0.162.2, SQLAlchemy 2.1.8, Alembic 1.20.1, Pydantic 2.14.3, psycopg 3.3.8, joblib 1.6.0 |
| ML | scikit-learn 1.9.1, NumPy 2.5.4, SciPy 1.18.1, pandas 3.1.1 |
| Données | PostgreSQL 18.6 (image Compose) |
| Runtime | Python 3.14, Node 24 |

## Démarrage rapide — Docker

```bash
cp .env.example .env
docker compose up --build
```

Services : web http://localhost:3000 · API http://localhost:8000 · docs
http://localhost:8000/docs · santé http://localhost:8000/health · Postgres `localhost:5432`.

Au premier démarrage, l’API applique les migrations, exécute le seed déterministe (300 cours,
2 000 utilisateurs, 30 000 interactions) puis entraîne les modèles (`artifacts/r*.joblib`).

> Docker Compose est validé par `docker compose config` et par les tests natifs ; l’exécution
> conteneurisée doit être faite sur un hôte disposant de Docker Desktop.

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

En développement, le CORS accepte `http://localhost:3000` et `http://127.0.0.1:3000`. En
production, le frontend proxifie `/api/v1` et aucun CORS inter-domaines n’est nécessaire.

## Évaluation (résultats réels)

```bash
cd backend
python scripts/evaluate.py --output-dir evaluation_results --copy-to ../EVALUATION.md
```

Produit `evaluation.csv`, `evaluation.json`, `evaluation.md`. Le rapport racine
[`EVALUATION.md`](EVALUATION.md) est issu d’une exécution réelle — ne pas remplacer par des
valeurs manuelles.

## Tests et qualité

```bash
cd backend
pytest                     # 116 passed (DB test : TEST_DATABASE_URL / learnhub_test)
ruff check app scripts tests && ruff format --check app scripts tests
mypy                       # strict, 0 erreur

cd ../web
npm run typecheck
npm run build
```

## Structure

```text
backend/                 API FastAPI, domaine, recsys pur, adaptateur, seed, scripts d'évaluation
  app/recsys/            6 algorithmes + baseline, features, split/métriques/évaluation
                         (pur : sans FastAPI/SQLAlchemy)
  app/recommendations/   dataset SQL, cache, entraînement, service, routes
  evaluation_results/    artefacts CSV/JSON/MD (exécution réelle)
web/                     Next.js 16 (App Router), design system, parcours apprenant, admin
docker-compose.yml       db + api + web
EVALUATION.md            rapport d'évaluation réel
ALGORITHMS.md            principes, formules, complexités et limites des algorithmes
DEPLOYMENT.md            déploiement Railway et sécurité production
ARCHITECTURE.md          décisions et invariants
PROJECT_MAP.md           avancement, vérifications, éléments en attente
```

## Hors périmètre

Paiement, certificats, chat, hébergement vidéo réel, notifications/e-mails, OAuth, import CSV
externe, re-ranking MMR, tests statistiques. Lighthouse a11y ≥ 95 à mesurer en navigateur.

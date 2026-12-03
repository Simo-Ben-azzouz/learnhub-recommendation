# LearnHub — Architecture

> Document de référence. Les décisions sont figées ; toute évolution passe par un ADR et une
> mise à jour de `PROJECT_MAP.md`.

## 1. Vue d'ensemble

LearnHub est un monorepo à trois processus :

| Processus | Technologie | Rôle |
|---|---|---|
| `db` | PostgreSQL 18.6 | source de vérité (catalogue, apprentissage, cache, runs) |
| `api` | FastAPI + SQLAlchemy 2.1 | domaine, auth JWT, moteur de recommandation, admin |
| `web` | Next.js 16.4 (App Router) | interface française, SSR + îlots clients |

Le moteur de recommandation est un package **pur** (`app/recsys`) : il ne connaît ni HTTP, ni ORM,
ni FastAPI. L'adaptateur `app/recommendations` construit un `Dataset` numpy à partir de SQL et
orchestre cache, raisons et versions de modèle.

## 2. Décisions d'architecture

| ADR | Décision | Motif |
|---|---|---|
| 01 | Monorepo, 3 conteneurs | Volume académique, un seul `docker compose up` |
| 02 | SQLAlchemy **sync** + psycopg 3, endpoints sync | Training CPU-bound ; tests déterministes ; pas de complexité async |
| 03 | `recsys` pur, sans FastAPI/SQLAlchemy | Testabilité, isolation exigée, imports vérifiés par test |
| 04 | Cache en PostgreSQL | Une brique de moins que Redis ; TTL et invalidation SQL triviaux |
| 05 | `BackgroundTasks` + `training_runs` | Pas de broker ; 6 fits < 60 s sur le seed |
| 06 | SSR Next → API avec JWT du cookie | Pas de BFF ; same-site `localhost` (les cookies ignorent le port) |
| 07 | FunkSVD biaisé (SGD) pour la MF | Prédit une note → RMSE/MAE réels, déterministe |
| 08 | `Recommender` = 3 méthodes ; `RatingPredictor` séparé | Respecte le contrat imposé sans priver l'évaluation de RMSE |
| 09 | Couvertures SVG générées par l'API | Zéro fichier, zéro dépendance réseau, zéro image cassée |
| 10 | Contenu catégoriel distinct du TF-IDF | Deux familles complémentaires : profil interprétable vs similarité lexicale |
| 11 | Embeddings = TF-IDF caractères → SVD (LSA local) | Sémantique latente sans Sentence Transformers : image légère, hors ligne |
| 12 | 6 algorithmes + baseline `popularity` | Référence honnête, repli cold-start, comparaison lisible |
| 13 | Proxy same-origin Next → API en production | Cookie first-party, pas de CORS inter-domaines |

### Pourquoi pas TypeScript 7 ?

TS 7.0.2 est stable mais n'expose pas d'API compilateur JavaScript avant 7.1.
`eslint-config-next@16.4.5` dépend de `typescript-eslint@8`, qui lit l'API compilateur.
Le projet épingle donc `typescript@6.0.3` (stable, supporté). Réévaluation à TS 7.1.

## 3. Modules backend

```
app/
  main.py          factory, CORS, request-id, handlers d'erreurs, montage des routers
  core/            config (pydantic-settings), logging JSON non bloquant, sécurité (Argon2/JWT)
  db/              Base déclarative, engine, session, dépendance get_db
  auth/            User + schemas + service + router (M2)
  catalog/         Category, Course, Lesson, couvertures SVG, router (M2)
  learning/        Enrollment, LessonCompletion, Rating, Interaction,
                   RecommendationCache, TrainingRun (M2/M3)
  recsys/          PUR : types, dataset, features, base, 6 algos + baseline,
                   reasons, split, metrics, evaluation, artifacts, registry
  recommendations/   adaptateur : dataset loader, cache, orchestration, router
  admin/             stats, comparaison, laboratoire, retrain
  seed/              content, generator, runner
web/                 Next.js 16 : app/, components/ui, lib, proxy /api/v1
```

### Invariants vérifiés

1. `app/recsys/**` n'importe que la stdlib, numpy, scipy, scikit-learn et `app.recsys`.
2. Aucun objet ORM ne franchit la frontière `recsys`.
3. Tie-break déterministe par `course_id` ; scores normalisés avant hybridation.
4. Toute recommandation expose `reason_code`, `reason` (français), `source_algo`, `model_version`.
5. Aucun événement postérieur au cutoff n'entre dans un `fit`.
6. Les paires (utilisateur, cours) du split de test sont exclues du dataset d'entraînement,
   y compris lors du calcul du RMSE : aucune fuite d'évaluation.
7. Les poids de l'hybride somment à 1 et couvrent exactement les cinq composants attendus.

## 4. Modèle de données

```
categories 1─n courses 1─n lessons
users 1─n user_interests n─1 categories
users 1─n enrollments n─1 courses
users 1─n lesson_completions n─1 lessons
users 1─n ratings n─1 courses           (unique user/course, score 1..5)
users 1─n interactions n─1 courses      (view | enroll | complete_lesson | rate)
users 1─n recommendation_cache          (unique user/algo/context/model_version)
training_runs                           (kind, status, params, metrics JSON)
```

Contraintes : FK `ON DELETE CASCADE`, `CHECK` sur `score`, `level`, `language`, `role`,
`interaction.type`, `training_runs.status` ; index composites `(user_id, created_at)` et
`(course_id, created_at)` pour le split et les tendances.

`courses.rating_avg`, `rating_count` et `enrollment_count` sont des agrégats d'affichage,
recalculés à chaque écriture de note/inscription ; ils ne servent jamais de vérité pour le moteur.

## 5. Flux

### 5.1 Seed

`generate(seed=42, anchor)` est une fonction pure : mêmes entrées → mêmes sorties, octet pour octet.
Le runner est idempotent (sortie silencieuse si `users` non vide, `--force` pour réinitialiser).

### 5.2 Entraînement

`DatasetBuilder` lit les interactions `created_at < cutoff`, construit :
`R` (users × items, implicite log(1+count)), `ratings` (creux),
`item_categorical_features` (attributs pondérés), `item_text_features` (TF-IDF mots/bigrammes),
`item_embeddings` (TF-IDF caractères → SVD 96), `user_interests`, `seen_items`.
`fit()` produit un artefact joblib et une `model_version`
(hash tronqué de `dataset_fingerprint + params`).

### 5.3 Service

`GET /recommendations?algo=&limit=` → validation de l'algo → cache
`(user_id, algo, context, model_version)` → hit ou `recommend()` → exclusion des cours suivis →
raisons → écriture cache → réponse. Latence et hit/miss logués.

Algorithmes exposés : `content`, `tfidf`, `embeddings`, `item_cf`, `svd`, `hybrid`, plus la
baseline `popularity`. Le laboratoire admin appelle les mêmes modèles avec `use_cache=false` et
des poids d'hybride optionnels, sans écrire en base.

### 5.4 Ré-entraînement

`POST /admin/models/retrain` → ligne `training_runs` (`queued`) → `202` immédiat →
`BackgroundTasks` → `running` → 7 fits → métriques holdout → `succeeded` → bump `model_version`
→ purge du cache. Le front interroge `GET /admin/training-runs/{id}`.

### 5.5 Évaluation

`scripts/evaluate.py` : split 80/20 chronologique par utilisateur (≥ 5 interactions) →
fit sur train (paires de test exclues) → ranking sur tous les cours non vus → métriques →
CSV/Markdown/JSON. Aucune métrique n'est écrite à la main.

### 5.6 Surface HTTP (M2)

| Méthode | Route | Accès |
|---|---|---|
| POST | `/api/v1/auth/register` | public (cookie + jeton) |
| POST | `/api/v1/auth/login` | public (cookie + jeton) |
| POST | `/api/v1/auth/logout` | public (supprime le cookie) |
| GET | `/api/v1/auth/me` | authentifié |
| PUT | `/api/v1/auth/interests` | authentifié (onboarding) |
| GET | `/api/v1/categories` | public |
| GET | `/api/v1/courses` | public (`q`, `category`, `level`, `language`, `sort`, pagination) |
| GET | `/api/v1/courses/{slug}` | public ou authentifié (état d'inscription) |
| GET | `/api/v1/courses/{slug}/ratings` | public |
| POST | `/api/v1/courses/{slug}/enroll` | authentifié, idempotent |
| POST | `/api/v1/courses/{slug}/view` | authentifié, dédupliqué 24 h |
| POST | `/api/v1/courses/{slug}/rating` | authentifié + inscrit, upsert |
| POST | `/api/v1/lessons/{id}/complete` | authentifié + inscrit, idempotent |
| GET | `/api/v1/me/enrollments` | authentifié |
| GET | `/api/v1/admin/overview` | administrateur |
| GET | `/api/v1/recommendations` | authentifié (`algo`, `limit`, `context`) |
| GET | `/api/v1/courses/{slug}/similar` | public (`algo`, `limit`) |
| GET | `/api/v1/admin/algorithms` | administrateur |
| GET | `/api/v1/admin/algorithms/{algo}/source` | administrateur (liste blanche) |
| POST | `/api/v1/admin/algorithms/{algo}/test` | administrateur (live, sans cache) |
| GET | `/api/v1/admin/users` | administrateur (recherche) |
| GET | `/api/v1/admin/evaluation` | administrateur (rapport réel) |
| POST | `/api/v1/admin/models/retrain` | administrateur, 202 asynchrone |
| GET | `/api/v1/admin/training-runs` | administrateur |
| GET | `/api/v1/admin/training-runs/{id}` | administrateur |

Erreurs uniformes `{code, message, details}` ; validation FastAPI → `validation_error` (422).
Toute mutation portant un en-tête `Origin` inconnu est rejetée (403 `origin_not_allowed`).

## 6. Sécurité

- Mots de passe : Argon2id (`argon2-cffi`), jamais loggés.
- JWT HS256, 7 jours, `sub` + `role` + `jti` ; cookie `HttpOnly`, `SameSite=Lax`, `Secure` en prod.
- Bearer accepté pour les tests et clients API.
- RBAC : `learner` / `admin`, vérifié par dépendance FastAPI.
- Garde `Origin` sur les méthodes mutantes (défense CSRF same-site).
- Aucun secret dans le code : hors développement, `JWT_SECRET` (≥ 32 caractères) et
  `COOKIE_SECURE=true` sont obligatoires, sinon l'API refuse de démarrer.
- Limiteur de connexion en mémoire : 5 échecs / 15 min / (IP+email), `429 too_many_attempts`.
- En-têtes `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
  `Permissions-Policy` ; `Cache-Control: no-store` sur `/auth/*`.
- En production, le frontend proxifie `/api/v1` : cookie first-party, pas de CORS inter-domaines.

## 7. Observabilité

Logging JSONL sur stdout via `QueueHandler` + `QueueListener` (non bloquant).
Événements : `model.train.start|end`, `model.load`, `rec.request`, `rec.cache.hit|miss`,
`rec.retrain.requested`, `auth.login.failed`, `auth.login.throttled`, `api.error`,
`seed.completed`.
Champs : `ts`, `level`, `event`, `request_id`, `user_id`, `algo`, `model_version`, `duration_ms`,
`n_items`, `cache`. Interdits : mot de passe, hash, token, e-mail complet, commentaire d'avis.

## 8. Évaluation

- Split : 80/20 chronologique par utilisateur, minimum 5 interactions.
- Pertinence binaire (interaction dans le test), NDCG binaire.
- Les paires de test sont exclues du dataset d'entraînement, y compris pour le calcul des
  notes prédites : le RMSE ne voit jamais une note utilisée pour ajuster le modèle.
- RMSE/MAE : notes du test, uniquement pour `svd`, seul modèle qui prédit une note.
- Coverage : cours distincts recommandés / catalogue publié.
- Diversity : `1 − similarité cosinus TF-IDF moyenne` intra-liste.
- Latence : p50/p95 hors cache, 200 utilisateurs échantillonnés.

## 9. Limites connues

- Cookie first-party via proxy same-origin ; un déploiement sur deux domaines distincts exigerait
  un BFF ou un domaine parent commun.
- Un seul split, pas d'intervalle de confiance ni de test statistique (hors périmètre).
- 30 000 interactions : suffisant pour la démonstration, faible pour la MF profonde.
- Pas de re-ranking MMR : la diversité est mesurée, pas optimisée.

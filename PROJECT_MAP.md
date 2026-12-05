# PROJECT_MAP — LearnHub

> Mémoire externe du projet. Toute fonctionnalité non connectée figure dans `[ORPHANS & PENDING]`
> et en est retirée dès qu'elle est terminée et vérifiée.
>
> **last_updated** : 2026-12-05 — Maintenance : réconciliation du schéma hérité (migration `7c0288991336`)

---

## [TECH_STACK]

Versions épinglées, vérifiées le 2026-11-08 sur npm, PyPI, endoflife.date et Docker Hub.

### Frontend (M5+)
| Paquet | Version | Note |
|---|---|---|
| node | 24.22.2-alpine | LTS maintenue jusqu'en 04/2028 |
| pnpm | 11.6.2 | via Corepack |
| next | 16.4.5 | Turbopack, `proxy.ts`, APIs requête async |
| react / react-dom | 19.3.1 | — |
| typescript | 6.0.3 | TS 7.0.2 exclu : API compilateur JS absente avant 7.1, incompatible `typescript-eslint@8` |
| tailwindcss | 4.3.5 | CSS-first `@theme`, pas de `tailwind.config.js` |
| shadcn (CLI) | 4.23.0 | composants vendorisés, style `new-york` |
| recharts | 3.10.1 | v2 dépréciée |
| next-themes / sonner / zod | 0.4.6 / 2.0.8 / 4.6.7 | — |
| vitest / vite | 5.1.0 / 8.3.6 | jsdom 31, Testing Library 16.3.3 |

### Backend
| Paquet | Version | Note |
|---|---|---|
| python | 3.14.10 | wheels cp314 disponibles partout |
| uv | 0.13.7 | lockfile reproductible |
| fastapi / uvicorn | 0.162.2 / 0.54.0 | — |
| sqlalchemy / alembic | 2.1.8 / 1.20.1 | sync + psycopg 3 |
| psycopg[binary] | 3.3.8 | psycopg2 déprécié |
| pydantic / pydantic-settings | 2.14.3 / 2.16.2 | — |
| pyjwt / argon2-cffi | 2.15.1 / 25.1.0 | `python-jose` et `passlib` exclus |
| scikit-learn / numpy / pandas / scipy | 1.9.1 / 2.5.4 / 3.1.1 / 1.18.1 | pandas 3 = copy-on-write |
| pytest / pytest-cov / httpx | 9.2.0 / 7.1.0 / 0.28.1 | — |
| ruff / mypy | 0.17.4 / 2.4.1 | — |
| postgres | 18.6-alpine | volume monté sur `/var/lib/postgresql` |

### ADR
- **ADR-01** — Monorepo `backend/` + `frontend/`, 3 conteneurs (db, api, web) ; pas de microservices.
- **ADR-02** — SQLAlchemy **sync** + psycopg 3 ; endpoints FastAPI sync (threadpool). Le training est CPU-bound, l'async n'apporte rien ici.
- **ADR-03** — `app/recsys` pur : numpy/scipy/sklearn uniquement, zéro import FastAPI/SQLAlchemy, vérifié par test.
- **ADR-04** — Cache de recommandations en PostgreSQL (`recommendation_cache`), pas de Redis.
- **ADR-05** — Ré-entraînement via `BackgroundTasks` + `training_runs`, pas de Celery.
- **ADR-06** — SSR Next → FastAPI avec JWT lu du cookie `HttpOnly` ; en production, proxy same-origin `/api/v1` du frontend vers l'API (pas de CORS inter-domaines, cookie first-party).
- **ADR-07** — MF = FunkSVD biaisé (SGD, seed fixe) : fournit une prédiction de note donc RMSE/MAE réels. Exposée sous le nom `svd`.
- **ADR-08** — `Recommender` = `fit`, `recommend`, `similar_items` exactement ; capacité séparée `RatingPredictor`.
- **ADR-09** — Visuels de cours = SVG déterministes servis par l'API (`/api/v1/covers/{slug}.svg`), zéro fichier, zéro image cassée.
- **ADR-10** — Contenu = attributs catégoriels (catégorie, niveau, langue, durée, note), distinct du TF-IDF lexical.
- **ADR-11** — Embeddings = TF-IDF de caractères 3-5 → SVD tronquée 96 dims (LSA local), sans Sentence Transformers : image légère, entraînement reproductible hors ligne.
- **ADR-12** — Sept modèles exposés : six algorithmes (`content`, `tfidf`, `embeddings`, `item_cf`, `svd`, `hybrid`) + `popularity` marqué **baseline** dans l'UI et l'API.

---

## [SYSTEM_FLOW]

```
seed(42, anchor) ──► PostgreSQL ──► DatasetBuilder(fenêtre train)
                                        │
                                        ▼
                                 fit(algo) × 7 ──► artifact joblib + model_version
                                        │
                                        ▼
   HTTP ──► auth JWT ──► cache (user, algo, context, model_version)
                                        │ hit ──► réponse
                                        │ miss ──► recommend() ──► reasons ──► cache ──► réponse
                                        │
POST /admin/models/retrain ──► 202 + run_id ──► thread ──► 7 fit ──► metrics
                                        └──► bump version ──► purge cache ──► UI poll

evaluate.py ──► split 80/20 chrono/user ──► fit(train) ──► rank(test)
            ──► métriques ──► CSV + MD + JSON ──► training_runs(kind=evaluation)
```

Points de contrôle : aucun `fit` dans le chemin HTTP ; split sans fuite temporelle ; cache invalidé
sur inscription/note et à chaque nouvelle version de modèle ; latence loguée par requête.

---

## [ARCHITECTURE]

```
backend/app/
  main.py            factory, CORS, request-id, garde Origin, erreurs
  core/              config, security, logging, pagination
  db/                base, session
  auth/              User, schemas, service, router
  catalog/           Category, Course, Lesson, covers SVG, router
  learning/          Enrollment, LessonCompletion, Rating, Interaction,
                     RecommendationCache, TrainingRun
  recsys/            PUR : types, dataset, base, 6 algos, reasons, split,
                     metrics, evaluation, artifacts, registry
  recommendations/   adaptateur : dataset loader, cache, orchestration, router
  admin/             stats, comparaison, retrain
  seed/              content, generator, runner
frontend/            M5+ : app/(auth), app/(app), components/ui, lib
docs/                DESIGN.md, evaluation/results.{csv,md,json}
```

Invariants :
1. `recsys` n'importe ni FastAPI, ni SQLAlchemy, ni `app.*` hors `recsys`.
2. Aucun ORM dans les algos : `Dataset` expose des matrices numpy et des index d'IDs.
3. Tie-break déterministe par `course_id` ; scores normalisés avant hybridation.
4. Toute recommandation porte `reason_code`, `reason` (FR), `source_algo`, `model_version`.
5. Aucune donnée temporelle postérieure au cutoff d'entraînement n'entre dans un fit.

Schéma : `users`, `categories`, `courses`, `lessons`, `user_interests`, `enrollments`,
`lesson_completions`, `ratings`, `interactions`, `recommendation_cache`, `training_runs`.

API : préfixe `/api/v1`, pagination `{items, page, page_size, total}`, erreurs `{code, message, details}`.

---

## [ORPHANS & PENDING]

| Élément | Type | Milestone | Statut | Preuve attendue |
|---|---|---|---|---|
| Design system | frontend | M5 | DONE | tokens clair/sombre, composants, build OK |
| Pages apprenant | frontend | M6 | DONE (a11y à mesurer) | build Next OK ; Lighthouse a11y ≥ 95 à vérifier en navigateur |
| Page admin comparaison + retrain | frontend | M7 | DONE | UI `/admin` + endpoints admin |
| Laboratoire d'algorithmes | frontend/backend | M8 | DONE | test live, source, poids, recherche utilisateur, 7 modèles |
| README + ALGORITHMS + DEPLOYMENT | doc | M8 | DONE | documentation alignée sur l'état livré |
| Déploiement public Railway | ops | M8 | EN ATTENTE | URL publique + smoke test |
| Lighthouse a11y ≥ 95 | frontend | M8 | EN ATTENTE | mesure navigateur |

### Vérifications M1 (exécutées le 2026-11-08)
- PostgreSQL local **16.2** (binaires `pgserver`, hôte macOS 13 incompatible avec Docker Desktop) ; image livrée : `postgres:18.6-alpine` (non exécutée ici).
- Seed ancré au 2026-11-01, graine 42 : 300 cours (20 froids), 2 000 utilisateurs (100 froids), 30 000 interactions, 2 721 leçons, 5 368 inscriptions, 16 038 complétions, 2 249 notes.
- Distribution longue traîne : top 10 % des cours = 34,1 % des interactions, médiane 76, max 1 127, min 13, 280/280 cours chauds touchés.
- Contraintes d'intégrité : aucune complétion sans inscription, aucun doublon note/cours, aucun événement antérieur à la création du compte ou à la publication du cours.
- `alembic upgrade head` puis `alembic check` → « No new upgrade operations detected ».
- `pytest` → 33 passed ; `ruff check` + `ruff format --check` → propres ; `mypy` strict → 22 fichiers sans erreur.
- Smoke HTTP : `/health` 200 `{"status":"ok","database":"ok"}`, `/api/v1/covers/{slug}.svg` 200 `image/svg+xml`, `/docs` 200.
- `docker compose config` valide (Compose v5.2.0) ; tags `postgres:18.6-alpine` et `python:3.14.10-slim` confirmés sur les registres ; image API non-root, `.dockerignore` et `.gitattributes` (LF) livrés. `docker compose up --build` à exécuter sur l'hôte **Windows 11** (Docker Desktop + WSL 2), Docker Desktop étant incompatible avec le macOS 13.7.6 de développement.

### Vérifications M2 (exécutées le 2026-11-08)
- Auth : `register` 201, `login`/`logout`, cookie `HttpOnly` **et** Bearer, onboarding des intérêts, erreurs 401/403/409, garde `Origin` sur les mutations (403).
- Catalogue : 12 catégories / 300 cours, recherche échappée (`%`/`_`), filtres catégorie/niveau/langue, 5 tris, pagination bornée 1–48, détail avec leçons ordonnées, avis paginés.
- Apprentissage : inscription idempotente (201 puis 200), complétion idempotente, progression 11,1 % → 100 %, note en upsert avec recalcul des agrégats, vues dédupliquées sur 24 h, « mes inscriptions » avec progression.
- RBAC : `/api/v1/admin/overview` → 401 anonyme, 403 apprenant, 200 administrateur (statistiques réelles).
- `pytest` → **62 passed** ; `ruff check` + `ruff format --check` propres ; `mypy` strict → 36 fichiers sans erreur ; smoke HTTP réel sur 17 routes OpenAPI.

### Vérifications M3 (exécutées le 2026-11-09)
- Moteur pur `app/recsys` : 6 algorithmes (Popularité, Contenu TF-IDF, Item-CF, User-CF, MF FunkSVD biaisée, Hybride pondéré) derrière `Recommender` (`fit`/`recommend`/`similar_items`), `RatingPredictor` séparé, cold-start, exclusion des cours vus, raisons françaises, tie-break déterministe. Pureté vérifiée par test d'imports (aucun FastAPI/SQLAlchemy/`app.*` applicatif).
- Entraînement hors requête HTTP : `python -m app.recommendations.train` construit le dataset SQL, ajuste les 6 modèles, sauvegarde `artifacts/r{run_id}.joblib`, versionne par run réussi (`r1` sur le seed : 1 903 apprenants actifs, 300 cours, RMSE entraînement 0,472). `entrypoint.sh` exécute le training après le seed.
- Cache PostgreSQL : clé `(user_id, algo, context, model_version)`, TTL, hit/miss logués ; invalidation par utilisateur sur inscription/complétion/note/vue/intérêts ; purge complète au réentraînement.
- API : `GET /api/v1/recommendations?algo=&limit=&context=` (authentifié, 6 algos), `GET /api/v1/courses/{slug}/similar`, admin `GET /admin/algorithms`, `POST /admin/models/retrain` (202 + BackgroundTasks), `GET /admin/training-runs[/{id}]`. Smoke réel : 6 algos OK, cache hit, similar, cold-start (`interest_match`/`cold_start`), 23 routes OpenAPI.
- Qualité : `pytest` (DB de test) → **101 passed** ; `ruff` propre ; `mypy --strict` → 59 fichiers sans erreur.

### Vérifications M4 (exécutées le 2026-11-09)
- Protocole réel : split temporel 80/20 **par utilisateur** (≥ 5 interactions), interactions de test des utilisateurs évalués exclues du dataset d'entraînement ; 1 028 utilisateurs évalués / 30 001 événements, 3 237 paires pertinentes masquées, 464 notes explicites de test.
- Métriques calculées par exécution : Precision@K, Recall@K, NDCG@K (K=5/10), MAP@10, Coverage@10, Diversity@10 ; RMSE/MAE pour MF sur les notes de test (RMSE=0,4411, MAE=0,3337).
- Artefacts réels produits par `backend/scripts/evaluate.py` : `backend/evaluation_results/{evaluation.csv,evaluation.json,evaluation.md}` et racine [`EVALUATION.md`](/Users/simo/Desktop/E-learning%20Recommandation/EVALUATION.md) (jamais fabriqué). Résultat marquant : MF meilleur NDCG@10 (0,1176) et MAP@10 ; contenu/hybride couverture 1,0 ; popularité baseline solide.
- Qualité : `pytest` (DB test) → **106 passed** ; `ruff` propre ; `mypy --strict` → **63 fichiers, 0 erreur**.

### Vérifications M5 (exécutées le 2026-11-09)
- Frontend `web/` créé : Next.js 16.4.5 (App Router, `output: standalone`), React 19.3.1, TypeScript 6.0.3, Tailwind 4.3.5, Recharts 3.10.1 ; dépendances UI minimales (`class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`). DevDeps ajustés à des versions npm disponibles (la stack applicative épinglée demandée est respectée).
- Design system : tokens CSS sémantiques (clair/sombre), Inter uniquement, accent sarcelle (pas de violet/dégradé), composants de base (bouton, carte, badge, champ, squelette, état vide), bascule de thème, checklist accessibilité (focus visible, labels, AA visée, `prefers-reduced-motion`, mobile-first). Page [`web/app/design/page.tsx`](/Users/simo/Desktop/E-learning%20Recommandation/web/app/design/page.tsx).
- Build : `npm run typecheck` OK ; `npm run build` OK (Turbopack, TypeScript 5.2s interne Next) — routes statiques `/`, `/_not-found`, `/design` prérendues.
- Docker : `web/Dockerfile` multi-stage (Node 24 Alpine, `npm ci`, build, standalone non-root `nextjs`), `web/.dockerignore` ; service `web` ajouté à `docker-compose.yml` (port 3000, dépend de `api` healthy). `docker compose config` valide (client). **Exécution runtime Docker à faire sur l'hôte Windows 11.**
- Validation design acceptée pour poursuite (utilisateur : `continue`) ; implémentation M6 réalisée.

### Vérifications M6 (exécutées le 2026-11-09)
- Parcours apprenant livrés (Next App Router, client fetch avec cookie CORS vers API) : `/connexion`, `/inscription`, `/catalogue` (recherche, filtres catégorie/niveau, tri, pagination, squelettes/état vide), `/cours/[slug]` (détail, inscription, complétion des leçons, progression, notation, cours similaires avec raison), `/tableau-de-bord` (inscriptions + progression, recommandations personnalisées avec sélecteur d'algorithme, version modèle/cache/raison).
- Socle partagé : `lib/{api,types}.ts`, `AuthProvider` (`/auth/me`), en-tête de navigation, composants `CourseCard`/`Progress`/`Select`, réutilisation du design system M5.
- Build : `npm run typecheck` OK ; `npm run build` OK — routes `/`, `/catalogue`, `/connexion`, `/cours/[slug]` (dynamique), `/design`, `/inscription`, `/tableau-de-bord`.
- Accessibilité : labels, focus visible, messages d'erreur textuels, progressbar ARIA, états vides/chargement, langue FR — **score Lighthouse a11y ≥ 95 à mesurer sur navigateur réel** (non exécutable dans cet environnement).
- Exécution locale vérifiée pendant la session : API `127.0.0.1:8000` healthy, Web `127.0.0.1:3000` (routes compilées). Runtime Docker toujours à valider sur Windows 11.

### Vérifications M7 (exécutées le 2026-11-09)
- Backend : endpoint admin `GET /api/v1/admin/evaluation` ajouté (sert `evaluation_results/evaluation.json` réel, protégé admin) ; `ruff`/`mypy` OK ; sanity tests auth+recommandations ciblés OK sur DB test.
- Frontend admin `/admin` : vue d’ensemble, liste des 6 algorithmes, **comparaison** des métriques d’évaluation réelle (table issue de `/admin/evaluation`), historique des runs, bouton **réentraîner** (POST 202) + **polling** de `/admin/training-runs/{id}` jusqu’à `succeeded`/`failed`. Lien Admin visible pour le rôle admin.
- README final réécrit : stack, Docker Windows 11, dev natif, comptes, algorithmes, évaluation réelle, tests, structure, limites. `docs/` inexistant remplacé par les artefacts réels (`EVALUATION.md`, `evaluation_results/`).
- Qualité web : `npm run typecheck` OK (dev server compile `/admin`). Build/mesures Lighthouse complètes à valider selon l’environnement cible. Full `pytest` backend = **106 passed** (établi aux M4/M6 ; changement M7 limité et vérifié par contrôles ciblés).
- Processus locaux encore actifs pendant la session (à arrêter si besoin) : API PID `25870` (`/tmp/learnhub_api_dev.log`), Web PID `24723` (`/tmp/learnhub_web_dev.log`).

### Vérifications M8 (exécutées le 2026-12-03)
- Refonte du moteur : `content` catégoriel, `tfidf` mots/bigrammes, `embeddings` LSA local (TF-IDF caractères 3-5 → SVD 96), `item_cf`, `svd` (FunkSVD biaisée), `hybrid` 5 composants, baseline `popularity`. `user_cf` supprimé.
- Dataset enrichi : `item_categorical_features`, `item_text_features`, `item_embeddings` ; empreinte et validations mises à jour.
- Évaluation réelle régénérée après correction d'une fuite : les paires de test sont désormais exclues de l'entraînement. 1 028 utilisateurs évalués, 1 182 paires masquées, 632 notes de test. Résultats dans `EVALUATION.md` (hybride meilleur modèle personnalisé, popularité meilleure baseline).
- Laboratoire admin : métadonnées pédagogiques (formule, étapes, complexité, limites, paramètres), code source en liste blanche, test live sans cache, recherche d'apprenant, poids d'hybride personnalisables, chronométrage.
- Frontend : `/admin` à 3 onglets (Comparaison / Laboratoire / Entraînements), graphiques Recharts, tableaux responsives, sélecteur d'algorithmes mis à jour, navigation mobile, page `/design` supprimée.
- Sécurité : limitation de connexion (5 échecs / 15 min), en-têtes de sécurité API + Next, refus de démarrage en production sans `JWT_SECRET` fort ni `COOKIE_SECURE`, `Cache-Control: no-store` sur l'auth.
- Déploiement : proxy same-origin `/api/v1` (cookie first-party), `DEPLOYMENT.md` Railway, Docker web sans argument d'API publique.
- Qualité : `pytest` → **116 passed** ; `ruff check` + `ruff format --check` propres ; `mypy --strict` → 64 fichiers, 0 erreur ; `npm run typecheck` + `npm run build` OK (routes `/`, `/admin`, `/api/v1/[...path]`, `/catalogue`, `/connexion`, `/cours/[slug]`, `/inscription`, `/tableau-de-bord`).
- E2E manuel navigateur : connexion admin, comparaison, laboratoire (source + test live), connexion apprenante, changement d'algorithme, catalogue et détail cours vérifiés.

### Maintenance (exécutée le 2026-12-05)
- Erreur Compose `Can't locate revision identified by 'f4c1a7b92d10'` : le volume PostgreSQL (`pgdata`) provenait d'un schéma antérieur dont la révision initiale a été réécrite en `d79298d50e0b`. Le schéma restait fonctionnel mais conservait la table morte `course_favorites`, et `alembic check` signalait une dérive.
- Migration de réconciliation `7c0288991336_drop_legacy_course_favorites` (`DROP INDEX/TABLE IF EXISTS`) : idempotente, elle supprime la table héritée aussi bien sur un volume ancien que sur une base neuve, sans réinitialisation ni perte de données.
- Vérifié : `alembic current`/`heads` = `7c0288991336`, `alembic check` → « No new upgrade operations detected », `course_favorites` absente ; API `/health`, web et proxy same-origin en 200 ; `pytest` → **118 passed** ; `ruff check` + `ruff format --check` (81 fichiers) et `mypy` strict (64 fichiers) propres. Image `learnhub-api` reconstruite pour embarquer la migration.
- Page `/connexion` : affichage lisible des trois comptes de démonstration (rôle, e-mail, mot de passe) avec préremplissage du formulaire au clic ; rendu vérifié sur `localhost:3000` (titre et comptes présents dans le HTML), `eslint`/`tsc`/`vitest` (9 tests) et `next build` OK.
- Volume encore bloqué à `f4c1a7b92d10` (antérieur à la migration de réconciliation, donc `upgrade` ne peut pas démarrer) : `docker compose down -v` (données de seed reproductibles) ou `alembic stamp d79298d50e0b` puis `upgrade head` si le schéma hérité est un sur-ensemble.

### Déploiement public (Vercel + Neon, 2026-12-05)
- **Frontend (Vercel Hobby, gratuit, sans carte)** : projet learnhub (learn-hub6), racine web/, framework Next.js. URL publique : https://learnhub-phi-six.vercel.app. Le proxy /api/v1/* est fait par rewrite Next.js (web/next.config.ts) vers API_INTERNAL_URL (route handler supprimé : les POST échouaient en serverless Vercel-to-Vercel).
- **Backend (Vercel Hobby, gratuit, sans carte)** : projet learnhub-recommendation (learn-hub6), racine ackend/, FastAPI (ackend/index.py). URL : https://learnhub-recommendation.vercel.app. Build : pyproject.toml [tool.vercel.scripts] build = "python build.py" (migrations + seed idempotent + entraînement si aucun run). Artefact ackend/artifacts/r1.joblib versionné.
- **Base (Neon Free, sans carte)** : projet learnhub (shy-violet-71448872), Postgres 18, région ws-eu-central-1 (Francfort), base 
eondb. Données de démo seedées (300 cours / 2000 utilisateurs / 30000 interactions) et run 
1 entraîné.
- **Variables Vercel (backend)** : DATABASE_URL, JWT_SECRET, ENVIRONMENT=production, COOKIE_SECURE=true, SEED=42, SEED_ANCHOR=2026-11-01, ARTIFACTS_DIR=artifacts, LOG_LEVEL=INFO, CORS_ORIGINS (origines front). **Frontend** : API_INTERNAL_URL=https://learnhub-recommendation.vercel.app.
- **Vérifié réellement** : /, /connexion (comptes démo visibles), /api/v1/courses 200, login dmin@learnhub.dev/Admin123! 200, /api/v1/auth/me 200, /api/v1/recommendations 200 (r1), /api/v1/courses/.../similar 200, et login navigateur OK.
- **Limites gratuites** : Vercel Hobby (fonctions serverless, quotas), Neon Free (0.5 Go, autosuspend). Le backend Vercel cold-start importe sklearn (~lourd) : premier appel peut être lent.
- **HF/Render abandonnés** : Hugging Face Docker Spaces exige PRO ; Render exige une carte pour le plan Free. Les fichiers deploy/huggingface/ et 
ender.yaml restent en référence.
- **Sécurité** : le DSN Neon et le JWT_SECRET ont été configurés dans Vercel (non committés). .deploy.env ne doit jamais être committé. Le token HF learnhub-deploy exposé pendant la session doit être révoqué.

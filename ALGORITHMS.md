# Algorithmes de recommandation

LearnHub expose **six algorithmes comparables** derrière le même contrat (`fit`, `recommend`,
`similar_items`) et une **baseline de popularité** clairement identifiée. Tous partagent :

- l'exclusion des cours déjà consultés, inscrits ou terminés ;
- un repli de démarrage à froid (centre d'intérêt, puis popularité) ;
- une raison explicite en français (`reason_code` + `reason`) ;
- un tie-break déterministe par `course_id` ;
- une version de modèle (`r{run_id}`) enregistrée avec chaque recommandation.

Les scores sont normalisés avant hybridation, jamais entre apprenants.

---

## 1. Content-Based Filtering — `content`

**Principe.** Représenter chaque cours par ses attributs catégoriels (catégorie, niveau, langue,
tranche de durée, tranche de note) et construire le profil de l'apprenant comme la moyenne
pondérée des cours qu'il a suivis. Le score est la similarité cosinus entre profil et cours.

**Formule.**

```
x_i  = concat(one_hot(catégorie), one_hot(niveau), one_hot(langue),
              one_hot(durée), one_hot(note))          # vecteur creux pondéré
profil(u) = normalise( Σ_i w(u,i) · x_i )
score(u,j) = cos(profil(u), x_j)
```

`w(u,i)` combine le type d'interaction (vue < inscription < complétion < note) et un bonus pour
les catégories déclarées à l'onboarding.

**Complexité.** Entraînement `O(n_items · d)`, recommandation `O(n_items · d)`, avec `d ≈ 30`.

**Limites.** Ignore le texte des descriptions et les comportements collectifs ; deux cours de la
même catégorie mais de sujets différents restent proches. C'est le modèle le plus interprétable,
pas le plus précis.

---

## 2. TF-IDF — `tfidf`

**Principe.** Vectoriser le texte (titre, catégorie, description) en TF-IDF de mots et bigrammes,
puis comparer le profil textuel de l'apprenant aux descriptions des cours.

**Formule.**

```
tfidf(t,d) = (1 + log tf(t,d)) · log(N / df(t))
x_d        = normalise_L2(tfidf(·, d))
profil(u)  = normalise( Σ_i w(u,i) · x_i )
score(u,j) = cos(profil(u), x_j)
```

**Complexité.** Entraînement `O(nnz · V)` ; recommandation `O(n_items · V)`, `V ≤ 2 000` termes.

**Limites.** Strictement lexical : synonymes et reformulations échappent au modèle ; le
vocabulaire est figé à l'entraînement.

---

## 3. Embeddings locaux (LSA) — `embeddings`

**Principe.** Apprendre une représentation dense du texte sans dépendance externe : TF-IDF de
caractères 3-5 (sous-mots, tolérant aux variantes), puis réduction de dimension par SVD tronquée.
Les vecteurs denses captent une sémantique latente partagée par les cours.

**Formule.**

```
T      = TF-IDF_char(texte)                 # n_items × V, n-grammes de caractères 3-5
T      ≈ U · Σ · Vᵀ                         # SVD tronquée, k = 96
E      = normalise_L2(U · Σ)                # plongements denses des cours
profil(u) = normalise( Σ_i w(u,i) · e_i )
score(u,j) = profil(u) · e_j
```

**Complexité.** Entraînement `O(nnz · k)` (SVD tronquée) ; recommandation `O(n_items · k)`,
`k = 96`.

**Limites.** La sémantique est apprise sur le seul catalogue, sans connaissance externe ; les
cours très rares restent mal représentés. Choix assumé : pas de Sentence Transformers, pour
garder une image Docker légère et un entraînement hors ligne reproductible.

---

## 4. Collaborative Filtering item-item — `item_cf`

**Principe.** « Les apprenants qui ont suivi ce cours ont aussi suivi… » : mesurer la similarité
entre cours à partir de la matrice apprenants × cours, puis agréger les voisins des cours de
l'historique.

**Formule.**

```
R[u,i]     = log1p( Σ_interactions poids(type) )
sim(i,j)   = cos(R[:,i], R[:,j])
score(u,j) = Σ_{i ∈ historique(u)} w(u,i) · sim(i,j)
```

**Complexité.** Entraînement `O(n_items² · n_users)` ; recommandation
`O(nnz(u) · n_items)`.

**Limites.** Sensible à la popularité et aux cours froids ; la matrice devient coûteuse au-delà
de quelques dizaines de milliers de cours.

---

## 5. SVD / factorisation matricielle — `svd`

**Principe.** Factorisation matricielle biaisée à la FunkSVD : chaque apprenant et chaque cours
reçoit un vecteur latent et des biais, entraînés par descente de gradient stochastique sur les
notes explicites. Le modèle prédit une note, ce qui permet de calculer RMSE et MAE réels.

**Formule.**

```
r̂(u,i) = μ + b_u + b_i + p_u · q_i
min Σ_{(u,i) ∈ notes} (r(u,i) - r̂(u,i))²
    + λ (‖p_u‖² + ‖q_i‖² + b_u² + b_i²)
```

**Complexité.** Entraînement `O(epochs · nnz_ratings · f)` ; recommandation `O(n_items · f)`,
`f = 32`.

**Limites.** Dépend des notes explicites, rares sur un catalogue jeune ; les cours sans note ont
des facteurs proches de zéro. C'est le seul modèle qui produit une prédiction de note, donc le
seul évalué en RMSE/MAE.

---

## 6. Hybride pondéré — `hybrid`

**Principe.** Combiner les cinq composants précédents après normalisation min-max de leurs
scores. Les poids sont configurables (fichier `.env`, laboratoire admin) et doivent sommer à 1.

**Formule.**

```
score(u,i) = Σ_c w_c · minmax(score_c(u,i)),   Σ_c w_c = 1
```

Poids par défaut :

| Composant | Poids |
|---|---|
| `content` | 0,15 |
| `tfidf` | 0,15 |
| `embeddings` | 0,15 |
| `item_cf` | 0,30 |
| `svd` | 0,25 |

**Complexité.** Entraînement = somme des composants ; recommandation `O(5 · n_items)`.

**Limites.** Poids statiques non appris ; un composant défaillant dégrade l'ensemble ; les scores
normalisés ne sont pas comparables entre apprenants.

---

## Baseline — `popularity`

**Principe.** Classer les cours par volume d'interactions pondérées. Sert de référence honnête et
de repli de démarrage à froid.

**Formule.**

```
score(i) = normalise( Σ_u log1p(poids(u,i)) )
```

**Complexité.** Entraînement `O(nnz)` ; recommandation `O(n_items log n_items)`.

**Limites.** Aucune personnalisation, effet riche-get-riche, les cours froids ne remontent jamais.

---

## Résultats réels (2026-12-03)

Évaluation hors ligne : split temporel 80/20 par utilisateur (≥ 5 interactions), 1 028
utilisateurs évalués, 1 182 paires pertinentes masquées, 632 notes de test. Détail complet dans
[`EVALUATION.md`](EVALUATION.md).

| Algo | NDCG@10 | MAP@10 | Coverage@10 | RMSE |
| --- | --- | --- | --- | --- |
| `content` | 0,0622 | 0,0399 | 1,0000 | — |
| `tfidf` | 0,0493 | 0,0309 | 1,0000 | — |
| `embeddings` | 0,0514 | 0,0322 | 1,0000 | — |
| `item_cf` | 0,0674 | 0,0474 | 0,9333 | — |
| `svd` | 0,0599 | 0,0436 | 0,2733 | 0,8598 |
| **`hybrid`** | **0,0750** | **0,0504** | **1,0000** | — |
| `popularity` (baseline) | 0,1065 | 0,0821 | 0,0467 | — |

Lecture honnête : sur ce catalogue synthétique à forte concentration, la popularité bat les
modèles personnalisés en NDCG et MAP, mais elle n'expose que 4,7 % du catalogue. L'hybride est le
meilleur modèle **personnalisé** et conserve une couverture de 100 %. C'est le compromis retenu
par défaut ; le laboratoire admin permet de comparer chaque approche sur un apprenant réel.

Le RMSE de `svd` (0,8598) est à comparer à un prédicteur naïf qui renverrait toujours la moyenne
des notes de test (RMSE ≈ 0,9251) : le modèle apprend donc un signal utile, sans être miraculeux
sur des notes très majoritairement positives (4 et 5).

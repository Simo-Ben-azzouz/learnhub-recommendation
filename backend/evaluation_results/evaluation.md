# Évaluation hors ligne — LearnHub

Généré le : `2026-12-03T19:17:50.774727+00:00`  
Empreinte dataset (train) : `c898941a9431cbf0`

## Protocole

- Split : temporal per-user 80/20 (min 5 interactions).
- Utilisateurs évalués : 1028 / événements totaux 30000.
- Paires pertinentes masquées à l'entraînement : 1182.
- Notes explicites de test : 632.

## Résultats

| Algo | Users | P@5 | R@5 | NDCG@5 | P@10 | R@10 | NDCG@10 | MAP@10 | Cov@10 | Div@10 | RMSE | MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| content | 1028 | 0.0158 | 0.0683 | 0.0422 | 0.0147 | 0.1297 | 0.0622 | 0.0399 | 1.0000 | 0.6282 |  |  |
| tfidf | 1028 | 0.0136 | 0.0597 | 0.0347 | 0.0120 | 0.1047 | 0.0493 | 0.0309 | 1.0000 | 0.5580 |  |  |
| embeddings | 1028 | 0.0123 | 0.0559 | 0.0336 | 0.0125 | 0.1099 | 0.0514 | 0.0322 | 1.0000 | 0.5836 |  |  |
| item_cf | 1028 | 0.0175 | 0.0783 | 0.0515 | 0.0142 | 0.1265 | 0.0674 | 0.0474 | 0.9333 | 0.8368 |  |  |
| svd | 1028 | 0.0152 | 0.0663 | 0.0467 | 0.0121 | 0.1072 | 0.0599 | 0.0436 | 0.2733 | 0.8867 | 0.8598 | 0.6976 |
| hybrid | 1028 | 0.0183 | 0.0822 | 0.0527 | 0.0169 | 0.1487 | 0.0750 | 0.0504 | 1.0000 | 0.6209 |  |  |
| popularity | 1028 | 0.0280 | 0.1250 | 0.0897 | 0.0196 | 0.1756 | 0.1065 | 0.0821 | 0.0467 | 0.8403 |  |  |

## Notes

- Métriques calculées sur le dernier 20 % chronologique de chaque utilisateur éligible (>= 5 interactions).
- Les interactions de test des utilisateurs évalués sont exclues du dataset d'entraînement ; les autres utilisateurs conservent leurs données.
- RMSE/MAE sont calculés pour SVD sur les notes explicites de test, retirées de l'entraînement.
- Coverage@10 et Diversity@10 sont mesurés sur les listes top-10 produites pour les utilisateurs évalués.

## Lecture rapide

- Meilleur NDCG@10 sur cette exécution : **popularity** (0.1065).
- La popularité sert de baseline ; les écarts doivent être interprétés à la lumière de la couverture et de la diversité.
- Les chiffres ci-dessus proviennent d'une exécution réelle sur la base courante, pas d'une estimation manuelle.

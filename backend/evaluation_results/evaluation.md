# Évaluation hors ligne — LearnHub

Généré le : `2026-11-09T15:31:05.026970+00:00`  
Empreinte dataset (train) : `7ccb6a587e9c0751`

## Protocole

- Split : temporal per-user 80/20 (min 5 interactions).
- Utilisateurs évalués : 1028 / événements totaux 30017.
- Paires pertinentes masquées à l'entraînement : 1182.
- Notes explicites de test : 632.

## Résultats

| Algo | Users | P@5 | R@5 | NDCG@5 | P@10 | R@10 | NDCG@10 | MAP@10 | Cov@10 | Div@10 | RMSE | MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| popularity | 1028 | 0.0280 | 0.1250 | 0.0897 | 0.0196 | 0.1756 | 0.1065 | 0.0821 | 0.0467 | 0.8403 |  |  |
| content | 1028 | 0.0152 | 0.0670 | 0.0390 | 0.0142 | 0.1252 | 0.0580 | 0.0359 | 1.0000 | 0.5467 |  |  |
| item_cf | 1028 | 0.0175 | 0.0783 | 0.0515 | 0.0142 | 0.1265 | 0.0673 | 0.0474 | 0.9333 | 0.8368 |  |  |
| user_cf | 1028 | 0.0270 | 0.1213 | 0.0880 | 0.0188 | 0.1688 | 0.1031 | 0.0801 | 0.9300 | 0.8487 |  |  |
| mf | 1028 | 0.0302 | 0.1318 | 0.0901 | 0.0245 | 0.2150 | 0.1176 | 0.0843 | 0.3200 | 0.8472 | 0.4411 | 0.3586 |
| hybrid | 1028 | 0.0259 | 0.1156 | 0.0776 | 0.0223 | 0.1988 | 0.1051 | 0.0739 | 1.0000 | 0.5957 |  |  |

## Notes

- Métriques calculées sur le dernier 20 % chronologique de chaque utilisateur éligible (>= 5 interactions).
- Les interactions de test des utilisateurs évalués sont exclues du dataset d'entraînement ; les autres utilisateurs conservent leurs données.
- RMSE/MAE sont calculés pour la factorisation matricielle (MF) sur les notes explicites de test.
- Coverage@10 et Diversity@10 sont mesurés sur les listes top-10 produites pour les utilisateurs évalués.

## Lecture rapide

- Meilleur NDCG@10 sur cette exécution : **mf** (0.1176).
- La popularité sert de baseline ; les écarts doivent être interprétés à la lumière de la couverture et de la diversité.
- Les chiffres ci-dessus proviennent d'une exécution réelle sur la base courante, pas d'une estimation manuelle.

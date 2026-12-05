---
title: LearnHub
emoji: 🎓
colorFrom: teal
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: E-learning avec 6 algorithmes de recommandation
---

# LearnHub

Plateforme e-learning avec un moteur de recommandation multi-algorithmes (contenu, TF-IDF,
embeddings LSA, collaboratif item-item, SVD, hybride) et un laboratoire d'administration.

- Code source : <https://github.com/Simo-Ben-azzouz/learnhub-recommendation>
- Documentation : [`README.md`](https://github.com/Simo-Ben-azzouz/learnhub-recommendation#readme)
  et [`ALGORITHMS.md`](https://github.com/Simo-Ben-azzouz/learnhub-recommendation/blob/main/ALGORITHMS.md)

## Déploiement

Space Docker autonome : PostgreSQL est embarqué et initialisé au démarrage (aucun service
externe requis). Le disque des Spaces gratuits étant éphémère, la base et les artefacts sont
recréés à chaque redémarrage ; fournissez `DATABASE_URL` dans les secrets du Space pour
utiliser une base persistante. `JWT_SECRET` est généré au démarrage s'il n'est pas fourni, et
`COOKIE_SECURE`/`ENVIRONMENT` passent automatiquement en mode production sur un Space.

## Comptes de démonstration

| Rôle | E-mail | Mot de passe |
|---|---|---|
| Administrateur | `admin@learnhub.dev` | `Admin123!` |
| Apprenant actif | `simo@learnhub.dev` | `Learner123!` |
| Apprenant cold-start | `cold@learnhub.dev` | `Learner123!` |

Le service gratuit peut démarrer à froid après une période d'inactivité (compter environ une
minute lors de la première requête).

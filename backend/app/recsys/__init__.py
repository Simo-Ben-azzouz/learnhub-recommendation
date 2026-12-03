"""Moteur de recommandation pur (sans HTTP ni ORM).

Ce package ne dépend que de la bibliothèque standard, de numpy, scipy et
scikit-learn. Il expose six algorithmes comparables (plus une baseline) derrière le contrat
``Recommender`` et une capacité séparée de prédiction de note.
"""

from __future__ import annotations

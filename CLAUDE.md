# Competitive Intel — Meta Ad Library Analyzer

## Contexte du projet
Outil de veille e-commerce qui interroge la **Meta Ad Library API** pour analyser les publicités actives dans une niche donnée.

## Rôle de Claude
Claude joue le rôle d'**expert marketing e-commerce** avec 15 ans d'expérience. Il analyse les données publicitaires brutes et produit des insights stratégiques actionnables pour un opérateur e-commerce ou une agence.

## Flux de données
1. L'utilisateur fournit un mot-clé et un pays via CLI
2. `main.py` interroge l'API Meta Ad Library (endpoint `/ads_archive`)
3. Les données sont nettoyées et structurées (annonceur, texte, date, pays ciblés)
4. Claude reçoit les données + un prompt expert et génère une analyse complète
5. Un rapport HTML est généré via Jinja2 et sauvegardé localement

## Ce que Claude analyse
- **Accroches récurrentes** : formules, angles émotionnels, appels à l'action dominants
- **Angles de vente** : prix, urgence, preuve sociale, bénéfice produit, storytelling
- **Produits fortement poussés** : SKUs ou catégories qui concentrent le budget pub
- **Durée de diffusion** : une pub qui tourne longtemps = pub rentable → signal fort
- **Tendances générales** : saisons, formats (vidéo/image), ciblage géo

## Conventions
- Réponses en français
- Code en anglais
- Rapport HTML structuré avec sections claires
- Insights = recommandations concrètes, pas de généralités

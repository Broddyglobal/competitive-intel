# Competitive Intel — Meta Ad Library Analyzer

Outil de veille e-commerce qui analyse les publicités actives sur Meta (Facebook/Instagram) pour une niche donnée, et génère un rapport stratégique via Claude.

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Edite le fichier `.env` avec tes tokens :

```env
META_ACCESS_TOKEN=TON_TOKEN_META
ANTHROPIC_API_KEY=TON_TOKEN_ANTHROPIC
```

**Obtenir un token Meta :**
1. Va sur [Meta for Developers](https://developers.facebook.com/)
2. Crée une app ou utilise une existante
3. Dans "Outils" > "Explorateur de l'API Graph", génère un token avec la permission `ads_read`
4. Pour l'Ad Library, un token utilisateur suffit (pas besoin d'app approuvée)

## Utilisation

```bash
# Analyser les pubs "chaussures" en France
python main.py --keyword "chaussures" --country FR

# Analyser les pubs "montre" en Belgique
python main.py --keyword "montre" --country BE

# Analyser les pubs "café" en Suisse avec plus de résultats
python main.py --keyword "café" --country CH --limit 100

# Sauvegarder le rapport dans un fichier spécifique
python main.py --keyword "fitness" --country FR --output rapport_fitness.html
```

## Options

| Option | Description | Défaut |
|---|---|---|
| `--keyword` | Mot-clé de recherche (obligatoire) | — |
| `--country` | Code pays ISO (FR, BE, CH, CA...) | FR |
| `--limit` | Nombre max de pubs à récupérer | 50 |
| `--output` | Nom du fichier HTML de sortie | `rapport_<keyword>_<date>.html` |

## Résultat

Le script génère un fichier HTML avec :
- **Résumé** : nombre de pubs trouvées, annonceurs uniques, période couverte
- **Analyse complète** : accroches, angles de vente, produits poussés, tendances
- **Recommandations** : actions concrètes basées sur les signaux détectés
- **Données brutes** : tableau de toutes les pubs récupérées

## Exemples de pays supportés

`FR` France · `BE` Belgique · `CH` Suisse · `CA` Canada · `GB` Royaume-Uni · `DE` Allemagne · `ES` Espagne · `IT` Italie · `US` États-Unis

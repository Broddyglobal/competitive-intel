"""
Competitive Intel — Meta Ad Library Analyzer
Interroge l'API Meta Ad Library et génère un rapport stratégique via Claude.
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import anthropic
import requests
from dotenv import load_dotenv
from jinja2 import Template

load_dotenv(Path(__file__).resolve().parent / ".env", encoding="utf-8-sig")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

META_API_BASE = "https://graph.facebook.com/v19.0/ads_archive"
META_FIELDS = "id,ad_creative_bodies,ad_creative_link_captions,ad_snapshot_url,page_id,page_name,ad_delivery_start_time,ad_delivery_stop_time"

DROPSHIP_KEYWORDS = [
    "livraison offerte",
    "livraison gratuite",
    "frais de port offerts",
    "expédition gratuite",
    "free shipping",
    "stock limité",
    "offre limitée",
    "commander maintenant",
    "shop now",
]

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Rapport Veille — {{ keyword }} ({{ country }})</title>
<style>
  :root {
    --bg: #09090b;
    --surface: #18181b;
    --border: #27272a;
    --accent: #f59e0b;
    --text: #fafafa;
    --muted: #a1a1aa;
    --success: #22c55e;
    --danger: #ef4444;
    --warn: #f59e0b;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: 'DM Sans', system-ui, sans-serif; line-height: 1.65; }
  .container { max-width: 1100px; margin: 0 auto; padding: 2.5rem 1.5rem; }
  header { border-bottom: 1px solid var(--border); padding-bottom: 1.5rem; margin-bottom: 2rem; }
  header h1 { font-size: 1.75rem; font-weight: 900; letter-spacing: -0.02em; }
  header .meta { color: var(--muted); font-size: 0.875rem; margin-top: 0.4rem; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 2.5rem; }
  .stat { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 1.25rem; }
  .stat .value { font-size: 2rem; font-weight: 900; color: var(--accent); letter-spacing: -0.02em; }
  .stat .label { font-size: 0.8rem; color: var(--muted); margin-top: 0.25rem; text-transform: uppercase; letter-spacing: 0.05em; }
  section { margin-bottom: 2.5rem; }
  h2 { font-size: 1.1rem; font-weight: 700; letter-spacing: -0.01em; margin-bottom: 1rem; padding-bottom: 0.5rem; border-bottom: 1px solid var(--border); color: var(--accent); }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
  th { background: var(--surface); color: var(--muted); text-align: left; padding: 0.6rem 0.75rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; border-bottom: 1px solid var(--border); }
  td { padding: 0.6rem 0.75rem; border-bottom: 1px solid var(--border); vertical-align: top; }
  td.body { max-width: 280px; color: var(--muted); }
  tr:last-child td { border-bottom: none; }
  .badge { display: inline-block; border-radius: 4px; padding: 0.15rem 0.5rem; font-size: 0.7rem; font-weight: 600; }
  .badge-tester { background: rgba(34,197,94,0.15); color: var(--success); }
  .badge-surveiller { background: rgba(245,158,11,0.15); color: var(--warn); }
  .badge-ignorer { background: rgba(113,113,122,0.15); color: var(--muted); }
  .score { font-weight: 700; font-variant-numeric: tabular-nums; }
  .score-0 { color: var(--muted); }
  .score-high { color: var(--danger); }
  .row-fresh td { background: rgba(34,197,94,0.08); }
  .row-fresh td:first-child { border-left: 3px solid var(--success); }
  footer { border-top: 1px solid var(--border); padding-top: 1rem; margin-top: 2rem; font-size: 0.75rem; color: var(--muted); }
  .product-age { display: inline-block; border-radius: 4px; padding: 0.15rem 0.5rem; font-size: 0.7rem; font-weight: 600; }
  .product-age-fresh    { background: rgba(34,197,94,0.15);  color: var(--success); }
  .product-age-moderate { background: rgba(245,158,11,0.15); color: var(--warn);    }
  .product-age-old      { background: rgba(239,68,68,0.15);  color: var(--danger);  }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>Rapport Veille — « {{ keyword }} »</h1>
    <div class="meta">Pays : {{ country }} &nbsp;·&nbsp; Généré le {{ generated_at }} &nbsp;·&nbsp; Modèle : claude-haiku-4-5-20251001</div>
  </header>

  <div class="stats">
    <div class="stat">
      <div class="value">{{ total_ads }}</div>
      <div class="label">Publicités analysées</div>
    </div>
    <div class="stat">
      <div class="value">{{ unique_advertisers }}</div>
      <div class="label">Annonceurs uniques</div>
    </div>
    <div class="stat">
      <div class="value">{{ oldest_ad }}j</div>
      <div class="label">Pub la plus ancienne</div>
    </div>
  </div>

  <section>
    <h2>Analyse stratégique par publicité ({{ total_ads }})</h2>
    <table>
      <thead>
        <tr>
          <th>Annonceur</th>
          <th>Produit</th>
          <th>Accroche</th>
          <th>Angle</th>
          <th>Cible</th>
          <th>Drop</th>
          <th>Jours</th>
          <th>Âge prod.</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>
        {% for row in analysis_rows %}
        <tr{% if row.jours_actif >= 4 and row.jours_actif <= 6 %} class="row-fresh"{% endif %}>
          <td><strong>{{ row.advertiser }}</strong></td>
          <td>{{ row.produit_identifie }}</td>
          <td class="body">{{ row.accroche_principale }}</td>
          <td>{{ row.angle_de_vente }}</td>
          <td>{{ row.public_cible }}</td>
          <td class="score {% if row.score_dropshipping >= 3 %}score-high{% elif row.score_dropshipping == 0 %}score-0{% endif %}">{{ row.score_dropshipping }}</td>
          <td>{{ row.jours_actif }}</td>
          <td>
            {% if row.shopify %}
              {% if row.shopify.color == 'green' %}
              <span class="product-age product-age-fresh" title="{{ row.shopify.product_title }}">{{ row.shopify.age_label }}</span>
              {% elif row.shopify.color == 'orange' %}
              <span class="product-age product-age-moderate" title="{{ row.shopify.product_title }}">{{ row.shopify.age_label }}</span>
              {% else %}
              <span class="product-age product-age-old" title="{{ row.shopify.product_title }}">{{ row.shopify.age_label }}</span>
              {% endif %}
            {% else %}
            <span style="color:var(--muted);font-size:0.8rem">—</span>
            {% endif %}
          </td>
          <td><span class="badge badge-{{ row.recommandation }}">{{ row.recommandation }}</span></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </section>

  <section>
    <h2>Publicités brutes ({{ total_ads }})</h2>
    <table>
      <thead>
        <tr>
          <th>Annonceur</th>
          <th>Date</th>
          <th>Jours actif</th>
          <th>Score drop</th>
          <th>Texte publicitaire</th>
          <th>Aperçu</th>
        </tr>
      </thead>
      <tbody>
        {% for ad in ads %}
        <tr{% if ad.days_active >= 4 and ad.days_active <= 6 %} class="row-fresh"{% endif %}>
          <td><strong>{{ ad.advertiser }}</strong></td>
          <td>{{ ad.date }}</td>
          <td>{{ ad.days_active }}</td>
          <td class="score {% if ad.dropshipping_score >= 3 %}score-high{% elif ad.dropshipping_score == 0 %}score-0{% endif %}">{{ ad.dropshipping_score }}</td>
          <td class="body">{{ ad.body[:200] }}{% if ad.body|length > 200 %}…{% endif %}</td>
          <td>{% if ad.snapshot_url %}<a href="{{ ad.snapshot_url }}" target="_blank" style="color:var(--accent);font-size:0.75rem;">Voir</a>{% endif %}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </section>

  <footer>
    Données issues de la Meta Ad Library API. Usage strictement personnel / veille concurrentielle.
  </footer>
</div>
</body>
"""


_EXCLUDED_DOMAINS = {"facebook.com", "fb.com", "instagram.com", "meta.com", "fb.watch"}


def _first_external_url(candidates: list[str]) -> str | None:
    """Retourne le premier netloc non-Meta parmi les URLs candidates."""
    for raw in candidates:
        try:
            parsed = urlparse(raw)
            netloc = parsed.netloc.lower()
            if any(netloc == d or netloc.endswith("." + d) for d in _EXCLUDED_DOMAINS):
                continue
            if parsed.scheme in ("http", "https") and netloc:
                return f"{parsed.scheme}://{parsed.netloc}"
        except Exception:
            continue
    return None


_STRIP_WORDS = frozenset({
    "fr", "france", "official", "officiel", "officielle",
    "boutique", "store", "shop", "paris",
    "the", "le", "la", "les",
})


def _slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _shop_candidates(page_name: str) -> list[str]:
    """Variantes d'URL depuis le page_name — dernier recours."""
    explicit = re.search(r"\b([a-zA-Z0-9][a-zA-Z0-9-]{2,}\.(com|fr|shop|store|io|net))\b", page_name, re.I)
    if explicit:
        return [f"https://{explicit.group(1).lower()}"]

    full = _slugify(page_name)
    core_words = [w for w in full.split("-") if w not in _STRIP_WORDS and len(w) > 1]
    core = "-".join(core_words) if core_words else full

    slugs = list(dict.fromkeys(
        s for s in [full, full.replace("-", ""), core, core.replace("-", "")]
        if len(s) >= 3
    ))
    candidates: list[str] = []
    for s in slugs:
        candidates.append(f"https://{s}.myshopify.com")
    for s in slugs[:2]:
        candidates.append(f"https://{s}.com")
        candidates.append(f"https://{s}.fr")
    return list(dict.fromkeys(candidates))


def _all_urls_from_captions(captions: list[str]) -> list[str]:
    """
    Retourne toutes les URLs valides extraites des captions Meta, déduplication préservant l'ordre.
    Ignore les captions qui sont des phrases (contiennent un espace) ou trop courtes.
    """
    urls: list[str] = []
    seen: set[str] = set()
    for caption in captions:
        if not caption or " " in caption or len(caption) < 4:
            continue
        url = caption if caption.startswith("http") else f"https://{caption}"
        result = _first_external_url([url])
        if result and result not in seen:
            seen.add(result)
            urls.append(result)
    return urls


def find_shopify_from_ad(advertiser: str, body: str, captions: list[str]) -> dict | None:
    """
    Cherche la boutique Shopify d'un annonceur. Sources par ordre de fiabilité :
    1. ad_creative_link_captions — tous les domaines affichés dans la pub
    2. URL explicite dans le corps de la pub
    3. Slug du page_name — dernier recours
    Note : l'API Facebook page websites nécessite pages_read_engagement,
    permission non disponible avec un token Ad Library.
    """
    # Sources 1-2 : candidats sans HTTP supplémentaire
    candidates: list[str] = list(_all_urls_from_captions(captions))
    body_url = _first_external_url(re.findall(r"https?://[^\s,<>\"\'\\]]+", body))
    if body_url and body_url not in candidates:
        candidates.append(body_url)

    for url in candidates:
        result = fetch_shopify_product_age(url)
        if result:
            return result

    # Source 3 : slug du page_name
    for candidate in _shop_candidates(advertiser):
        result = fetch_shopify_product_age(candidate)
        if result:
            return result

    return None


def fetch_shopify_product_age(shop_url: str) -> dict | None:
    """
    Appelle /products.json?limit=1 (Shopify trie du plus récent au plus ancien par défaut).
    Retourne l'âge du produit le plus récent ou None si la boutique n'est pas Shopify.
    """
    try:
        resp = requests.get(
            f"{shop_url}/products.json",
            params={"limit": 1},
            timeout=5,
            headers={"User-Agent": "competitive-intel/1.0"},
        )
        if not resp.ok:
            return None
        products = resp.json().get("products", [])
        if not products:
            return None

        newest = products[0]
        created_at_str = newest.get("created_at")
        if not created_at_str:
            return None

        created_dt = datetime.fromisoformat(created_at_str)
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=timezone.utc)

        age_days = (datetime.now(timezone.utc) - created_dt).days
        age_label = "< 1j" if age_days == 0 else f"{age_days}j"

        if age_days < 30:
            color = "green"
        elif age_days <= 90:
            color = "orange"
        else:
            color = "red"

        return {
            "age_days": age_days,
            "age_label": age_label,
            "color": color,
            "product_title": newest.get("title", ""),
            "shop_url": shop_url,
            "created_at_raw": created_at_str,
        }
    except Exception:
        return None


def enrich_with_shopify_data(ads: list[dict], token: str) -> None:
    """
    Pour chaque pub, cherche la boutique Shopify via captions → body → slug page_name.
    Déduplique par annonceur : un seul jeu de requêtes par page Meta.
    """
    print("[2/4] Enrichissement Shopify…", end=" ", flush=True)

    debug = bool(os.getenv("DEBUG_URLS"))
    cache: dict[str, dict | None] = {}
    enriched = 0

    for ad in ads:
        advertiser = ad.get("advertiser", "")

        if advertiser not in cache:
            data = find_shopify_from_ad(
                advertiser,
                ad.get("body", ""),
                ad.get("link_captions", []),
            )
            cache[advertiser] = data
            if debug:
                shop = data.get("shop_url") if data else None
                print(
                    f"  [DBG] {advertiser!r}: captions={ad.get('link_captions', [])[:3]} → {shop}",
                    file=sys.stderr,
                )

        ad["shopify"] = cache[advertiser]
        if ad["shopify"]:
            enriched += 1

    unique_found = sum(1 for v in cache.values() if v)
    print(f"OK ({enriched}/{len(ads)} pubs enrichies, {unique_found}/{len(cache)} annonceurs Shopify détectés)")


def detect_dropshipping(body: str) -> int:
    text = body.lower()
    return sum(1 for kw in DROPSHIP_KEYWORDS if kw in text)


def fetch_ads(keyword: str, country: str, limit: int, token: str, min_days: int = 4) -> list[dict]:
    """Interroge l'API Meta Ad Library et retourne les pubs actives depuis ≥ min_days jours."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=min_days)).strftime("%Y-%m-%d")

    params = {
        "search_terms": keyword,
        "ad_reached_countries": json.dumps([country]),
        "ad_active_status": "ACTIVE",
        "ad_delivery_date_max": cutoff,
        "fields": META_FIELDS,
        "limit": min(limit, 100),
        "access_token": token,
    }

    ads = []
    url = META_API_BASE
    today = datetime.now(timezone.utc)

    print(f"[1/4] Récupération des publicités pour « {keyword} » ({country})…")

    while url and len(ads) < limit:
        try:
            resp = requests.get(url, params=params if url == META_API_BASE else {}, timeout=30)
        except requests.RequestException as e:
            print(f"[ERREUR] API Meta (réseau) : {e}", file=sys.stderr)
            sys.exit(1)

        if not resp.ok:
            print(f"[ERREUR] API Meta {resp.status_code} : {resp.text}", file=sys.stderr)
            sys.exit(1)

        data = resp.json()

        if "error" in data:
            err = data["error"]
            print(f"[ERREUR] Meta API : {err.get('message', err)}", file=sys.stderr)
            sys.exit(1)

        for raw in data.get("data", []):
            bodies = raw.get("ad_creative_bodies") or []
            body = bodies[0] if bodies else "(pas de texte)"
            created = raw.get("ad_delivery_start_time", "")
            date = created[:10] if created else "inconnue"

            days_active = 0
            if created:
                try:
                    start_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    if start_dt.tzinfo is None:
                        start_dt = start_dt.replace(tzinfo=timezone.utc)
                    days_active = (today - start_dt).days
                except ValueError:
                    pass

            if days_active < min_days:
                continue

            raw_captions = raw.get("ad_creative_link_captions") or []
            if isinstance(raw_captions, str):
                raw_captions = raw_captions.split()

            ads.append({
                "id": raw.get("id", ""),
                "advertiser": raw.get("page_name") or "Inconnu",
                "body": body,
                "date": date,
                "days_active": days_active,
                "dropshipping_score": detect_dropshipping(body),
                "snapshot_url": raw.get("ad_snapshot_url", ""),
                "link_captions": list(dict.fromkeys(c.strip().lower() for c in raw_captions if c.strip())),
                "page_id": str(raw.get("page_id", "")),
            })

        paging = data.get("paging", {})
        next_url = paging.get("next")
        url = next_url if next_url and len(ads) < limit else None
        params = {}

    print(f"    → {len(ads)} publicités récupérées (filtre ≥ {min_days} jours actifs).")
    return ads[:limit]


def build_analysis_prompt(ads: list[dict], keyword: str, country: str) -> str:
    """Construit le prompt demandant à Claude un tableau JSON structuré par pub."""
    ads_text = []
    for i, ad in enumerate(ads, 1):
        lines = [
            f"--- Pub #{i} ---",
            f"Annonceur : {ad['advertiser']}",
            f"Date de lancement : {ad['date']}",
            f"Jours actif : {ad['days_active']}",
            f"Score dropshipping : {ad['dropshipping_score']}",
            f"Texte : {ad['body'][:500]}",
        ]
        ads_text.append("\n".join(lines))

    ads_block = "\n\n".join(ads_text)

    return f"""Tu es un expert en marketing e-commerce avec 15 ans d'expérience en analyse concurrentielle sur Meta Ads.

On t'a fourni {len(ads)} publicités actives sur Meta pour la niche « {keyword} » dans le pays « {country} ».

Voici les données :

{ads_block}

---

Analyse chaque publicité et retourne UNIQUEMENT un tableau JSON valide (sans texte avant ou après), où chaque objet correspond à une pub dans l'ordre fourni.

Format strict pour chaque objet :
{{
  "produit_identifie": "nom ou catégorie du produit",
  "accroche_principale": "formule ou angle d'accroche résumé en 1 phrase",
  "angle_de_vente": "prix|urgence|preuve_sociale|bénéfice_produit|storytelling|garantie|autre",
  "public_cible": "description courte de la cible probable",
  "score_dropshipping": <reprendre le score déjà calculé, entier 0-9>,
  "jours_actif": <reprendre le nombre de jours déjà calculé>,
  "recommandation": "tester|surveiller|ignorer"
}}

Règles pour la recommandation :
- tester = pub ancienne (≥ 14 jours) avec angle clair → signal de rentabilité
- surveiller = potentiel incertain (7-13 jours ou signal faible)
- ignorer = signal trop faible, texte vague, ou pub trop récente

Réponds UNIQUEMENT avec le tableau JSON. Aucun texte avant ou après."""


def analyze_with_claude(ads: list[dict], keyword: str, country: str) -> str:
    """Appelle l'API Anthropic directement et récupère l'analyse JSON."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("[ERREUR] ANTHROPIC_API_KEY manquant dans .env", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    prompt = build_analysis_prompt(ads, keyword, country)

    print("[3/4] Analyse Claude en cours…", end=" ", flush=True)

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}],
    )

    print("OK")
    return message.content[0].text.strip()


def extract_json(text: str) -> list[dict]:
    """Extrait le tableau JSON de la réponse Claude, robuste aux éventuels préambules."""
    match = re.search(r'\[.*\]', text, re.DOTALL)
    if not match:
        raise ValueError("Aucun tableau JSON trouvé dans la réponse Claude.")
    return json.loads(match.group(0))


def build_report(ads: list[dict], analysis: str, keyword: str, country: str) -> str:
    """Génère le rapport HTML via Jinja2."""
    advertisers = {ad["advertiser"] for ad in ads if ad["advertiser"]}
    days_list = [ad["days_active"] for ad in ads if ad["days_active"] > 0]
    oldest = max(days_list) if days_list else 0

    try:
        analysis_data = extract_json(analysis)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"[AVERTISSEMENT] JSON invalide ({e}) — section analyse vide.", file=sys.stderr)
        analysis_data = []

    analysis_rows = []
    for i, item in enumerate(analysis_data):
        ad = ads[i] if i < len(ads) else {}
        analysis_rows.append({
            "advertiser": ad.get("advertiser", "Inconnu"),
            "produit_identifie": item.get("produit_identifie", "—"),
            "accroche_principale": item.get("accroche_principale", "—"),
            "angle_de_vente": item.get("angle_de_vente", "—"),
            "public_cible": item.get("public_cible", "—"),
            "score_dropshipping": item.get("score_dropshipping", 0),
            "jours_actif": item.get("jours_actif", 0),
            "recommandation": item.get("recommandation", "ignorer"),
            "shopify": ad.get("shopify"),
        })

    template = Template(HTML_TEMPLATE)
    return template.render(
        keyword=keyword,
        country=country,
        generated_at=datetime.now().strftime("%d/%m/%Y à %H:%M"),
        total_ads=len(ads),
        unique_advertisers=len(advertisers),
        oldest_ad=oldest,
        analysis_rows=analysis_rows,
        ads=ads,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Analyse les publicités Meta Ad Library pour une niche e-commerce."
    )
    parser.add_argument("--keyword", required=True, help="Mot-clé de recherche")
    parser.add_argument("--country", default="FR", help="Code pays ISO (défaut: FR)")
    parser.add_argument("--limit", type=int, default=50, help="Nombre max de pubs (défaut: 50)")
    parser.add_argument("--output", default=None, help="Nom du fichier HTML de sortie")
    parser.add_argument("--min-days", type=int, default=4, help="Ancienneté minimale des pubs en jours (défaut: 4)")
    args = parser.parse_args()

    keyword = args.keyword.strip()
    country = args.country.upper().strip()
    limit = max(1, min(args.limit, 500))

    if args.output:
        output_path = Path(args.output)
    else:
        slug = keyword.lower().replace(" ", "_")
        date_str = datetime.now().strftime("%Y%m%d")
        output_path = Path(f"rapport_{slug}_{country}_{date_str}.html")

    token = os.getenv("META_ACCESS_TOKEN")
    if not token:
        print("[ERREUR] META_ACCESS_TOKEN manquant dans .env", file=sys.stderr)
        sys.exit(1)

    min_days = max(1, args.min_days)
    ads = fetch_ads(keyword, country, limit, token, min_days)

    if not ads:
        print("[AVERTISSEMENT] Aucune publicité trouvée (ou aucune active depuis ≥ 3 jours).")
        sys.exit(0)

    enrich_with_shopify_data(ads, token)

    analysis = analyze_with_claude(ads, keyword, country)

    print("[4/4] Génération du rapport HTML…", end=" ", flush=True)
    html = build_report(ads, analysis, keyword, country)
    output_path.write_text(html, encoding="utf-8")
    print(f"OK → {output_path.resolve()}")


if __name__ == "__main__":
    main()

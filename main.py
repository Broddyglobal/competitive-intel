"""
Competitive Intel — Meta Ad Library Analyzer
Interroge l'API Meta Ad Library et génère un rapport stratégique via Claude.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import subprocess

import requests
from dotenv import load_dotenv
from jinja2 import Template

load_dotenv()

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

META_API_BASE = "https://graph.facebook.com/v19.0/ads_archive"
META_FIELDS = "id,ad_creative_bodies,ad_snapshot_url,page_name,ad_delivery_start_time,ad_delivery_stop_time"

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
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: 'DM Sans', system-ui, sans-serif; line-height: 1.65; }
  .container { max-width: 900px; margin: 0 auto; padding: 2.5rem 1.5rem; }
  header { border-bottom: 1px solid var(--border); padding-bottom: 1.5rem; margin-bottom: 2rem; }
  header h1 { font-size: 1.75rem; font-weight: 900; letter-spacing: -0.02em; }
  header .meta { color: var(--muted); font-size: 0.875rem; margin-top: 0.4rem; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 2.5rem; }
  .stat { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 1.25rem; }
  .stat .value { font-size: 2rem; font-weight: 900; color: var(--accent); letter-spacing: -0.02em; }
  .stat .label { font-size: 0.8rem; color: var(--muted); margin-top: 0.25rem; text-transform: uppercase; letter-spacing: 0.05em; }
  section { margin-bottom: 2.5rem; }
  h2 { font-size: 1.1rem; font-weight: 700; letter-spacing: -0.01em; margin-bottom: 1rem; padding-bottom: 0.5rem; border-bottom: 1px solid var(--border); color: var(--accent); }
  .analysis { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 1.5rem; white-space: pre-wrap; font-size: 0.9rem; line-height: 1.75; }
  .analysis h3 { font-size: 1rem; font-weight: 700; margin: 1.25rem 0 0.5rem; color: var(--accent); }
  .analysis h3:first-child { margin-top: 0; }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
  th { background: var(--surface); color: var(--muted); text-align: left; padding: 0.6rem 0.75rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; border-bottom: 1px solid var(--border); }
  td { padding: 0.6rem 0.75rem; border-bottom: 1px solid var(--border); vertical-align: top; }
  td.body { max-width: 320px; color: var(--muted); }
  tr:last-child td { border-bottom: none; }
  .badge { display: inline-block; background: var(--border); border-radius: 4px; padding: 0.15rem 0.5rem; font-size: 0.7rem; color: var(--muted); }
  .badge.active { background: rgba(34,197,94,0.15); color: var(--success); }
  footer { border-top: 1px solid var(--border); padding-top: 1rem; margin-top: 2rem; font-size: 0.75rem; color: var(--muted); }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>Rapport Veille — « {{ keyword }} »</h1>
    <div class="meta">Pays : {{ country }} &nbsp;·&nbsp; Généré le {{ generated_at }} &nbsp;·&nbsp; Modèle : Claude Code CLI</div>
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
      <div class="value">{{ oldest_ad }}</div>
      <div class="label">Plus ancienne pub</div>
    </div>
  </div>

  <section>
    <h2>Analyse stratégique</h2>
    <div class="analysis">{{ analysis }}</div>
  </section>

  <section>
    <h2>Publicités récupérées ({{ total_ads }})</h2>
    <table>
      <thead>
        <tr>
          <th>Annonceur</th>
          <th>Date</th>
          <th>Texte publicitaire</th>
          <th>Aperçu</th>
        </tr>
      </thead>
      <tbody>
        {% for ad in ads %}
        <tr>
          <td><strong>{{ ad.advertiser }}</strong></td>
          <td>{{ ad.date }}</td>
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


def fetch_ads(keyword: str, country: str, limit: int, token: str) -> list[dict]:
    """Interroge l'API Meta Ad Library et retourne les pubs structurées."""

    params = {
        "search_terms": keyword,
        "ad_reached_countries": json.dumps([country]),
        "ad_active_status": "ACTIVE",
        "fields": META_FIELDS,
        "limit": min(limit, 100),
        "access_token": token,
    }

    ads = []
    url = META_API_BASE

    print(f"[1/3] Récupération des publicités pour « {keyword} » ({country})…")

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

            ads.append({
                "id": raw.get("id", ""),
                "advertiser": raw.get("page_name") or "Inconnu",
                "body": body,
                "date": date,
                "snapshot_url": raw.get("ad_snapshot_url", ""),
            })

        paging = data.get("paging", {})
        next_url = paging.get("next")
        url = next_url if next_url and len(ads) < limit else None
        params = {}

    print(f"    → {len(ads)} publicités récupérées.")
    return ads[:limit]


def build_analysis_prompt(ads: list[dict], keyword: str, country: str) -> str:
    """Construit le prompt d'analyse pour Claude."""
    ads_text = []
    for i, ad in enumerate(ads, 1):
        lines = [
            f"--- Pub #{i} ---",
            f"Annonceur : {ad['advertiser']}",
            f"Date de lancement : {ad['date']}",
            f"Texte : {ad['body'][:500]}",
        ]
        ads_text.append("\n".join(lines))

    ads_block = "\n\n".join(ads_text)

    return f"""Tu es un expert en marketing e-commerce avec 15 ans d'expérience en analyse concurrentielle sur Meta Ads.

On t'a fourni {len(ads)} publicités actives sur Meta pour la niche « {keyword} » dans le pays « {country} ».

Voici les données :

{ads_block}

---

Produis une analyse stratégique structurée en 5 sections :

## 1. Accroches récurrentes
Identifie les formules, questions, angles émotionnels et appels à l'action qui reviennent le plus. Cite des exemples exacts du corpus.

## 2. Angles de vente dominants
Classe les pubs par angle : prix/promo, urgence, preuve sociale, bénéfice produit, storytelling, comparaison concurrents, garantie… Donne des pourcentages approximatifs.

## 3. Produits et offres fortement poussés
Quels produits, catégories ou offres concentrent le budget ? Y a-t-il des bundles, upsells ou offres récurrentes visibles ?

## 4. Signaux de rentabilité (durée de diffusion)
Les pubs les plus anciennes sont les plus rentables — identifie les annonceurs et messages qui tournent depuis longtemps et explique ce que ça signifie.

## 5. Recommandations concrètes
3 à 5 recommandations actionnables pour un opérateur e-commerce dans cette niche, basées sur les patterns détectés. Sois précis et concret, pas générique.

Rédige en français. Sois direct, précis, et orienté résultats business."""


def analyze_with_claude(ads: list[dict], keyword: str, country: str) -> str:
    """Appelle Claude Code CLI via subprocess et récupère l'analyse."""
    system_context = (
        "Tu es un expert marketing e-commerce spécialisé en analyse "
        "concurrentielle Meta Ads. Tu analyses des données publicitaires "
        "brutes et produis des insights stratégiques actionnables. "
        "Tu réponds toujours en français avec précision et concision.\n\n"
    )
    full_prompt = system_context + build_analysis_prompt(ads, keyword, country)

    print("[2/3] Analyse Claude en cours…", end=" ", flush=True)

    try:
        proc = subprocess.Popen(
            "claude -p",
            shell=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        stdout, stderr = proc.communicate(input=full_prompt, timeout=300)
    except subprocess.TimeoutExpired:
        proc.kill()
        print("\n[ERREUR] Timeout : Claude CLI n'a pas répondu dans les délais.", file=sys.stderr)
        sys.exit(1)

    if proc.returncode != 0:
        msg = stderr.strip() or "erreur inconnue"
        print(f"\n[ERREUR] Claude CLI (code {proc.returncode}) : {msg}", file=sys.stderr)
        sys.exit(1)

    print("OK")
    return stdout.strip()


def build_report(ads: list[dict], analysis: str, keyword: str, country: str) -> str:
    """Génère le rapport HTML via Jinja2."""
    advertisers = {ad["advertiser"] for ad in ads if ad["advertiser"]}

    dates = [ad["date"] for ad in ads if ad["date"] and ad["date"] != "inconnue"]
    oldest = min(dates) if dates else "inconnue"

    template = Template(HTML_TEMPLATE)
    return template.render(
        keyword=keyword,
        country=country,
        generated_at=datetime.now().strftime("%d/%m/%Y à %H:%M"),
        total_ads=len(ads),
        unique_advertisers=len(advertisers),
        oldest_ad=oldest,
        analysis=analysis,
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

    ads = fetch_ads(keyword, country, limit, token)

    if not ads:
        print("[AVERTISSEMENT] Aucune publicité trouvée. Vérifie le mot-clé et le token Meta.")
        sys.exit(0)

    analysis = analyze_with_claude(ads, keyword, country)

    print("[3/3] Génération du rapport HTML…", end=" ", flush=True)
    html = build_report(ads, analysis, keyword, country)
    output_path.write_text(html, encoding="utf-8")
    print(f"OK → {output_path.resolve()}")


if __name__ == "__main__":
    main()

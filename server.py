"""
Competitive Intel — Interface Web
Serveur HTTP minimal (stdlib uniquement) pour lancer main.py depuis le navigateur.
"""

import http.server
import socketserver
import subprocess
import json
import os
import sys
import webbrowser
import threading
import datetime
import urllib.request
import urllib.parse
from pathlib import Path
from urllib.parse import parse_qs

from dotenv import load_dotenv
load_dotenv()

LOG_FILE = Path(__file__).parent / "server.log"


def log(msg: str):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}\n"
    LOG_FILE.open("a", encoding="utf-8").write(line)


def refresh_meta_token() -> None:
    """Exchange the current Meta token for a long-lived 60-day token at startup."""
    app_id = os.environ.get("META_APP_ID")
    app_secret = os.environ.get("META_APP_SECRET")
    current_token = os.environ.get("META_ACCESS_TOKEN")

    if not all([app_id, app_secret, current_token]):
        log("[token] META_APP_ID, META_APP_SECRET ou META_ACCESS_TOKEN manquant — renouvellement ignoré")
        return

    params = urllib.parse.urlencode({
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": current_token,
    })
    url = f"https://graph.facebook.com/v19.0/oauth/access_token?{params}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "competitive-intel/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        log(f"[token] Échec du renouvellement (serveur reste fonctionnel) : {e}")
        return

    new_token = data.get("access_token")
    expires_in = data.get("expires_in", 0)

    if not new_token:
        log(f"[token] Réponse inattendue de l'API Meta : {data}")
        return

    expires_days = expires_in // 86400
    log(f"[token] Token longue durée obtenu — expire dans ~{expires_days} jours")

    os.environ["META_ACCESS_TOKEN"] = new_token

    env_path = BASE_DIR / ".env"
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
        updated = []
        found = False
        for line in lines:
            if line.startswith("META_ACCESS_TOKEN="):
                updated.append(f"META_ACCESS_TOKEN={new_token}")
                found = True
            else:
                updated.append(line)
        if not found:
            updated.append(f"META_ACCESS_TOKEN={new_token}")
        env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")
        log("[token] .env mis à jour avec le nouveau token")

PORT = int(os.environ.get("PORT", 5000))
BASE_DIR = Path(__file__).parent

FORM_HTML = """\
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Veille Meta Ads</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;600;900&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #09090b;
    --surface: #18181b;
    --border: #27272a;
    --accent: #f59e0b;
    --text: #fafafa;
    --muted: #a1a1aa;
    --error: #ef4444;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: var(--bg);
    color: var(--text);
    font-family: 'Geist', system-ui, sans-serif;
    min-height: 100dvh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 2rem;
  }
  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 2.5rem;
    width: 100%;
    max-width: 480px;
  }
  h1 { font-size: 1.5rem; font-weight: 900; letter-spacing: -0.02em; margin-bottom: 0.25rem; }
  .subtitle { color: var(--muted); font-size: 0.875rem; margin-bottom: 2rem; }
  .field { margin-bottom: 1.25rem; }
  label {
    display: block;
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 0.5rem;
  }
  input[type="text"], select {
    width: 100%;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text);
    font-family: inherit;
    font-size: 0.95rem;
    padding: 0.75rem 1rem;
    outline: none;
    transition: border-color 0.15s ease;
    appearance: none;
  }
  input[type="text"]:focus, select:focus { border-color: var(--accent); }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
  button {
    width: 100%;
    background: var(--accent);
    color: #09090b;
    border: none;
    border-radius: 8px;
    font-family: inherit;
    font-size: 0.95rem;
    font-weight: 700;
    padding: 0.875rem;
    cursor: pointer;
    margin-top: 0.5rem;
    transition: opacity 0.15s ease, transform 0.1s ease;
  }
  @media (hover: hover) and (pointer: fine) { button:hover { opacity: 0.88; } }
  button:active { transform: scale(0.97); }
  button:disabled { opacity: 0.45; cursor: not-allowed; transform: none; }
  .status {
    display: none;
    margin-top: 1.25rem;
    padding: 0.875rem 1rem;
    border-radius: 8px;
    font-size: 0.875rem;
    line-height: 1.5;
  }
  .status.loading {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    background: rgba(245,158,11,0.07);
    border: 1px solid rgba(245,158,11,0.18);
    color: var(--accent);
  }
  .status.error {
    display: block;
    background: rgba(239,68,68,0.07);
    border: 1px solid rgba(239,68,68,0.2);
    color: var(--error);
    white-space: pre-wrap;
  }
  .spinner {
    width: 15px; height: 15px;
    border: 2px solid rgba(245,158,11,0.25);
    border-top-color: var(--accent);
    border-radius: 50%;
    animation: spin 0.65s linear infinite;
    flex-shrink: 0;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { .spinner { animation: none; } }
</style>
</head>
<body>
<div class="card">
  <h1>Veille Meta Ads</h1>
  <p class="subtitle">Analyse les publicités actives sur une niche e-commerce</p>

  <form id="form">
    <div class="field">
      <label for="keyword">Mot-clé</label>
      <input type="text" id="keyword" name="keyword"
             placeholder="ex: baskets femme, montre homme..." autocomplete="off">
    </div>

    <div class="row">
      <div class="field">
        <label for="country">Pays</label>
        <select id="country" name="country">
          <option value="FR">France (FR)</option>
          <option value="BE">Belgique (BE)</option>
          <option value="DE">Allemagne (DE)</option>
          <option value="GB">Royaume-Uni (UK)</option>
          <option value="US">États-Unis (US)</option>
        </select>
      </div>
      <div class="field">
        <label for="limit">Publicités</label>
        <select id="limit" name="limit">
          <option value="25">25</option>
          <option value="50" selected>50</option>
          <option value="100">100</option>
        </select>
      </div>
    </div>
    <div class="row">
      <div class="field">
        <label for="min-days">Ancienneté min.</label>
        <select id="min-days" name="min_days">
          <option value="4" selected>4 jours</option>
          <option value="7">7 jours</option>
          <option value="14">14 jours</option>
          <option value="30">30 jours</option>
        </select>
      </div>
    </div>

    <button type="submit" id="btn">Générer le rapport</button>

    <div class="status" id="loading">
      <div class="spinner"></div>
      <span id="loading-text">Récupération des publicités…</span>
    </div>
    <div class="status" id="error"></div>
  </form>
</div>

<script>
(function () {
  'use strict';

  var btn        = document.getElementById('btn');
  var loadingEl  = document.getElementById('loading');
  var loadingText = document.getElementById('loading-text');
  var errorEl    = document.getElementById('error');

  var stepMsgs = [
    'Recuperation des publicites...',
    'Analyse en cours avec Claude...',
    'Generation du rapport HTML...'
  ];
  var stepTimes = [0, 12, 55];

  function showError(msg) {
    loadingEl.style.display = 'none';
    errorEl.style.cssText = 'display:block';
    errorEl.className = 'status error';
    errorEl.textContent = msg;
    btn.disabled = false;
  }

  function showLoading() {
    errorEl.style.display = 'none';
    errorEl.className = 'status';
    loadingEl.style.cssText = '';
    loadingEl.className = 'status loading';
    btn.disabled = true;
  }

  btn.addEventListener('click', function (e) {
    e.preventDefault();

    var keyword = document.getElementById('keyword').value.trim();
    var country = document.getElementById('country').value;
    var limit   = document.getElementById('limit').value;
    var minDays = document.getElementById('min-days').value;

    if (!keyword) {
      showError('Veuillez saisir un mot-cle.');
      return;
    }

    showLoading();
    loadingText.textContent = stepMsgs[0];

    var start = Date.now();
    var timer = setInterval(function () {
      var elapsed = (Date.now() - start) / 1000;
      for (var i = stepTimes.length - 1; i >= 0; i--) {
        if (elapsed >= stepTimes[i]) {
          loadingText.textContent = stepMsgs[i];
          break;
        }
      }
    }, 1000);

    var body = 'keyword=' + encodeURIComponent(keyword)
             + '&country=' + encodeURIComponent(country)
             + '&limit=' + encodeURIComponent(limit)
             + '&min_days=' + encodeURIComponent(minDays);

    fetch('/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: body
    })
    .then(function (resp) {
      clearInterval(timer);
      return resp.json().then(function (data) {
        if (!resp.ok || data.error) throw new Error(data.error || 'Erreur inconnue');
        window.location.href = data.url;
      });
    })
    .catch(function (err) {
      clearInterval(timer);
      showError(err.message || 'Erreur inconnue.');
    });
  });
})();
</script>
</body>
</html>"""


class Handler(http.server.BaseHTTPRequestHandler):

    def do_GET(self):
        full = self.path
        path = full.split('?')[0]
        log(f"GET {full}")

        if path == '/':
            self._html(FORM_HTML)
        elif path == '/ping':
            self._json({'ok': True})
        elif path.startswith('/report/'):
            filename = path[len('/report/'):]
            report = BASE_DIR / filename
            if report.exists() and report.suffix == '.html' and report.parent == BASE_DIR:
                self._html(report.read_text(encoding='utf-8'))
            else:
                log(f"  -> rapport introuvable : {filename}")
                self._text(404, 'Rapport introuvable.')
        else:
            self._text(404, 'Not found.')

    def do_POST(self):
        path = self.path.split('?')[0]
        if path != '/generate':
            self._text(404, 'Not found.')
            return

        length = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(length).decode('utf-8') if length else ''
        params = parse_qs(raw)

        keyword  = params.get('keyword', [''])[0].strip()
        country  = params.get('country', ['FR'])[0].strip()
        limit    = params.get('limit', ['50'])[0].strip()
        min_days = params.get('min_days', ['4'])[0].strip()

        log(f"POST /generate — keyword={keyword!r} country={country} limit={limit} min_days={min_days}")

        if not keyword:
            log("  -> erreur : mot-clé vide")
            self._json({'error': 'Mot-clé requis.'}, 400)
            return

        log("  -> lancement main.py…")
        try:
            result = subprocess.run(
                [sys.executable, 'main.py',
                 '--keyword', keyword,
                 '--country', country,
                 '--limit', limit,
                 '--min-days', min_days],
                capture_output=True,
                text=True,
                encoding='utf-8',
                cwd=BASE_DIR,
                timeout=360,
            )
        except subprocess.TimeoutExpired:
            log("  -> timeout main.py")
            self._json({'error': 'Timeout : analyse trop longue (6 min max).'}, 500)
            return

        log(f"  -> main.py terminé, code={result.returncode}")
        if result.stdout:
            log(f"  stdout: {result.stdout.strip()[:300]}")
        if result.stderr:
            log(f"  stderr: {result.stderr.strip()[:300]}")

        if result.returncode != 0:
            error = (result.stderr or result.stdout or 'Erreur inconnue').strip()
            self._json({'error': error}, 500)
            return

        report_path = None
        for line in result.stdout.split('\n'):
            if 'OK →' in line:
                report_path = Path(line.split('OK →')[-1].strip())
            elif 'OK ->' in line:
                report_path = Path(line.split('OK ->')[-1].strip())

        if report_path and report_path.exists():
            log(f"  -> rapport OK : {report_path.name}")
            self._json({'url': f'/report/{report_path.name}'})
        else:
            log(f"  -> rapport introuvable : {report_path}")
            self._json({'error': 'Rapport généré introuvable.'}, 500)

    def _html(self, content: str):
        data = content.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload: dict, status: int = 200):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data)

    def _text(self, status: int, body: str):
        data = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def kill_existing_on_port(port: int) -> None:
    """Kill any process already listening on the given port (Windows only)."""
    try:
        import subprocess as _sp
        result = _sp.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, encoding='utf-8', errors='replace'
        )
        current_pid = str(os.getpid())
        for line in result.stdout.splitlines():
            if f":{port}" in line and "LISTENING" in line:
                parts = line.split()
                pid = parts[-1]
                if pid != current_pid:
                    _sp.run(["taskkill", "/F", "/PID", pid],
                            capture_output=True)
                    log(f"[startup] Instance précédente (PID {pid}) arrêtée")
    except Exception:
        pass


def main():
    kill_existing_on_port(PORT)
    refresh_meta_token()
    with ReusableTCPServer(('', PORT), Handler) as httpd:
        url = f'http://localhost:{PORT}'
        print(f'Veille concurrentielle -> {url}')
        print('Ctrl+C pour arreter.')
        if not os.environ.get("PORT"):
            threading.Timer(0.8, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print('\nServeur arrete.')


if __name__ == '__main__':
    main()

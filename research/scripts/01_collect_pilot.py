"""Pilot veri toplama (GitHub Search API).

Her ajan icin sabit bir zaman penceresindeki TUM kapanmis PR'lar sayfalanarak toplanir.
Ayni pencere icin inceleme ve CI niteleyicileriyle ek aramalar yapilir; kesisimden
PR duzeyinde 'incelendi mi', 'onaylandi mi', 'CI durumu' bilgisi turetilir.
Tum istekler data/raw/cache altinda saklanir; betik kaldigi yerden devam eder.
Gerekli: gh CLI (oturum acik). Kullanim: python scripts/01_collect_pilot.py
"""
import json, os, subprocess, time, hashlib, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'data', 'raw', 'cache'); os.makedirs(CACHE, exist_ok=True)
OUT = os.path.join(ROOT, 'data', 'raw', 'pilot_search.jsonl')
PAUSE = 7  # saniye; GitHub ikincil hiz sinirina takilmamak icin

AGENTS = {  # ajan: (tanimlayici niteleyici, pencere)
    'Claude Code':    ('"Generated with Claude Code"',     '2026-10-14T12:00:00Z..2026-10-14T12:03:59Z'),
    'OpenAI Codex':   ('head:codex/',                      '2026-10-14T12:00:00Z..2026-10-14T12:14:59Z'),
    'GitHub Copilot': ('author:app/copilot-swe-agent',     '2026-10-14T12:00:00Z..2026-10-14T17:59:59Z'),
    'Devin':          ('author:app/devin-ai-integration',  '2026-10-14T06:00:00Z..2026-10-14T17:59:59Z'),
    'Cursor':         ('author:app/cursor',                '2026-10-14T00:00:00Z..2026-10-15T23:59:59Z'),
}
QUALIFIERS = ['', 'review:none', 'review:approved', 'review:changes_requested',
              'status:success', 'status:failure', 'status:pending']

def search(q, page):
    key = hashlib.sha1(f'{q}|{page}'.encode()).hexdigest()
    path = os.path.join(CACHE, key + '.json')
    if os.path.exists(path):
        return json.load(open(path))
    for attempt in range(8):
        r = subprocess.run(['gh', 'api', '-X', 'GET', 'search/issues', '-f', f'q={q}',
                            '-f', 'per_page=100', '-f', f'page={page}', '-f', 'sort=created', '-f', 'order=asc'],
                           capture_output=True, text=True)
        time.sleep(PAUSE)
        if r.returncode == 0:
            d = json.loads(r.stdout); json.dump(d, open(path, 'w')); return d
        if 'rate limit' in (r.stdout + r.stderr).lower():
            print('  hiz siniri, bekleniyor...', flush=True); time.sleep(60 * (attempt + 1)); continue
        print('  hata:', r.stderr[:200], flush=True); time.sleep(10)
    raise RuntimeError(q)

def collect(q):
    items, page = [], 1
    while True:
        d = search(q, page)
        items += d.get('items', [])
        total = d.get('total_count', 0)
        if len(d.get('items', [])) < 100 or len(items) >= min(total, 1000):
            return items, total
        page += 1

if __name__ == '__main__':
    rows = {}
    log = []
    for agent, (ident, window) in AGENTS.items():
        base_q = f'is:pr is:closed {ident} created:{window}'
        for qual in QUALIFIERS:
            q = f'{base_q} {qual}'.strip()
            items, total = collect(q)
            log.append({'agent': agent, 'qualifier': qual or 'base', 'total_count': total, 'retrieved': len(items)})
            print(agent, qual or 'base', total, len(items), flush=True)
            for it in items:
                u = it['html_url']
                if qual == '':
                    it['agent'] = agent; it['window'] = window; it['flags'] = []
                    rows.setdefault(u, it)
                else:
                    rows.setdefault(u, {'_qualifier_only': True, 'html_url': u, 'flags': []})
                    rows[u].setdefault('flags', []).append(qual)
    with open(OUT, 'w') as f:
        for r in rows.values():
            if not r.get('_qualifier_only'):
                f.write(json.dumps(r) + '\n')
    json.dump(log, open(os.path.join(ROOT, 'data', 'raw', 'collection_log.json'), 'w'), indent=1)
    print('yazildi', OUT)

"""Hoca revizyonu m.6: PR açıklamaları birleştirme kararından SONRA düzenlenmiş mi?
GitHub GraphQL API'sinden her PR için açıklamanın düzenleme zamanlarını çeker ve kapanma zamanıyla karşılaştırır.

Örneklem: P1'den ajan x sonuç katmanlı 8.000 PR + "test edilmedi" beyanı içeren tüm P1 PR'ları (tohum 42).
Çıktı:   results/duzenleme_gecmisi.csv   (her satır bir PR; kaldığı yerden devam eder)

Çalıştırma (PowerShell):
    $env:GITHUB_TOKEN = "TOKENIN"
    python scripts\\23_duzenleme_gecmisi.py --deneme 20     # önce 20 PR ile dene
    python scripts\\23_duzenleme_gecmisi.py                 # tam çalıştırma
Token koda yazılmaz; yalnızca ortam değişkeninden okunur."""
import argparse, csv, json, os, re, sys, time, urllib.request, urllib.error
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'duzenleme_gecmisi.csv')
FIELDS = ['id', 'url', 'agent', 'merged', 'has_untested', 'closed_at', 'durum', 'created_at_gh', 'closed_at_gh',
          'last_edited_at', 'n_edits', 'n_edits_after_close', 'first_edit_after_close', 'edits_truncated']
BATCH = 40

def sample():
    d = pd.read_parquet(os.path.join(ROOT, 'data', 'processed', 'aidev_prs.parquet'))
    d = d[d.P1].copy()
    d['strat'] = d.agent.astype(str) + '_' + d.merged.astype(str)
    n = 8000
    s = d.groupby('strat', group_keys=False).apply(lambda g: g.sample(max(1, round(n * len(g) / len(d))), random_state=42))
    s = pd.concat([s, d[d.has_untested.astype(bool)]]).drop_duplicates('id')
    return s[['id', 'url', 'agent', 'merged', 'has_untested', 'closed_at']].reset_index(drop=True)

def gql(query, token):
    req = urllib.request.Request('https://api.github.com/graphql', data=json.dumps({'query': query}).encode(),
                                 headers={'Authorization': f'Bearer {token}', 'User-Agent': 'kalibre-ders-projesi'})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401,):
                sys.exit('Token geçersiz (401). Yeni bir token oluşturup GITHUB_TOKEN değişkenine yaz.')
            wait = 60 if e.code in (403, 429) else 10 * (attempt + 1)
            print(f'  GitHub {e.code}; {wait} sn bekleniyor...', flush=True); time.sleep(wait)
        except Exception as e:
            print(f'  Bağlantı hatası ({e}); tekrar denenecek...', flush=True); time.sleep(10 * (attempt + 1))
    return None

def build(rows):
    parts = []
    for i, r in enumerate(rows):
        m = re.match(r'https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)', r['url'])
        if not m: continue
        o, n, num = (json.dumps(m[1]), json.dumps(m[2]), m[3])
        parts.append(f'p{i}: repository(owner:{o}, name:{n}) {{ pullRequest(number:{num}) {{ createdAt closedAt lastEditedAt '
                     f'userContentEdits(first:50) {{ totalCount nodes {{ editedAt }} }} }} }}')
    return 'query { rateLimit { remaining resetAt } ' + ' '.join(parts) + ' }'

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--deneme', type=int, default=0); a = ap.parse_args()
    token = os.environ.get('GITHUB_TOKEN')
    if not token: sys.exit('GITHUB_TOKEN ortam değişkeni yok. PowerShell: $env:GITHUB_TOKEN = "TOKENIN"')
    s = sample()
    if a.deneme: s = s.head(a.deneme)
    done = set()
    if os.path.exists(OUT):
        done = set(pd.read_csv(OUT, usecols=['id']).id.astype(str))
    todo = [r for r in s.to_dict('records') if str(r['id']) not in done]
    print(f'Örneklem {len(s)} PR, yapılmış {len(done)}, kalan {len(todo)}', flush=True)
    new = not os.path.exists(OUT)
    with open(OUT, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new: w.writeheader()
        for k in range(0, len(todo), BATCH):
            rows = todo[k:k + BATCH]; res = gql(build(rows), token)
            if res is None: print('  Bu grup atlandı; betiği yeniden çalıştırınca tekrar denenir.'); continue
            data = res.get('data') or {}
            for i, r in enumerate(rows):
                node = (data.get(f'p{i}') or {}).get('pullRequest') if data.get(f'p{i}') else None
                out = {kk: r[kk] for kk in ['id', 'url', 'agent', 'merged', 'has_untested', 'closed_at']}
                if not node:
                    out['durum'] = 'bulunamadi'
                else:
                    edits = [e['editedAt'] for e in (node['userContentEdits']['nodes'] or []) if e and e.get('editedAt')]
                    close = node.get('closedAt') or r['closed_at']
                    after = sorted(e for e in edits if close and e > close)
                    out.update(durum='ok', created_at_gh=node['createdAt'], closed_at_gh=node.get('closedAt'),
                               last_edited_at=node.get('lastEditedAt'), n_edits=node['userContentEdits']['totalCount'],
                               n_edits_after_close=len(after), first_edit_after_close=after[0] if after else '',
                               edits_truncated=node['userContentEdits']['totalCount'] > len(edits))
                w.writerow(out)
            f.flush()
            rl = (data.get('rateLimit') or {})
            print(f'{min(k + BATCH, len(todo))}/{len(todo)} tamam  (GitHub kalan kota: {rl.get("remaining")})', flush=True)
            if rl.get('remaining') is not None and rl['remaining'] < 100:
                print('Kota bitmek üzere; 15 dakika bekleniyor...', flush=True); time.sleep(900)
    print(f'Bitti. Dosya: {OUT}')

if __name__ == '__main__':
    main()

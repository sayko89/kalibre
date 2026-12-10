"""Elle incelenen 29 'celisiyor' PR'ini canli GitHub verisiyle yeniden dogrular.
Neden: AIDev'in commit ayrinti tablosu PR basina en fazla 30 commit iceriyor; daha uzun PR'larda dosya listesi eksik kalabiliyor.
Calistirma:  python scripts\\25_canli_dogrulama.py   ->  results\\celisiyor_29_canli.csv"""
import csv, json, os, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'mcp')); import kalibre_core as K
def gh(u):
    q = urllib.request.Request(u, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'kalibre'})
    if os.environ.get('GITHUB_TOKEN'): q.add_header('Authorization', 'Bearer ' + os.environ['GITHUB_TOKEN'])
    with urllib.request.urlopen(q, timeout=30) as r: return json.load(r)
rows = list(csv.DictReader(open(os.path.join(ROOT, 'results', 'celisiyor_29_dogrulama_girdisi.csv'), encoding='utf-8')))
out = []
for r in rows:
    o, n, num = r['url'].split('/')[3], r['url'].split('/')[4], r['url'].split('/')[6]
    api = f'https://api.github.com/repos/{o}/{n}/pulls/{num}'
    try:
        pr = gh(api); files, p = [], 1
        while True:
            b = gh(f'{api}/files?per_page=100&page={p}'); files += b
            if len(b) < 100 or p >= 30: break
            p += 1
        diff = '\n'.join(f"diff --git a/{f['filename']} b/{f['filename']}\n+++ b/{f['filename']}\n{f.get('patch', '')}" for f in files)
        fa = K.analyse_files(K.parse_evidence(diff)[1])
        tf = [f for f in fa if f['tur']]
        out.append({'No': r['No'], 'karar_onceki': r['karar'], 'url': r['url'], 'canli_commit': pr.get('commits'), 'canli_dosya': len(files),
                    'canli_test_dosyasi': len(tf), 'canli_assert': sum(f['assert'] for f in tf), 'test_dosyalari': ' | '.join(f['dosya'] for f in tf)[:500], 'hata': ''})
    except Exception as e:
        out.append({'No': r['No'], 'karar_onceki': r['karar'], 'url': r['url'], 'hata': str(e)})
    print(out[-1]['No'], out[-1]['karar_onceki'], 'test dosyasi:', out[-1].get('canli_test_dosyasi'), out[-1].get('hata', ''), flush=True)
path = os.path.join(ROOT, 'results', 'celisiyor_29_canli.csv')
with open(path, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['No', 'karar_onceki', 'url', 'canli_commit', 'canli_dosya', 'canli_test_dosyasi', 'canli_assert', 'test_dosyalari', 'hata'])
    w.writeheader(); w.writerows(out)
print('Bitti:', path)

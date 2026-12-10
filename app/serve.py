"""Kalibre web arayüzünü yerelde çalıştırır ve GitHub'dan PR çekmeyi açar.
Çalıştırma:  python app\\serve.py   ->  tarayıcıda http://localhost:8000
İsteğe bağlı: $env:GITHUB_TOKEN = "..." (anonim sınır saatte 60 istek)."""
import json, os, re, urllib.request, urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))

def gh(url):
    req = urllib.request.Request(url, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'kalibre'})
    if os.environ.get('GITHUB_TOKEN'): req.add_header('Authorization', 'Bearer ' + os.environ['GITHUB_TOKEN'])
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)

def fetch_pr(pr_url):
    m = re.match(r'https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)', pr_url.strip())
    if not m: raise ValueError('Geçerli bir GitHub PR adresi değil.')
    api = f'https://api.github.com/repos/{m[1]}/{m[2]}/pulls/{m[3]}'
    pr = gh(api); files, page = [], 1
    while True:
        b = gh(f'{api}/files?per_page=100&page={page}'); files += b
        if len(b) < 100 or page >= 30: break
        page += 1
    diff = '\n'.join(f"diff --git a/{f['filename']} b/{f['filename']}\n+++ b/{f['filename']}\n{f.get('patch', '')}" for f in files)
    return {'title': pr.get('title', ''), 'body': pr.get('body') or '', 'diff': diff, 'n_files': len(files)}

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=HERE, **k)
    def do_GET(self):
        if self.path.startswith('/api/pr'):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try: body, code = json.dumps(fetch_pr(q.get('url', [''])[0]), ensure_ascii=False), 200
            except Exception as e: body, code = json.dumps({'error': str(e)}, ensure_ascii=False), 400
            data = body.encode('utf-8'); self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        return super().do_GET()

if __name__ == '__main__':
    print('Kalibre: http://localhost:8000  (durdurmak için Ctrl+C)')
    ThreadingHTTPServer(('127.0.0.1', 8000), H).serve_forever()

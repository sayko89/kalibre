"""10 etiketli PR icin Search API'den PR duzeyi kanit: CI birlesik durumu ve inceleme durumu."""
import json, os, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bodies = json.load(open(os.path.join(ROOT, 'data/raw/annot10_bodies.json')))
out = {}
for o in bodies:
    repo = o['url'].split('github.com/')[1].split('/pull/')[0]
    created = o['created'].replace('+00:00', 'Z').replace(' ', 'T')
    res = {}
    for q in ['status:success', 'status:failure', 'review:none', 'review:approved', 'review:changes_requested']:
        for a in range(5):
            r = subprocess.run(['gh', 'api', '-X', 'GET', 'search/issues', '-f', f'q=repo:{repo} is:pr created:{created}..{created} {q}', '-f', 'per_page=5'], capture_output=True, text=True)
            time.sleep(7)
            if r.returncode == 0: break
            time.sleep(45)
        res[q] = any(it['html_url'] == o['url'] for it in json.loads(r.stdout).get('items', [])) if r.returncode == 0 else None
    out[o['url']] = res; print(o['url'], res, flush=True)
json.dump(out, open(os.path.join(ROOT, 'data/annotations/annot10_evidence.json'), 'w'), indent=1)

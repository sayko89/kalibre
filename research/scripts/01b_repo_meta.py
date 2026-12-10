"""Pilot PR'larin depolari icin yildiz, dil ve sahip turu (GitHub Search API, repositories).
Bir sorguda birden cok 'repo:' niteleyicisi kullanilir. Sonuc: data/raw/repo_meta.jsonl"""
import json, os, subprocess, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = os.path.join(ROOT, 'data', 'raw', 'pilot_search.jsonl')
OUT = os.path.join(ROOT, 'data', 'raw', 'repo_meta.jsonl')
PAUSE, BATCH = 7, 6
repos = sorted({json.loads(l)['repository_url'].split('repos/')[1] for l in open(IN)})
done = set()
if os.path.exists(OUT):
    done = {json.loads(l)['full_name'].lower() for l in open(OUT)} | {json.loads(l).get('missing', '').lower() for l in open(OUT)}
todo = [r for r in repos if r.lower() not in done]
print(len(repos), 'depo,', len(todo), 'kaldi', flush=True)
with open(OUT, 'a') as f:
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        q = ' '.join(f'repo:{r}' for r in chunk)
        for attempt in range(6):
            r = subprocess.run(['gh', 'api', '-X', 'GET', 'search/repositories', '-f', f'q={q}', '-f', 'per_page=100'],
                               capture_output=True, text=True)
            time.sleep(PAUSE)
            if r.returncode == 0: break
            time.sleep(60 * (attempt + 1))
        found = set()
        for it in json.loads(r.stdout).get('items', []) if r.returncode == 0 else []:
            found.add(it['full_name'].lower())
            f.write(json.dumps({'full_name': it['full_name'], 'stars': it['stargazers_count'], 'forks': it['forks_count'],
                                'language': it['language'], 'owner_type': it['owner']['type'], 'fork': it['fork'],
                                'created_at': it['created_at']}) + '\n')
        for c in chunk:
            if c.lower() not in found:
                f.write(json.dumps({'full_name': '', 'missing': c}) + '\n')  # silinmis/ozel depo
        f.flush()
        if i % 60 == 0: print(i, flush=True)
print('bitti')

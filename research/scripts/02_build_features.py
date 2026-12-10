"""Pilot veriden temizlenmis PR tablosu ve ozellikler uretir.
Girdi : data/raw/pilot_search.jsonl, data/raw/repo_meta.jsonl
Cikti : data/processed/pilot_prs.parquet, data/processed/sentences.parquet,
        results/filter_flow.csv
"""
import json, os, re
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys; sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from kalibre_text import clean_body, split_sentences, label_sentence, BEHAVIORS, task_type

INP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data/raw/pilot_search.jsonl')
OUTP = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'data/processed/pilot_prs.parquet')
rows = [json.loads(l) for l in open(INP)]
meta = {}
mp = os.path.join(ROOT, 'data/raw/repo_meta.jsonl')
if os.path.exists(mp):
    for l in open(mp):
        m = json.loads(l)
        if m.get('full_name'): meta[m['full_name'].lower()] = m

recs, sents = [], []
for r in rows:
    repo = r['repository_url'].split('repos/')[1]
    owner = repo.split('/')[0]
    body = r.get('body') or ''
    user = r['user']['login']
    is_app_author = r['user'].get('type') == 'Bot' or r.get('performed_via_github_app') is not None
    req = re.search(r'Requested by:?\s*@?\*{0,2}([A-Za-z0-9-]+)', body)
    requester = req.group(1) if req else None
    flags = set(r.get('flags', []))
    m = meta.get(repo.lower(), {})
    cb = clean_body(body, r['agent'])
    ss = split_sentences(cb)
    counts = {b: 0 for b in BEHAVIORS}
    for i, s in enumerate(ss):
        lab = label_sentence(s)
        for b in lab: counts[b] += 1
        sents.append({'url': r['html_url'], 'agent': r['agent'], 'i': i, 'sentence': s, **{b: (b in lab) for b in BEHAVIORS}})
    words = len(cb.split())
    ci = 'failure' if 'status:failure' in flags else 'success' if 'status:success' in flags else 'pending_or_none' if 'status:pending' in flags else 'none'
    recs.append({
        'url': r['html_url'], 'repo': repo, 'agent': r['agent'], 'title': r['title'],
        'created_at': r['created_at'], 'closed_at': r['closed_at'],
        'merged': r['pull_request'].get('merged_at') is not None,
        'author': user, 'author_is_app': is_app_author, 'author_association': r['author_association'],
        'requester': requester,
        'owner_authored': (user.lower() == owner.lower()) or (requester is not None and requester.lower() == owner.lower())
                          or owner.lower() in [a['login'].lower() for a in (r.get('assignees') or [])],
        'owner_signal_available': (not is_app_author) or requester is not None or bool(r.get('assignees')),
        'reviewed': 'review:none' not in flags, 'approved': 'review:approved' in flags,
        'changes_requested': 'review:changes_requested' in flags, 'ci': ci,
        'comments': r['comments'], 'task_type': task_type(r['title']),
        'stars': m.get('stars', np.nan), 'language': m.get('language'), 'owner_type': m.get('owner_type'),
        'repo_found': bool(m), 'words': words, 'n_sentences': len(ss),
        'checklist_items': len(re.findall(r'^\s*[-*]\s+\[[ xX]\]', cb, re.M)),
        'headings': len(re.findall(r'^#{1,6}\s', cb, re.M)),
        **{f'n_{b}': counts[b] for b in BEHAVIORS}, **{f'has_{b}': counts[b] > 0 for b in BEHAVIORS},
    })
df = pd.DataFrame(recs).drop_duplicates('url')
df['hours_to_close'] = (pd.to_datetime(df.closed_at) - pd.to_datetime(df.created_at)).dt.total_seconds() / 3600
df['P0'] = True
df['P1'] = ~df.owner_authored
df['P2'] = df.P1 & df.reviewed
os.makedirs(os.path.join(ROOT, 'data/processed'), exist_ok=True)
df.to_parquet(OUTP, index=False)
pd.DataFrame(sents).to_parquet(os.path.join(ROOT, 'data/processed/sentences.parquet'), index=False)

flow = []
for name, mask in [('P0: tum kapanmis PR', df.P0), ('P1: depo sahibi disinda (oz-birlestirme vekili cikarildi)', df.P1),
                   ('P2: P1 ve en az bir inceleme', df.P2)]:
    d = df[mask]
    flow.append({'adim': name, 'PR': len(d), 'depo': d.repo.nunique(), 'birlestirme_orani': round(d.merged.mean(), 3),
                 **{f'PR_{a}': int((d.agent == a).sum()) for a in sorted(df.agent.unique())}})
os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
pd.DataFrame(flow).to_csv(os.path.join(ROOT, 'results/filter_flow.csv'), index=False)
print(pd.DataFrame(flow).to_string())

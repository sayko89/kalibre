"""27 - Kalibre 0.1.1 ile 0.1.2'yi yeni rastgele AIDev örneklerinde karşılaştırır (her biri 6.000 PR).
  fresh  = 2. örnek (seed 2026): 1. tur düzeltmelerinin dış ölçümü; 2. tur düzeltmeleri buna bakılarak yazıldı.
  fresh3 = 3. örnek (seed 7): hiçbir kural yazımında kullanılmadı, asıl ölçüm budur.
Örnekler 26'daki 3.974 PR'ı (ve fresh3 için fresh'i) dışlayarak aidev_prs'ten çekilir.
Diff ve açıklamalar AIDev pr_commit_details / all_pull_request dosyalarından alınır (data/external/{S}_details|bodies.parquet).
Çalıştırma: python research/scripts/27_yeni_ornek_v012.py fresh3   ->  results/v012_fresh3_*.csv"""
import importlib.util, json, os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get('KALIBRE_REPO', os.path.dirname(ROOT))
sys.path.insert(0, REPO); from kalibre_mcp import core as new
# 0.1.1 çekirdeği: git show 5c48c6d:kalibre_mcp/core.py (0.1.1) > data/external/core_v011.py
spec = importlib.util.spec_from_file_location('old', os.environ.get('KALIBRE_V011', os.path.join(ROOT, 'data/external/core_v011.py')))
old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
model = json.load(open(os.path.join(REPO, 'kalibre_mcp/model.json')))

S = sys.argv[1] if len(sys.argv) > 1 else 'fresh'   # fresh = 2. örnek (seed 2026), fresh3 = 3. örnek (seed 7)
ids = pd.read_parquet(os.path.join(ROOT, f'data/external/{S}_ids.parquet')).id
body = dict(pd.read_parquet(os.path.join(ROOT, f'data/external/{S}_bodies.parquet')).pipe(lambda d: zip(d.id, d.body.fillna(''))))
det = pd.read_parquet(os.path.join(ROOT, f'data/external/{S}_details.parquet'))
diffs = {pid: '\n'.join(f"diff --git a/{f} b/{f}\n" + '\n'.join(p for p in g.patch.fillna('') if p) for f, g in d.groupby('filename', sort=False))
         for pid, d in det.groupby('pr_id')}
prs = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet'), columns=['id', 'agent', 'url', 'merged']).set_index('id')

rows = []
for pid in ids:
    if pid not in body: continue
    rec = {'id': pid}
    for name, mod in [('v011', old), ('v012', new)]:
        r = mod.run(body[pid], diffs.get(pid, ''), model)
        rec[name] = r['sonuc']['seviye']
        rec[name + '_cumle'] = next((s['cumle'] for s in r['cumleler'] if s['beyan']), '')
    rec['dosyalar'] = ' | '.join(list(dict.fromkeys(det.loc[det.pr_id == pid, 'filename'].dropna()))[:15]) if rec['v011'] == 'olasi_uyumsuzluk' or rec['v012'] == 'olasi_uyumsuzluk' else ''
    rows.append(rec)
d = pd.DataFrame(rows).join(prs, on='id')
print('PR:', len(d), '/', len(ids))
print(pd.crosstab(d.v011, d.v012, margins=True).to_string())
flag = d[(d.v011 == 'olasi_uyumsuzluk') | (d.v012 == 'olasi_uyumsuzluk')]
flag[['id', 'agent', 'url', 'v011', 'v012', 'v011_cumle', 'dosyalar']].to_csv(os.path.join(ROOT, f'results/v012_{S}_isaretli.csv'), index=False)
d[['id', 'agent', 'v011', 'v012', 'merged']].to_csv(os.path.join(ROOT, f'results/v012_{S}_tum.csv'), index=False)
print('0.1.1 olası uyumsuzluk:', int((d.v011 == 'olasi_uyumsuzluk').sum()), '| 0.1.2:', int((d.v012 == 'olasi_uyumsuzluk').sum()))

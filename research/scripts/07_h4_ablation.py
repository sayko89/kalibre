"""H4 ayristirma: tahmindeki artis davranis isaretlerinden mi, aciklama yapisindan mi geliyor? (AIDev, P1, XGBoost)"""
import os, numpy as np, pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import average_precision_score
from xgboost import XGBClassifier
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SEED = 42; rng = np.random.default_rng(SEED)
df = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet')); d = df[df.P1].reset_index(drop=True)
d['log_words'] = np.log1p(d.words); d['log_stars'] = np.log1p(d.stars); d['log_lines'] = np.log1p(d.lines_changed); d['log_files'] = np.log1p(d.files_changed)
d['checklist_per100w'] = d.checklist_items / np.maximum(d.words, 1) * 100
B = ['untested', 'approval', 'scope', 'hedge', 'procedural']
for b in B: d[f'has_{b}'] = d[f'has_{b}'].astype(int)
y = (~d.merged).astype(int).values; g = d.repo.values
CTRL = ['log_stars', 'log_lines', 'log_files']
SETS = {'kontrol': CTRL, '+ davranis (5 isaret)': CTRL + [f'has_{b}' for b in B],
        '+ davranis (prosedurculuk haric)': CTRL + [f'has_{b}' for b in B if b != 'procedural'],
        '+ yapi (uzunluk, kontrol listesi, baslik)': CTRL + ['log_words', 'checklist_per100w', 'headings'],
        '+ hepsi': CTRL + [f'has_{b}' for b in B] + ['log_words', 'checklist_per100w', 'headings']}
pos_w = (y == 0).sum() / (y == 1).sum(); P = {}
for name, num in SETS.items():
    p = np.zeros(len(d))
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(d, y, g):
        m = Pipeline([('p', ColumnTransformer([('c', OneHotEncoder(handle_unknown='ignore'), ['agent', 'task_type']), ('n', 'passthrough', num)])),
                      ('m', XGBClassifier(n_estimators=300, learning_rate=0.05, max_depth=4, tree_method='hist', scale_pos_weight=pos_w, random_state=SEED, n_jobs=2))])
        m.fit(d.iloc[tr], y[tr]); p[te] = m.predict_proba(d.iloc[te])[:, 1]
    P[name] = p; print(name, round(average_precision_score(y, p), 4), flush=True)
ur = np.unique(g); ix = {k: np.where(g == k)[0] for k in ur}
rows = []
for name in SETS:
    if name == 'kontrol': continue
    a, b = P[name], P['kontrol']; v = []
    for _ in range(500):
        ii = np.concatenate([ix[k] for k in rng.choice(ur, len(ur))]); v.append(average_precision_score(y[ii], a[ii]) - average_precision_score(y[ii], b[ii]))
    lo, hi = np.percentile(v, [2.5, 97.5])
    rows.append({'ozellik seti': name, 'PR-AUC': average_precision_score(y, a), 'kontrole gore fark': average_precision_score(y, a) - average_precision_score(y, b), '%95 GA (depo bootstrap)': f'[{lo:.4f}, {hi:.4f}]'})
out = pd.DataFrame(rows); out.round(4).to_csv(os.path.join(ROOT, 'results/aidev/H4_ablation.csv'), index=False); print(out.round(4).to_string())

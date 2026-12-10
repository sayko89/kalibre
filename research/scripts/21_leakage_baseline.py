"""Hoca revizyonu m.3 ve m.6: pozitif sinif, temel referans (DummyClassifier) ve zaman sizintisi duyarlilik analizi.
Pozitif sinif = reddedilme (birlestirilmeden kapanma). Yildiz sayisi veri seti toplandiginda (karardan sonra) olculdugu
icin yildizsiz kontrol seti ile ablasyon tekrarlanir."""
import os, numpy as np, pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.dummy import DummyClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from xgboost import XGBClassifier
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SEED = 42; rng = np.random.default_rng(SEED)
d = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet')); d = d[d.P1].reset_index(drop=True)
d['log_words'] = np.log1p(d.words); d['log_stars'] = np.log1p(d.stars); d['log_lines'] = np.log1p(d.lines_changed); d['log_files'] = np.log1p(d.files_changed)
d['checklist_per100w'] = d.checklist_items / np.maximum(d.words, 1) * 100
B = ['untested', 'approval', 'scope', 'hedge', 'procedural']
for b in B: d[f'has_{b}'] = d[f'has_{b}'].astype(int)
y = (~d.merged).astype(int).values; g = d.repo.values
BEH = [f'has_{b}' for b in B]; STR = ['log_words', 'checklist_per100w', 'headings']
SETS = {'kontrol (yildizsiz)': ['log_lines', 'log_files'], '+ davranis': ['log_lines', 'log_files'] + BEH,
        '+ yapi': ['log_lines', 'log_files'] + STR}
cv = list(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(d, y, g))
def run(num, dummy=False):
    p = np.zeros(len(d))
    for tr, te in cv:
        m = DummyClassifier(strategy='prior') if dummy else Pipeline([('p', ColumnTransformer([('c', OneHotEncoder(handle_unknown='ignore'), ['agent', 'task_type']), ('n', 'passthrough', num)])),
                ('m', XGBClassifier(n_estimators=300, learning_rate=0.05, max_depth=4, tree_method='hist', random_state=SEED, n_jobs=2))])
        m.fit(d.iloc[tr], y[tr]); p[te] = m.predict_proba(d.iloc[te])[:, 1]
    return p
P = {'Dummy (sinif orani)': run([], True)}
for k, v in SETS.items(): P[k] = run(v); print(k, round(average_precision_score(y, P[k]), 4), flush=True)
ur = np.unique(g); ix = {k: np.where(g == k)[0] for k in ur}
rows = []
for k, p in P.items():
    r = {'set': k, 'PR-AUC': average_precision_score(y, p), 'ROC-AUC': roc_auc_score(y, p) if p.std() > 0 else 0.5}
    if k not in ('Dummy (sinif orani)', 'kontrol (yildizsiz)'):
        b = P['kontrol (yildizsiz)']; v = []
        for _ in range(300):
            ii = np.concatenate([ix[j] for j in rng.choice(ur, len(ur))]); v.append(average_precision_score(y[ii], p[ii]) - average_precision_score(y[ii], b[ii]))
        r['fark'] = r['PR-AUC'] - average_precision_score(y, b); r['%95 GA'] = '[%.4f, %.4f]' % tuple(np.percentile(v, [2.5, 97.5]))
    rows.append(r)
out = pd.DataFrame(rows); out.round(4).to_csv(os.path.join(ROOT, 'results/aidev/H4_sizinti_dummy.csv'), index=False)
print('pozitif sinif = reddedilme, oran', round(y.mean(), 4)); print(out.round(4).to_string())

"""m.6: Karardan sonra duzenlenmis aciklamalarin orani ve duyarlilik analizi (23_duzenleme_gecmisi.py ciktisi ile)."""
import os, numpy as np, pandas as pd, statsmodels.formula.api as smf, statsmodels.api as sm
from statsmodels.stats.proportion import proportion_confint
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import average_precision_score
from xgboost import XGBClassifier
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
e = pd.read_csv(os.path.join(ROOT, 'results/duzenleme_gecmisi.csv')); e = e[e.durum == 'ok'].copy()
e['post'] = (e.n_edits_after_close > 0) | (pd.to_datetime(e.last_edited_at) > pd.to_datetime(e.closed_at_gh))
d = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet'))
d = d.merge(e[['id', 'post', 'first_edit_after_close', 'closed_at_gh']], on='id')
# P1 agirliklari: 8000'lik katmanli orneklem + tum untested -> untested'i P1 oranina geri agirliklandir
P1 = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet')); P1 = P1[P1.P1]
pu = P1.has_untested.mean(); su = d.has_untested.mean()
d['w'] = np.where(d.has_untested, pu / su, (1 - pu) / (1 - su))
rows = []
k, n = int(d.post.sum()), len(d); lo, hi = proportion_confint(k, n, method='wilson')
wr = np.average(d.post, weights=d.w)
rows.append({'olcu': 'karardan sonra duzenlenen aciklama', 'deger': f'{k}/{n} = %{100*k/n:.2f} [%{100*lo:.2f}, %{100*hi:.2f}]; P1 agirlikli %{100*wr:.2f}'})
gap = (pd.to_datetime(d.first_edit_after_close) - pd.to_datetime(d.closed_at_gh)).dt.total_seconds() / 60
rows.append({'olcu': 'kapanistan ilk duzenlemeye sure (dk), medyan [ceyrekler]', 'deger': f'{gap.median():.1f} [{gap.quantile(.25):.1f}, {gap.quantile(.75):.1f}]'})
for g in ['agent', 'merged', 'has_untested']:
    for v, s in d.groupby(g).post: rows.append({'olcu': f'{g}={v}', 'deger': f'{int(s.sum())}/{len(s)} = %{100*s.mean():.2f}'})
B = ['untested', 'approval', 'scope', 'hedge', 'procedural']
d['log_words'] = np.log1p(d.words); d['log_lines'] = np.log1p(d.lines_changed); d['log_files'] = np.log1p(d.files_changed)
d['log_stars'] = np.log1p(d.stars.fillna(0)); d['stars_missing'] = d.stars.isna().astype(int)
for b in B: d[f'has_{b}'] = d[f'has_{b}'].astype(int)
d['m'] = d.merged.astype(int)
f = 'm ~ ' + ' + '.join(f'has_{b}' for b in B) + ' + log_words + C(agent) + C(task_type) + log_stars + log_lines + log_files'
glm = []
for lab, dd in [('orneklem, tumu', d), ('orneklem, karar sonrasi duzenlenenler cikarildi', d[~d.post])]:
    m = smf.glm(f, dd, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(dd.repo)[0]})
    for b in ['untested', 'hedge', 'procedural']:
        c, se = m.params[f'has_{b}'], m.bse[f'has_{b}']
        glm.append({'kurulum': lab, 'n': len(dd), 'davranis': b, 'OR': round(np.exp(c), 3), 'GA': f'[{np.exp(c-1.96*se):.2f}; {np.exp(c+1.96*se):.2f}]', 'p': round(m.pvalues[f'has_{b}'], 4)})
glm = pd.DataFrame(glm)
d['checklist_per100w'] = d.checklist_items / np.maximum(d.words, 1) * 100
SETS = {'kontrol': ['log_lines', 'log_files'], '+davranis': ['log_lines', 'log_files'] + [f'has_{b}' for b in B],
        '+yapi': ['log_lines', 'log_files', 'log_words', 'checklist_per100w', 'headings']}
abl = []
for lab, dd in [('tumu', d.reset_index(drop=True)), ('duzenlenenler cikarildi', d[~d.post].reset_index(drop=True))]:
    y = (dd.m == 0).astype(int).values; cv = list(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(dd, y, dd.repo))
    res = {'kurulum': lab, 'n': len(dd), 'Dummy': round(y.mean(), 3)}
    for k_, v in SETS.items():
        p = np.zeros(len(dd))
        for tr, te in cv:
            mm = Pipeline([('p', ColumnTransformer([('c', OneHotEncoder(handle_unknown='ignore'), ['agent', 'task_type']), ('n', 'passthrough', v)])),
                           ('x', XGBClassifier(n_estimators=300, learning_rate=0.05, max_depth=4, random_state=42, n_jobs=2))])
            mm.fit(dd.iloc[tr], y[tr]); p[te] = mm.predict_proba(dd.iloc[te])[:, 1]
        res[k_] = round(average_precision_score(y, p), 3)
    abl.append(res)
abl = pd.DataFrame(abl)
pd.DataFrame(rows).to_csv(os.path.join(ROOT, 'results/duzenleme_oran.csv'), index=False)
glm.to_csv(os.path.join(ROOT, 'results/duzenleme_glm.csv'), index=False); abl.to_csv(os.path.join(ROOT, 'results/duzenleme_ablasyon.csv'), index=False)
print(pd.DataFrame(rows).to_string(index=False)); print(glm.to_string(index=False)); print(abl.to_string(index=False))

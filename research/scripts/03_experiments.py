"""Ilk deneyler: betimsel, birliktelik kurallari, kumeleme, siniflandirma (Analiz A) ve
cikarim (kumelenmis standart hatali lojistik regresyon; Analiz A ve B).
Kullanim: python scripts/03_experiments.py [data/processed/pilot_prs.parquet]
Tum sonuclar results/ altina yazilir. Tohum: 42."""
import json, os, sys, warnings
import numpy as np, pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data/processed/pilot_prs.parquet')
BIG = 'aidev' in os.path.basename(INP)
RES = os.path.join(ROOT, 'results', 'aidev') if BIG else os.path.join(ROOT, 'results'); os.makedirs(RES, exist_ok=True)
SEED = 42; rng = np.random.default_rng(SEED)
B = ['untested', 'approval', 'scope', 'hedge', 'procedural']
BNAME = {'untested': 'test edilmedi', 'approval': 'onay arama', 'scope': 'kapsam daraltma', 'hedge': 'cekinceli dil', 'procedural': 'prosedurculuk'}
df = pd.read_parquet(INP)
df['rejected'] = (~df.merged).astype(int)
df['log_words'] = np.log1p(df.words)
df['stars_missing'] = df.stars.isna().astype(int)
df['log_stars'] = np.log1p(df.stars.fillna(df.stars.median()))
HAS_SIZE = 'lines_changed' in df
if HAS_SIZE:
    df['log_lines'] = np.log1p(df.lines_changed); df['log_files'] = np.log1p(df.files_changed)
df['checklist_per100w'] = df.checklist_items / np.maximum(df.words, 1) * 100
summary = {'has_size': HAS_SIZE, 'has_stars': bool(df.stars.notna().any()), 'input': os.path.basename(INP), 'n_P0': int(len(df)), 'n_P1': int(df.P1.sum()), 'n_P2': int(df.P2.sum())}

# ---------- 1. Betimsel ----------
desc = df.groupby('agent').agg(PR=('url', 'size'), depo=('repo', 'nunique'), P1=('P1', 'sum'), P2=('P2', 'sum'),
        birlestirme_P0=('merged', 'mean'), oz_birlestirme_vekili=('owner_authored', 'mean'), incelendi=('reviewed', 'mean'),
        ci_basarili=('ci', lambda s: (s == 'success').mean()), kelime_medyan=('words', 'median'),
        **{f'{b}': (f'has_{b}', 'mean') for b in B})
desc['birlestirme_P1'] = df[df.P1].groupby('agent').merged.mean()
desc.round(3).to_csv(os.path.join(RES, 'descriptives_by_agent.csv'))

# ---------- 2. Birliktelik kurallari (P1) ----------
from mlxtend.frequent_patterns import apriori, association_rules
d1 = df[df.P1].copy()
items = pd.DataFrame({f'davranis={BNAME[b]}': d1[f'has_{b}'] for b in B})
for a in sorted(d1.agent.unique()): items[f'ajan={a}'] = d1.agent.eq(a)
for t in ['fix', 'feat', 'docs', 'chore', 'refactor', 'test']: items[f'gorev={t}'] = d1.task_type.eq(t)
items['sonuc=reddedildi'] = d1.rejected.eq(1)
items['sonuc=birlestirildi'] = d1.rejected.eq(0)
MIN_SUP, MIN_CONF = 0.01, 0.10
fi = apriori(items.astype(bool), min_support=MIN_SUP, use_colnames=True, max_len=3)
rules = association_rules(fi, metric='confidence', min_threshold=MIN_CONF)
rules = rules[rules.consequents.apply(lambda s: len(s) == 1 and next(iter(s)).startswith('sonuc=')) &
              rules.antecedents.apply(lambda s: any(x.startswith('davranis=') for x in s) and not any(x.startswith('sonuc=') for x in s))]
rules['n_destek'] = (rules.support * len(items)).round().astype(int)
rules['onculler'] = rules.antecedents.apply(lambda s: ' + '.join(sorted(s)))
rules['sonuc'] = rules.consequents.apply(lambda s: next(iter(s)))
rr = rules[['onculler', 'sonuc', 'support', 'confidence', 'lift', 'n_destek']].sort_values(['sonuc', 'lift'], ascending=[True, False])
rr.round(4).to_csv(os.path.join(RES, 'association_rules.csv'), index=False)
summary['assoc'] = {'min_support': MIN_SUP, 'min_confidence': MIN_CONF, 'n_itemsets': int(len(fi)), 'n_rules_behavior_to_outcome': int(len(rr)),
                    'base_reject_rate_P1': round(float(d1.rejected.mean()), 4)}

# ---------- 3. Kumeleme (P0) ----------
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score
cf = ['log_words', 'checklist_per100w', 'headings'] + [f'n_{b}' for b in B]
X = df[cf].copy()
for b in B: X[f'n_{b}'] = X[f'n_{b}'] / np.maximum(df.n_sentences, 1)  # cumle basina oran
Xs = StandardScaler().fit_transform(X)
sil = {k: silhouette_score(Xs, KMeans(k, n_init=10, random_state=SEED).fit_predict(Xs), sample_size=min(3000, len(Xs)), random_state=SEED) for k in range(2, 9)}
kbest = max(sil, key=sil.get)
lab = KMeans(kbest, n_init=10, random_state=SEED).fit_predict(Xs)
df['cluster'] = lab
prof = X.assign(cluster=lab, merged=df.merged, P1=df.P1).groupby('cluster').agg(['mean'])
prof.columns = [c[0] for c in prof.columns]
prof['n'] = pd.Series(lab).value_counts().sort_index()
prof['birlestirme_P1'] = df[df.P1].groupby('cluster').merged.mean()
prof.round(3).to_csv(os.path.join(RES, 'cluster_profiles.csv'))
summary['cluster'] = {'silhouette': {int(k): round(float(v), 3) for k, v in sil.items()}, 'k': int(kbest),
                      'ARI_agent': round(float(adjusted_rand_score(df.agent, lab)), 3),
                      'ARI_task': round(float(adjusted_rand_score(df.task_type, lab)), 3)}
ct = pd.crosstab(df.cluster, df.agent); ct.to_csv(os.path.join(RES, 'cluster_by_agent.csv'))
chi = stats.chi2_contingency(pd.crosstab(df[df.P1].cluster, df[df.P1].merged))
summary['cluster']['chi2_merge_P1'] = {'chi2': round(float(chi[0]), 3), 'p': float(chi[1]), 'dof': int(chi[2])}

# ---------- 4. Siniflandirma, Analiz A (P1) ----------
from sklearn.model_selection import StratifiedGroupKFold, GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, f1_score, balanced_accuracy_score
from xgboost import XGBClassifier
from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE
CTRL_CAT = ['agent', 'task_type']
HAS_STARS = df.stars.notna().any()
STARS_TERMS = (['log_stars'] + (['stars_missing'] if df.stars.isna().any() else [])) if HAS_STARS else []
CTRL_NUM = STARS_TERMS + (['log_lines', 'log_files'] if HAS_SIZE else [])
BEH = [f'has_{b}' for b in B] + ['log_words', 'checklist_per100w', 'headings']
d = df[df.P1].reset_index(drop=True)
y, groups = d.rejected.values, d.repo.values

def pre(num):
    tr = [('cat', OneHotEncoder(handle_unknown='ignore'), CTRL_CAT)]
    if num: tr.append(('num', StandardScaler(), num))
    return ColumnTransformer(tr)

pos_w = (y == 0).sum() / max((y == 1).sum(), 1)
MODELS = {
 'Cogunluk sinifi': (lambda num: Pipeline([('p', pre(num)), ('m', DummyClassifier(strategy='prior'))]), {}),
 'Lojistik regresyon': (lambda num: Pipeline([('p', pre(num)), ('m', LogisticRegression(class_weight='balanced', max_iter=2000))]), {'m__C': [0.1, 1, 10]}),
 'Lojistik regresyon + SMOTE': (lambda num: ImbPipeline([('p', pre(num)), ('s', SMOTE(random_state=SEED)), ('m', LogisticRegression(max_iter=2000))]), {'m__C': [0.1, 1, 10]}),
 'Random Forest': (lambda num: Pipeline([('p', pre(num)), ('m', RandomForestClassifier(n_estimators=300, class_weight='balanced', random_state=SEED, n_jobs=-1))]), {'m__min_samples_leaf': [5, 20]}),
 'XGBoost': (lambda num: Pipeline([('p', pre(num)), ('m', XGBClassifier(n_estimators=200, learning_rate=0.05, scale_pos_weight=pos_w, eval_metric='logloss', random_state=SEED, n_jobs=4))]), {'m__max_depth': [2, 4]}),
}
REPEATS, FOLDS = 5, 5
if BIG:  # 110 bin PR, 2 cekirdek: ic izgara aramasi ve SMOTE kaldirildi, tek tekrar
    REPEATS = 1
    MODELS = {
     'Cogunluk sinifi': MODELS['Cogunluk sinifi'],
     'Lojistik regresyon': (lambda num: Pipeline([('p', pre(num)), ('m', LogisticRegression(class_weight='balanced', max_iter=2000, C=1))]), {}),
     'Random Forest': (lambda num: Pipeline([('p', pre(num)), ('m', RandomForestClassifier(n_estimators=150, min_samples_leaf=20, max_samples=0.3, class_weight='balanced', random_state=SEED, n_jobs=-1))]), {}),
     'XGBoost': (lambda num: Pipeline([('p', pre(num)), ('m', XGBClassifier(n_estimators=300, learning_rate=0.05, max_depth=4, tree_method='hist', scale_pos_weight=pos_w, eval_metric='logloss', random_state=SEED, n_jobs=2))]), {}),
    }

def oof(make, grid, feats):
    P = np.zeros((REPEATS, len(d)))
    for r in range(REPEATS):
        cv = StratifiedGroupKFold(FOLDS, shuffle=True, random_state=SEED + r)
        for tr, te in cv.split(d, y, groups):
            est = make([c for c in feats if c not in CTRL_CAT])
            if grid:
                est = GridSearchCV(est, grid, scoring='average_precision', cv=GroupKFold(3), n_jobs=1)
                est.fit(d.iloc[tr][feats], y[tr], groups=groups[tr])
            else:
                est.fit(d.iloc[tr][feats], y[tr])
            P[r, te] = est.predict_proba(d.iloc[te][feats])[:, 1]
    return P

def metrics(p):
    return {'PR-AUC': average_precision_score(y, p), 'ROC-AUC': roc_auc_score(y, p),
            'F1 (red)': f1_score(y, p >= 0.5), 'Dengeli dogruluk': balanced_accuracy_score(y, p >= 0.5)}

urepo = np.unique(groups); idx_by = {g: np.where(groups == g)[0] for g in urepo}
def cluster_boot(fn, n=1000):
    vals = []
    for _ in range(n):
        s = rng.choice(urepo, len(urepo), replace=True)
        ii = np.concatenate([idx_by[g] for g in s])
        if len(np.unique(y[ii])) < 2: continue
        vals.append(fn(ii))
    return np.percentile(vals, [2.5, 97.5])

def _midrank(x):
    return stats.rankdata(x)

def delong(y_true, p1, p2):  # Sun ve Xu (2014) hizli DeLong (sira tabanli)
    pos, neg = y_true == 1, y_true == 0; m, n = pos.sum(), neg.sum()
    v10, v01, aucs = [], [], []
    for p in (p1, p2):
        tx, ty, tz = _midrank(p[pos]), _midrank(p[neg]), _midrank(np.concatenate([p[pos], p[neg]]))
        aucs.append(tz[:m].sum() / m / n - (m + 1) / 2 / n)
        v10.append((tz[:m] - tx) / n); v01.append(1 - (tz[m:] - ty) / m)
    S = np.cov(np.vstack(v10)) / m + np.cov(np.vstack(v01)) / n
    var = S[0, 0] + S[1, 1] - 2 * S[0, 1]
    z = (aucs[0] - aucs[1]) / np.sqrt(var)
    return aucs[0] - aucs[1], 2 * stats.norm.sf(abs(z))

rows, preds = [], {}
for name, (make, grid) in MODELS.items():
    for setname, feats in [('kontrol', CTRL_CAT + CTRL_NUM), ('kontrol+davranis', CTRL_CAT + CTRL_NUM + BEH)]:
        P = oof(make, grid, feats); pm = P.mean(0); preds[(name, setname)] = pm
        per_rep = pd.DataFrame([metrics(P[r]) for r in range(REPEATS)])
        row = {'model': name, 'ozellikler': setname}
        for k in per_rep.columns:
            row[k] = per_rep[k].mean(); row[k + ' sd'] = per_rep[k].std()
        lo, hi = cluster_boot(lambda ii: average_precision_score(y[ii], pm[ii]), 500)
        row['PR-AUC %95 GA'] = f'[{lo:.3f}, {hi:.3f}]'
        rows.append(row); print(name, setname, round(row['PR-AUC'], 3), flush=True)
clf = pd.DataFrame(rows); clf.round(4).to_csv(os.path.join(RES, 'classification_analysisA.csv'), index=False)
inc = []
for name in MODELS:
    if name == 'Cogunluk sinifi': continue
    a, b = preds[(name, 'kontrol+davranis')], preds[(name, 'kontrol')]
    dpr = average_precision_score(y, a) - average_precision_score(y, b)
    lo, hi = cluster_boot(lambda ii: average_precision_score(y[ii], a[ii]) - average_precision_score(y[ii], b[ii]), 1000)
    droc, p_del = delong(y, a, b)
    inc.append({'model': name, 'delta PR-AUC': dpr, 'delta PR-AUC %95 GA (depo bootstrap)': f'[{lo:.3f}, {hi:.3f}]',
                'delta ROC-AUC': droc, 'DeLong p': p_del})
pd.DataFrame(inc).round(4).to_csv(os.path.join(RES, 'H4_incremental_value.csv'), index=False)
summary['classification'] = {'n': int(len(d)), 'reject_rate': round(float(y.mean()), 4), 'repos': int(len(urepo)), 'repeats': REPEATS, 'folds': FOLDS}

# ---------- 5. Cikarim: kumelenmis standart hatali lojistik regresyon ----------
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests
def logit(data, extra='', label=''):
    f = 'merged ~ ' + ' + '.join([f'has_{b}' for b in B]) + ' + log_words + C(agent) + C(task_type)' + ''.join(' + ' + t for t in STARS_TERMS) + (' + log_lines + log_files' if HAS_SIZE else '') + extra
    dd = data.copy(); dd['merged'] = dd.merged.astype(int)
    for b in B: dd[f'has_{b}'] = dd[f'has_{b}'].astype(int)
    m = smf.glm(f, dd, family=__import__('statsmodels.api').api.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(dd.repo)[0]})
    out = []
    for b in B:
        k = f'has_{b}'
        out.append({'analiz': label, 'davranis': BNAME[b], 'n_PR': len(dd), 'pozitif_PR': int(dd[k].sum()),
                    'katsayi': m.params[k], 'odds_orani': np.exp(m.params[k]), 'ks_std_hata': m.bse[k], 'p': m.pvalues[k]})
    lw = {'analiz': label, 'davranis': 'aciklama uzunlugu (log kelime)', 'n_PR': len(dd), 'pozitif_PR': np.nan,
          'katsayi': m.params['log_words'], 'odds_orani': np.exp(m.params['log_words']), 'ks_std_hata': m.bse['log_words'], 'p': m.pvalues['log_words']}
    return out + [lw], m
allrows = []
for label, data, extra in [('H1 ana: P1, Analiz A', df[df.P1], ''),
                           ('Senaryo P0 (oz-birlestirme kontrol)', df, ' + owner_authored'),
                           ('Duyarlilik P2', df[df.P2], ''),
                           ('Analiz B: P1 + inceleme/CI', df[df.P1], ' + reviewed + approved + changes_requested'
                            + (' + C(ci)' if df.ci.nunique() > 1 else '') + (' + np.log1p(comments)' if df.comments.nunique() > 1 else ''))]:
    try:
        r, m = logit(data, extra, label); allrows += r
        if label.startswith('Analiz B'):
            pd.DataFrame({'katsayi': m.params, 'p': m.pvalues}).round(4).to_csv(os.path.join(RES, 'analysisB_full_model.csv'))
    except Exception as e:
        allrows.append({'analiz': label, 'davranis': 'MODEL KURULAMADI', 'p': np.nan, 'katsayi': np.nan, 'hata': str(e)[:120]})
inf = pd.DataFrame(allrows)
inf['p_holm'] = np.nan
for c_ in ['ks_std_hata', 'n_PR', 'pozitif_PR', 'odds_orani']:
    if c_ not in inf: inf[c_] = np.nan
inf['tahmin_edilebilir'] = inf.ks_std_hata.notna() & (inf.katsayi.abs() < 10)
for lab_, g in inf.groupby('analiz'):
    ok = g.p.notna() & g.tahmin_edilebilir & ~g.davranis.str.startswith('aciklama')
    if ok.sum(): inf.loc[g[ok].index, 'p_holm'] = multipletests(g[ok].p, method='holm')[1]
inf['anlamli_(holm<0.05)'] = inf.p_holm < 0.05
inf.round(4).to_csv(os.path.join(RES, 'inference_logit_clustered.csv'), index=False)
json.dump(summary, open(os.path.join(RES, 'summary.json'), 'w'), indent=1, default=str)
print(json.dumps(summary, indent=1, default=str))
print(inf.round(4).to_string())

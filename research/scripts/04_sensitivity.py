"""Duyarlilik analizleri: (1) kume-birlestirme iliskisinin ajan icinde kontrolu,
(2) oz-birlestirme sinyali olmayan Cursor PR'lari cikarilarak H1, (3) sozluk etiketlerinin 10 PR'lik
elle etiketli ornekle karsilastirilmasi."""
import os, sys, json, numpy as np, pandas as pd, statsmodels.formula.api as smf, statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RES = os.path.join(ROOT, 'results')
sys.path.insert(0, os.path.join(ROOT, 'scripts')); sys.path.insert(0, os.path.join(ROOT, 'data', 'annotations'))
from kalibre_text import clean_body, split_sentences, label_sentence, BEHAVIORS
B = BEHAVIORS
df = pd.read_parquet(os.path.join(ROOT, 'data/processed/pilot_prs.parquet'))
# k-means etiketi 03'te yazilmadigi icin ayni tanimla yeniden uretilir
from sklearn.preprocessing import StandardScaler; from sklearn.cluster import KMeans
X = df[['words', 'checklist_items', 'headings'] + [f'n_{b}' for b in B]].copy()
X['words'] = np.log1p(X.words); X['checklist_items'] = df.checklist_items / np.maximum(df.words, 1) * 100
for b in B: X[f'n_{b}'] = X[f'n_{b}'] / np.maximum(df.n_sentences, 1)
df['cluster'] = KMeans(2, n_init=10, random_state=42).fit_predict(StandardScaler().fit_transform(X))
big = df.groupby('cluster').size().idxmax(); df['uzun_listeli_kume'] = (df.cluster != big).astype(int)
d1 = df[df.P1].copy(); d1['merged_i'] = d1.merged.astype(int)
within = d1.groupby(['agent', 'uzun_listeli_kume']).merged_i.agg(['mean', 'size']).unstack()
within.round(3).to_csv(os.path.join(RES, 'cluster_merge_within_agent.csv'))
m = smf.glm('merged_i ~ uzun_listeli_kume + C(agent) + C(task_type)', d1, family=sm.families.Binomial()).fit(
    cov_type='cluster', cov_kwds={'groups': pd.factorize(d1.repo)[0]})
out = {'cluster_effect_agent_controlled': {'coef': float(m.params['uzun_listeli_kume']), 'p': float(m.pvalues['uzun_listeli_kume']),
                                           'odds_ratio': float(np.exp(m.params['uzun_listeli_kume']))}}
# H1 Cursor haric
d2 = d1[d1.agent != 'Cursor'].copy()
for b in B: d2[f'has_{b}'] = d2[f'has_{b}'].astype(int)
d2['log_words'] = np.log1p(d2.words)
m2 = smf.glm('merged_i ~ ' + ' + '.join(f'has_{b}' for b in B) + ' + log_words + C(agent) + C(task_type)', d2,
             family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d2.repo)[0]})
ps = [m2.pvalues[f'has_{b}'] for b in B]
out['H1_excluding_Cursor'] = {'n': int(len(d2)), 'reject_rate': float(1 - d2.merged_i.mean()),
    **{b: {'coef': float(m2.params[f'has_{b}']), 'p': float(m2.pvalues[f'has_{b}']), 'p_holm': float(h)} for b, h in zip(B, multipletests(ps, method='holm')[1])}}
# Sozluk vs elle etiket (10 PR)
from annot10_draft import A
bodies = json.load(open(os.path.join(ROOT, 'data/raw/annot10_bodies.json')))
rows = []
for k, o in enumerate(bodies, 1):
    ss = split_sentences(clean_body(o['body'], o['agent']))
    for i, s in enumerate(ss):
        lex = label_sentence(s); man = set(A[k]['labels'].get(i, {}).get('b', []))
        for b in B:
            rows.append({'pr': k, 'i': i, 'behavior': b, 'lexicon': b in lex, 'manual': b in man})
cmp = pd.DataFrame(rows)
agg = cmp.groupby('behavior').apply(lambda g: pd.Series({'elle_pozitif': int(g.manual.sum()), 'sozluk_pozitif': int(g.lexicon.sum()),
       'dogru_pozitif': int((g.manual & g.lexicon).sum()), 'yanlis_pozitif': int((~g.manual & g.lexicon).sum()),
       'yanlis_negatif': int((g.manual & ~g.lexicon).sum())}))
agg['n_cumle'] = cmp.groupby('behavior').size().iloc[0]
agg.to_csv(os.path.join(RES, 'lexicon_vs_manual_10PR.csv'))
json.dump(out, open(os.path.join(RES, 'sensitivity.json'), 'w'), indent=1)
print(within.round(3)); print(json.dumps(out, indent=1)); print(agg)

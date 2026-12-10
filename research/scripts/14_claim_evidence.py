"""AS3: test beyani ile kanitin karsilastirilmasi ve sonucla iliskisi (AIDev).
Kanit: PR'daki test dosyasi yamalari (pr_commit_details) ve eklenen assert satirlari.
Hukum (yalnizca diff verisi olan PR'lar, files_changed > 0):
  destekleniyor : 'test ekledim' + test dosyasi degismis + en az bir assert eklenmis
  zayif kanit   : 'test ekledim' + test dosyasi degismis ama assert eklenmemis
  celisiyor     : 'test ekledim' + hic test dosyasi degismemis"""
import os, re, numpy as np, pandas as pd, statsmodels.formula.api as smf, statsmodels.api as sm
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, 'results', 'aidev'); os.makedirs(R, exist_ok=True)
d = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet'))
c = pd.read_parquet(os.path.join(ROOT, 'data/aidev_extra/claims.parquet'))
if 'claim_test_added2' not in c: c['claim_test_added2'] = c.claim_test_added
o = pd.read_parquet(os.path.join(ROOT, 'data/aidev_extra/oracles.parquet'))
m = pd.read_parquet(os.path.join(ROOT, 'data/aidev_extra/comments.parquet'))
d = d.merge(c, on='id', how='left').merge(o, on='id', how='left')
for k in ['claim_test_added2', 'claim_test_pass', 'claim_box_tests', 'claim_untested']: d[k] = d[k].fillna(False).astype(bool)
d['test_patches'] = d.test_patches.fillna(0); d['added_asserts'] = d.added_asserts.fillna(0)
d = d[d.files_changed > 0].copy()           # diff verisi olmayan PR'lar cikarilir
d['has_test_change'] = d.test_patches > 0; d['has_assert'] = d.added_asserts > 0
def verdict(r):
    if not r.claim_test_added2: return 'beyan yok'
    if not r.has_test_change: return 'celisiyor'
    return 'destekleniyor' if r.has_assert else 'zayif kanit'
d['hukum'] = d.apply(verdict, axis=1)
# inceleyici test istegi
TREQ = re.compile(r"\b(add|write|include|missing|need[s]?|where are( the)?|any|please add|could you add|can you add)\s+(a\s+|some\s+|unit\s+|more\s+)?tests?\b|\btest coverage\b|\b(did|have) you (test|run)|\bis this tested\b|\bnot tested\b|\bno tests?\b|\bcan you test\b|\btests? (for this|are missing)\b", re.I)
BOTLIKE = re.compile(r"coverage report|coveralls|codecov|sonarcloud|test execution environment|quality gate|deploy preview", re.I)
PRAISE = re.compile(r"\btest coverage (is|looks) (good|solid|great)|\bthanks for (the|adding) tests?", re.I)
mb = m.body.astype(str)
m['treq'] = mb.str.contains(TREQ) & ~mb.str.contains(BOTLIKE) & ~mb.str.contains(PRAISE)
d['n_human_comments'] = d.id.map(m.groupby('pr').size()).fillna(0)
d['reviewer_test_request'] = d.id.map(m.groupby('pr').treq.any()).fillna(False).astype(bool)
out = {}
# 1) ajan bazinda hukum dagilimi
t = pd.crosstab(d.agent, d.hukum, normalize='index').round(3); t['beyan orani'] = d.groupby('agent').claim_test_added2.mean().round(3)
cl = d[d.claim_test_added2]
t['celisiyor (beyan edenler icinde)'] = cl.groupby('agent').hukum.apply(lambda x: (x == 'celisiyor').mean()).round(3)
t['zayif (beyan edenler icinde)'] = cl.groupby('agent').hukum.apply(lambda x: (x == 'zayif kanit').mean()).round(3)
t.to_csv(os.path.join(R, 'AS3_hukum_ajan.csv')); print(t[['beyan orani', 'celisiyor (beyan edenler icinde)', 'zayif (beyan edenler icinde)']]); 
print('genel: beyan', round(d.claim_test_added2.mean(), 3), cl.hukum.value_counts(normalize=True).round(3).to_dict(), 'n_beyan', len(cl))
# "test etmedim" diyenler test dosyasi degistirmis mi (celiski degil, betimsel)
print('untested beyan edenlerde test degisikligi:', round(d[d.claim_untested].has_test_change.mean(), 3), 'genel:', round(d.has_test_change.mean(), 3))
# 2) P1'de birlestirme: hukum kategorisi (referans: beyan yok)
p = d[d.P1].copy(); p['merged'] = p.merged.astype(int)
p['log_stars'] = np.log1p(p.stars.fillna(0)); p['log_lines'] = np.log1p(p.lines_changed); p['log_files'] = np.log1p(p.files_changed); p['log_words'] = np.log1p(p.words)
p['hukum'] = pd.Categorical(p.hukum, ['beyan yok', 'destekleniyor', 'zayif kanit', 'celisiyor'])
for k in ['claim_untested', 'claim_test_pass', 'claim_box_tests', 'has_test_change']: p[k] = p[k].astype(int)
f = 'merged ~ C(hukum) + has_test_change + claim_untested + claim_test_pass + claim_box_tests + C(agent) + C(task_type) + log_stars + log_lines + log_files + log_words'
mod = smf.glm(f, p, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(p.repo)[0]})
rows = []
for k in mod.params.index:
    if 'hukum' in k or k in ('has_test_change', 'claim_untested', 'claim_test_pass', 'claim_box_tests'):
        lo, hi = mod.conf_int().loc[k]
        rows.append({'terim': k, 'odds_orani': round(np.exp(mod.params[k]), 3), '%95 GA': f'[{np.exp(lo):.2f}, {np.exp(hi):.2f}]', 'p': mod.pvalues[k]})
g = pd.DataFrame(rows); g.to_csv(os.path.join(R, 'AS3_birlestirme_glm.csv'), index=False); print(g.to_string())
print('P1 n', len(p), 'depo', p.repo.nunique(), 'hukum dagilimi', p.hukum.value_counts().to_dict())
print('ham birlesme orani:', p.groupby('hukum').merged.mean().round(3).to_dict())
# 3) inceleyici test istegi (en az bir insan yorumu alan P1 PR'lari)
q = p[p.n_human_comments > 0].copy(); q['treq'] = q.reviewer_test_request.astype(int); q['log_comments'] = np.log1p(q.n_human_comments)
mod2 = smf.glm('treq ~ C(hukum) + has_test_change + claim_untested + C(agent) + C(task_type) + log_stars + log_lines + log_files + log_comments', q, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(q.repo)[0]})
rows = []
for k in mod2.params.index:
    if 'hukum' in k or k in ('has_test_change', 'claim_untested'):
        lo, hi = mod2.conf_int().loc[k]; rows.append({'terim': k, 'odds_orani': round(np.exp(mod2.params[k]), 3), '%95 GA': f'[{np.exp(lo):.2f}, {np.exp(hi):.2f}]', 'p': mod2.pvalues[k]})
g2 = pd.DataFrame(rows); g2.to_csv(os.path.join(R, 'AS3_inceleyici_test_istegi_glm.csv'), index=False)
print('\nINCELEYICI TEST ISTEGI (yorum alan P1 PR, n=%d, istek orani %.3f)' % (len(q), q.treq.mean())); print(g2.to_string())
print('ham istek orani:', q.groupby('hukum').treq.mean().round(3).to_dict(), 'untested:', q.groupby('claim_untested').treq.mean().round(3).to_dict())
# celisiyor ile destekleniyor dogrudan karsilastirma (Wald)
for name, mm in [('birlestirme', mod), ('inceleyici test istegi', mod2)]:
    a, b = 'C(hukum)[T.celisiyor]', 'C(hukum)[T.destekleniyor]'
    L = np.zeros(len(mm.params)); L[list(mm.params.index).index(a)] = 1; L[list(mm.params.index).index(b)] = -1
    w = mm.t_test(L); est = float(np.squeeze(w.effect)); ci = np.squeeze(w.conf_int())
    print(f'{name}: celisiyor / destekleniyor OR = {np.exp(est):.2f} [{np.exp(ci[0]):.2f}, {np.exp(ci[1]):.2f}], p = {float(np.squeeze(w.pvalue)):.2g}')
# Dogru karsilastirma: ayni kanit duzeyinde beyan var/yok (celiski = beyan & test degisikligi yok)
print('\n--- Ayni kanit duzeyinde karsilastirma ---')
for lvl, sub in [('test dosyasi degismemis', q[q.has_test_change == 0]), ('test dosyasi degismis', q[q.has_test_change == 1])]:
    sub = sub.copy(); sub['claim'] = sub.claim_test_added2.astype(int)
    mm = smf.glm('treq ~ claim + claim_untested + C(agent) + C(task_type) + log_stars + log_lines + log_files + log_comments', sub, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(sub.repo)[0]})
    lo, hi = np.exp(mm.conf_int().loc['claim'])
    print(f'{lvl}: n={len(sub)}, ham istek orani beyan var {sub[sub.claim==1].treq.mean():.3f} / yok {sub[sub.claim==0].treq.mean():.3f}; OR={np.exp(mm.params["claim"]):.2f} [{lo:.2f}, {hi:.2f}], p={mm.pvalues["claim"]:.2g}')
for lvl, sub in [('test dosyasi degismemis', p[p.has_test_change == 0]), ('test dosyasi degismis', p[p.has_test_change == 1])]:
    sub = sub.copy(); sub['claim'] = sub.claim_test_added2.astype(int)
    mm = smf.glm('merged ~ claim + claim_untested + claim_test_pass + claim_box_tests + C(agent) + C(task_type) + log_stars + log_lines + log_files + log_words', sub, family=sm.families.Binomial()).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(sub.repo)[0]})
    lo, hi = np.exp(mm.conf_int().loc['claim'])
    print(f'BIRLESTIRME {lvl}: n={len(sub)}, ham beyan var {sub[sub.claim==1].merged.mean():.3f} / yok {sub[sub.claim==0].merged.mean():.3f}; OR={np.exp(mm.params["claim"]):.2f} [{lo:.2f}, {hi:.2f}], p={mm.pvalues["claim"]:.2g}')

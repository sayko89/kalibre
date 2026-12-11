"""26 - Kalibre ile NC State MCI dedektörünün (gpt-oss-20b) aynı PR'larda karşılaştırılması.

Girdi:
  - Gong vd. (2026) 974 elle etiketli PR (data/external/gong2026_pr_mci_annotations.csv)
  - NC State projesinin yayımlanmış PR bazlı kararları (detector/runs/*/results.jsonl):
      v2_dev + v2_test = 974 PR (aynı Gong etiketleri), aidev_before + aidev_after = 2 x 1.500 rastgele AIDev PR'ı
  - PR açıklamaları: AIDev all_pull_request.parquet (data/external/tai_bodies.parquet)
  - Diff: AIDev pr_commit_details.parquet'ten bu PR'ların yamaları (data/external/tai_details.parquet)
Kalibre beyan tespiti paketteki sürümün aynısıdır (kural + sınıflandırıcı, kalibre_mcp.core).
Çıktı: results/tai_*.csv ve konsol özeti. Dış veri yeniden dağıtılmaz.
NC State sonuçları: git clone https://github.com/nolanwitt/TAI4SWE_Group_Project data/external/TAI4SWE_Group_Project (lisans dosyası yok; yalnızca okunur, kopyalanmaz).
"""
import json, os, re, sys
import numpy as np, pandas as pd
from statsmodels.stats.contingency_tables import StratifiedTable, mcnemar
from statsmodels.stats.proportion import proportion_confint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAI = os.environ.get('TAI_RUNS', os.path.join(ROOT, 'data/external/TAI4SWE_Group_Project/detector/runs'))
sys.path.insert(0, os.environ.get('KALIBRE_REPO', os.path.dirname(ROOT)))
from kalibre_mcp import core

R = os.path.join(ROOT, 'results'); rng = np.random.default_rng(42)

def runs(*names):
    rows = [json.loads(l) for n in names for l in open(os.path.join(TAI, n, 'results.jsonl'))]
    d = pd.DataFrame(rows); d['id'] = d.pr_id.astype('int64'); d['readable'] = d.has_readable_diff.astype(str) == 'True'
    return d

gold = runs('v2_dev', 'v2_test'); gold['split'] = np.where(gold.index < 325, 'dev', 'test')
test_ids = set(runs('v2_test').id)
rand = runs('aidev_before', 'aidev_after')

bodies = pd.read_parquet(os.path.join(ROOT, 'data/external/tai_bodies.parquet'))
g = pd.read_csv(os.path.join(ROOT, 'data/external/gong2026_pr_mci_annotations.csv'))
body = dict(zip(bodies.id, bodies.body.fillna('')))
body.update(dict(zip(g.pr_id, g.body.fillna(''))))  # Gong'un açıklama metni (etiketlenen sürüm) öncelikli
# Diff: AIDev pr_commit_details (tüm commit'lerdeki dosya yamaları birleştirilir; satırı olmayan PR = değişen dosya yok)
det = pd.read_parquet(os.path.join(ROOT, 'data/external/tai_details.parquet'))
diffs = {pid: '\n'.join(f"diff --git a/{f} b/{f}\n" + '\n'.join(p for p in grp.patch.fillna('') if p) for f, grp in d.groupby('filename', sort=False))
         for pid, d in det.groupby('pr_id')}

model = core.load_model()
def kalibre(pid):
    if pid not in body: return None, None
    r = core.run(body[pid], diffs.get(pid, ''), model)
    lv = r['sonuc']['seviye']
    if lv == 'kanit_yok': lv = 'bos_pr'          # AIDev'de dosya satırı yok = boş PR (GitHub'dan çekildiğinde de 0 dosya döner)
    if lv in ('destekleniyor', 'zayif_kanit'): lv = 'test_var'
    claims = [s['cumle'] for s in r['cumleler'] if s['beyan']]
    return lv, (claims[0] if claims else '')

for d in (gold, rand):
    out = d.id.map(lambda i: kalibre(i)); d['kalibre'] = out.str[0]; d['kalibre_cumle'] = out.str[1]
    d['llm_flag'] = d.pred_label.isin(['partial', 'misaligned']); d['llm_mis'] = d.pred_label == 'misaligned'
    d['k_olasi'] = d.kalibre == 'olasi_uyumsuzluk'; d['k_bos'] = d.kalibre == 'bos_pr'
    d['k_flag'] = d.k_olasi | d.k_bos
    d['bos_kural'] = d.diff_status.isin(['empty', 'no_patch', 'empty_diff']) | ~d.readable  # karşılaştırma: onların boş diff kuralı ~ okunabilir diff yok

print('Kapsam: altın', gold.kalibre.notna().sum(), '/', len(gold), '| rastgele', rand.kalibre.notna().sum(), '/', len(rand))
print('diff_status değerleri:', gold.diff_status.value_counts().to_dict())
gold = gold[gold.kalibre.notna()].copy(); rand = rand[rand.kalibre.notna()].copy()
gold = gold.merge(g[['pr_id', 'failure_type', 'failure_evidence']].rename(columns={'pr_id': 'id'}), on='id', how='left')

def prf(y, p):
    tp = (y & p).sum(); P = tp / p.sum() if p.sum() else np.nan; Rr = tp / y.sum() if y.sum() else np.nan
    F = 2 * P * Rr / (P + Rr) if P and Rr and P + Rr else 0.0
    return P, Rr, F, int(p.sum()), int(tp)

def boot(y, p, B=2000):
    y, p = np.asarray(y), np.asarray(p); n = len(y); fs, ps = [], []
    for _ in range(B):
        i = rng.integers(0, n, n); P, Rr, F, k, _ = prf(y[i], p[i]); fs.append(F); ps.append(P)
    return np.nanpercentile(fs, [2.5, 97.5]), np.nanpercentile(ps, [2.5, 97.5])

rows = []
T = gold[gold.id.isin(test_ids)]
for setname, D in [('Tümü', T), ('Okunabilir diff', T[T.readable])]:
    for hi_name, y in [('uyumsuz', D.gold_label == 'misaligned'), ('kısmi+uyumsuz', D.gold_label.isin(['partial', 'misaligned']))]:
        systems = {'Kalibre (olası uyumsuzluk + boş PR)': D.k_flag, 'Kalibre (yalnızca olası uyumsuzluk)': D.k_olasi,
                   'LLM v2 (NC State)': D.llm_mis if hi_name == 'uyumsuz' else D.llm_flag}
        systems['LLM v2 VEYA Kalibre olası uyumsuzluk'] = systems['LLM v2 (NC State)'] | D.k_olasi
        for s, p in systems.items():
            P, Rr, F, k, tp = prf(y.values, p.values); (flo, fhi), (plo, phi) = boot(y.values, p.values)
            rows.append(dict(kume=setname, pozitif=hi_name, sistem=s, n=len(D), pozitif_n=int(y.sum()), isaretlenen=k, dogru=tp,
                             kesinlik=round(P, 3) if k else np.nan, kesinlik_ga=f'[{plo:.3f}, {phi:.3f}]' if k else '',
                             duyarlilik=round(Rr, 3), f1=round(F, 3), f1_ga=f'[{flo:.3f}, {fhi:.3f}]'))
det = pd.DataFrame(rows); det.to_csv(os.path.join(R, 'tai_tespit.csv'), index=False)
print('\n== Test bölümü (649) ==\n', det.to_string(index=False))

# Kalibre'nin kapsamı: test iddiası içeren "olmayan iş" tutarsızlıkları (974'ün tümü; Kalibre bu veride ayarlanmadı)
TEST_RX = re.compile(r'\btest', re.I)
gold['test_hayalet'] = (gold.failure_type == 'Phantom Changes') & gold.failure_evidence.fillna('').str.contains(TEST_RX)
sc = gold[gold.test_hayalet]
print('\n== Kapsam: test ile ilgili hayalet değişiklik (974 içinde) n =', len(sc), '==')
print(' Kalibre olası uyumsuzluk yakaladı:', int(sc.k_olasi.sum()), '| Kalibre bayrak (boş PR dahil):', int(sc.k_flag.sum()),
      '| LLM bayrak:', int(sc.llm_flag.sum()), '| LLM tür=phantom:', int((sc.pred_type == 'phantom_changes').sum()))
ne = sc[~sc.k_bos]
print(' Boş PR olmayanlar n =', len(ne), '| Kalibre olası:', int(ne.k_olasi.sum()), '| LLM bayrak:', int(ne.llm_flag.sum()))
print(' Kalibre seviyeleri (boş olmayanlar):', ne.kalibre.value_counts().to_dict())
# Kalibre olası uyumsuzluk kesinliği tüm 974'te
ko = gold[gold.k_olasi]
print('\n== Kalibre olası uyumsuzluk, 974 etiketli PR ==  n =', len(ko), ko.gold_label.value_counts().to_dict(),
      '| LLM bayraklı:', int(ko.llm_flag.sum()))
ko[['id', 'agent', 'gold_label', 'gold_type', 'pred_label', 'pred_type', 'kalibre_cumle']].to_csv(os.path.join(R, 'tai_kalibre_olasi_974.csv'), index=False)
# Kapsamdakiler içinde LLM ile Kalibre'nin farklı karar verdiği PR'lar (McNemar)
b = int((ne.k_olasi & ~ne.llm_flag).sum()); c = int((~ne.k_olasi & ne.llm_flag).sum())
print(' Kapsamda yalnız Kalibre / yalnız LLM:', b, '/', c, '| McNemar p =', round(mcnemar([[0, b], [c, 0]], exact=True).pvalue, 3) if b + c else 'yok')

# Rastgele 2.996 PR: uyum ve sonuçlarla ilişki
print('\n== Rastgele AIDev örneği n =', len(rand), '==')
ct = pd.crosstab(rand.kalibre, rand.pred_label, margins=True); print(ct.to_string()); ct.to_csv(os.path.join(R, 'tai_rastgele_capraz.csv'))
ko = rand[rand.k_olasi]
print(' Kalibre olası uyumsuzluk:', len(ko), '| LLM de bayraklı:', int(ko.llm_flag.sum()), '| LLM tür phantom:', int((ko.pred_type == 'phantom_changes').sum()))
ko[['id', 'agent', 'pred_label', 'pred_type', 'evidence', 'kalibre_cumle']].to_csv(os.path.join(R, 'tai_rastgele_kalibre_olasi.csv'), index=False)

prs = pd.read_parquet(os.path.join(ROOT, 'data/processed/aidev_prs.parquet'), columns=['id', 'merged'])
rand = rand.merge(prs, on='id', how='left'); rand = rand[rand.merged.notna()]
res = []
for name, flag, base in [('Kalibre olası uyumsuzluk vs beyan var+test var', rand.k_olasi, rand.kalibre == 'test_var'),
                         ('Kalibre olası uyumsuzluk vs diğer tümü (boş PR hariç)', rand.k_olasi, ~rand.k_olasi & ~rand.k_bos),
                         ('Kalibre boş PR vs diğer tümü', rand.k_bos, ~rand.k_bos),
                         ('LLM uyumsuz vs uyumlu', rand.pred_label == 'misaligned', rand.pred_label == 'aligned')]:
    D = rand[flag | base]; f = flag[D.index]
    tabs = [pd.crosstab(f[D.agent == a], D.merged[D.agent == a].astype(bool)).reindex(index=[True, False], columns=[True, False], fill_value=0).values for a in D.agent.unique()]
    tabs = [t for t in tabs if t.sum(1).min() > 0]
    st = StratifiedTable([t.astype(float) + 0.5 * (t == 0).any() for t in tabs])
    acc_f = D.merged[f].mean(); acc_b = D.merged[~f].mean(); lo, hi = st.oddsratio_pooled_confint()
    res.append(dict(karsilastirma=name, bayrakli_n=int(f.sum()), kabul_bayrakli=round(acc_f, 3), kabul_diger=round(acc_b, 3),
                    OR_MH_ajan=round(st.oddsratio_pooled, 2), OR_GA=f'[{lo:.2f}, {hi:.2f}]', p=round(st.test_null_odds().pvalue, 4)))
res = pd.DataFrame(res); res.to_csv(os.path.join(R, 'tai_kabul.csv'), index=False); print('\n', res.to_string(index=False))

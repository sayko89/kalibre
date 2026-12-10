"""Altin standart: uzlastirma kararlarini uygular; 'ikisi de kismen' + bos dogru etiket = cozulmemis."""
import os, sys, re, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'annotation'); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from kalibre_text import label_sentence
from sklearn.metrics import cohen_kappa_score
L = ['Test edilmedi', 'Onay arama', 'Kapsam daraltma', 'Çekinceli dil', 'Prosedürcülük']
EN = dict(zip(L, ['untested', 'approval', 'scope', 'hedge', 'procedural']))
S = pd.read_excel(os.path.join(OUT, 'insan_Safiye_600.xlsx'), sheet_name='Etiketleme')
m = pd.read_csv(os.path.join(OUT, 'hafif_esleme.csv'))
A = pd.read_excel(os.path.join(OUT, 'LLM_etiketleri_A.xlsx'), sheet_name='Etiketleme').set_index('Satır').loc[m['Satır']].reset_index()
U = pd.read_excel(os.path.join(OUT, 'uzlastirma_Safiye_dolu.xlsx'), sheet_name='Uzlaştırma').set_index('No')
H = S[L].notna().values; Lm = A[L].notna().values
X = np.array([[EN[c] in label_sentence(str(t)) for c in L] for t in S['Cümle']])
def parse(t):
    t = str(t).lower()
    if t.strip() in ('yok', 'nan', ''): return np.zeros(5, bool)
    return np.array([c.lower()[:6] in t for c in L])
G = H.copy(); res = np.ones(len(S), bool)
for i, no in enumerate(S['No']):
    if no not in U.index: continue
    k, dl = U.loc[no, 'Karar'], U.loc[no, 'Doğru etiket']
    if k == 'benimki doğru': G[i] = H[i]
    elif k == 'LLM doğru': G[i] = Lm[i]
    elif isinstance(dl, str) and dl.strip(): G[i] = parse(dl)
    else: res[i] = False
V = pd.read_excel(os.path.join(OUT, 'uzlastirma_son61_dolu.xlsx'), sheet_name='Uzlaştırma').set_index('No')
for i, no in enumerate(S['No']):
    if no not in V.index: continue
    k, dl = V.loc[no, 'Son etiket'], V.loc[no, 'Başka ise yaz']
    if k == 'benimki': G[i] = H[i]
    elif k == "LLM'inki": G[i] = Lm[i]
    elif k == 'hiçbiri': G[i] = False
    elif k == 'başka' and isinstance(dl, str):
        G[i] = (H[i] | Lm[i]) if 'ikisi' in dl.lower() else parse(dl)
    else: continue
    res[i] = True
# uzlastirma oncesi uyum (insan ilk etiket vs LLM), tum 602 cumle
pre = {c: round(cohen_kappa_score(H[:, j], Lm[:, j]), 2) for j, c in enumerate(L)}
print('uzlastirma oncesi insan-LLM kappa', pre)
rows = []
for j, c in enumerate(L):
    g, h, l, x = G[res, j], H[res, j], Lm[res, j], X[res, j]
    f = lambda p: (round((p & g).sum() / max(p.sum(), 1), 2), round((p & g).sum() / max(g.sum(), 1), 2))
    rows.append({'davranis': c, 'altin_pozitif': int(g.sum()), 'oncesi insan-LLM kappa': pre[c], 'ilk insan kappa (altina gore)': round(cohen_kappa_score(g, h), 2), 'LLM kesinlik': f(l)[0], 'LLM duyarlilik': f(l)[1], 'LLM kappa': round(cohen_kappa_score(g, l), 2),
                 'sozluk kesinlik': f(x)[0], 'sozluk duyarlilik': f(x)[1], 'sozluk kappa': round(cohen_kappa_score(g, x), 2)})
r = pd.DataFrame(rows); print('cozulmus', res.sum(), 'cozulmemis', (~res).sum()); print(r.to_string())
r.to_csv(os.path.join(ROOT, 'results', 'altin_standart_karsilastirma.csv'), index=False)
pd.DataFrame(G, columns=L).assign(No=S['No'], cozuldu=res).to_csv(os.path.join(OUT, 'altin_standart_602.csv'), index=False)

"""Kalibre arayuzu icin test-beyani siniflandiricisini egitir ve JSON olarak disa aktarir.
Ozellikler JS tarafinda birebir ayni hesaplanacak sekilde elle yazildi (kelime 1-2 gram + karakter 3-5 gram,
sublinear TF, duzgunlestirilmis IDF, blok basina L2). Egitim verisi: 150 elle etiketli cumle (yalnizca kural
tabanli dedektorun isaretledigi cumleler) -> model yalnizca bu dedektorun isaretledigi cumlelere uygulanir."""
import json, math, re, numpy as np, pandas as pd
from collections import Counter
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, precision_recall_fscore_support, accuracy_score
WRE = re.compile(r"[^\W]{2,}", re.U)
def words(t): 
    toks = WRE.findall(t.lower()); return toks + [a + ' ' + b for a, b in zip(toks, toks[1:])]
def chars(t):
    out = []
    for w in t.lower().split():
        w = ' ' + w + ' '
        for n in range(3, 6):
            if len(w) < n: continue
            out += [w[i:i + n] for i in range(len(w) - n + 1)]
    return out
class Vec:
    def __init__(s, f): s.f = f
    def fit(s, X):
        df = Counter(); [df.update(set(s.f(x))) for x in X]
        s.vocab = {k: i for i, k in enumerate(sorted(df))}; n = len(X)
        s.idf = np.array([math.log((1 + n) / (1 + df[k])) + 1 for k in sorted(df)]); return s
    def transform(s, X):
        r, c, v = [], [], []
        for i, x in enumerate(X):
            cnt = Counter(t for t in s.f(x) if t in s.vocab)
            vals = {s.vocab[t]: (1 + math.log(k)) * s.idf[s.vocab[t]] for t, k in cnt.items()}
            nrm = math.sqrt(sum(q * q for q in vals.values())) or 1
            for j, q in vals.items(): r.append(i); c.append(j); v.append(q / nrm)
        return csr_matrix((v, (r, c)), shape=(len(X), len(s.vocab)))
def feats(Xtr, Xte):
    a, b = Vec(words).fit(Xtr), Vec(chars).fit(Xtr)
    return hstack([a.transform(Xtr), b.transform(Xtr)]).tocsr(), hstack([a.transform(Xte), b.transform(Xte)]).tocsr(), (a, b)
d = pd.read_csv('results/test_beyani_150_sonuc.csv'); X = d.cumle.fillna('').tolist(); y = d.y.values
res = []
for seed in range(20):
    p = np.zeros(len(y))
    for tr, te in StratifiedKFold(10, shuffle=True, random_state=seed).split(X, y):
        A, B, _ = feats([X[i] for i in tr], [X[i] for i in te])
        m = LogisticRegression(C=3, class_weight='balanced', max_iter=5000).fit(A, y[tr]); p[te] = m.predict_proba(B)[:, 1]
    yh = (p >= .5).astype(int); pr, rc, f, _ = precision_recall_fscore_support(y, yh, average='binary')
    res.append([accuracy_score(y, yh), pr, rc, f, roc_auc_score(y, p)])
r = np.array(res); print('CV acc %.3f P %.3f R %.3f F1 %.3f AUC %.3f' % tuple(r.mean(0)), 'sd', r.std(0).round(3))
A, _, (va, vb) = feats(X, X[:1])
m = LogisticRegression(C=3, class_weight='balanced', max_iter=5000).fit(A, y)
nw = len(va.vocab); coef = m.coef_[0]
def pack(v, off):
    return {k: [round(float(v.idf[i]), 5), round(float(coef[off + i]), 5)] for k, i in v.vocab.items() if abs(coef[off + i]) > 1e-6}
model = {'intercept': float(m.intercept_[0]), 'word': pack(va, 0), 'char': pack(vb, nw),
         'cv': dict(zip(['acc', 'prec', 'rec', 'f1', 'auc'], [round(float(x), 3) for x in r.mean(0)])), 'n_train': int(len(y))}
json.dump(model, open('app/model.json', 'w'), ensure_ascii=False, separators=(',', ':'))
# parite testi icin ornek tahminler
test = ['Added unit tests for the parser in tests/test_parser.py', 'Run KOD to verify', 'Created a new directory structure for test files at KOD', 'Added regression test cases']
At = hstack([va.transform(test), vb.transform(test)]).tocsr(); print(json.dumps(dict(zip(test, m.predict_proba(At)[:, 1].round(4).tolist()))))
top = sorted([(coef[va.vocab[k]], k) for k in va.vocab]); print('en olumsuz', top[:8]); print('en olumlu', top[-8:])
import os; print('model KB', os.path.getsize('app/model.json') // 1024)

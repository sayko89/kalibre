import pandas as pd, numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import precision_recall_fscore_support, accuracy_score, roc_auc_score
d = pd.read_excel('annotation/TB150_doldurulmus.xlsx', 'Etiketleme')
d.columns = ['No','url','agent','cumle','etiket','belirsiz','not']
m = pd.read_csv('annotation/test_beyani_150_esleme.csv')
d = d.merge(m[['No','hukum','has_test_change','empty_pr']], on='No')
d['y'] = (d.etiket.str.strip().str.lower()=='evet').astype(int)
print('Genel: gerçek test beyanı oranı (dedektör kesinliği):', d.y.mean().round(3), f'({d.y.sum()}/150)')
print(d.groupby('hukum').y.agg(['size','sum','mean']).round(3))
print('Belirsiz:', d.belirsiz.notna().sum())
print(d.groupby('agent').y.agg(['size','mean']).round(2))
# gerçek çelişki: beyan gerçek + diff'te test yok
c = d[d.hukum=='celisiyor']; print('Çelişiyor içinde gerçek beyan:', c.y.sum(), '/', len(c))
# sınıflandırıcı
X = d.cumle.fillna('')
pipe = make_pipeline(make_union(TfidfVectorizer(ngram_range=(1,2),min_df=1,sublinear_tf=True),
                                TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True)),
                     LogisticRegression(C=3,class_weight='balanced',max_iter=2000))
res=[]
for seed in range(20):
    cv = StratifiedKFold(10, shuffle=True, random_state=seed)
    p = cross_val_predict(pipe, X, d.y, cv=cv, method='predict_proba')[:,1]
    yh=(p>=.5).astype(int)
    pr,rc,f,_=precision_recall_fscore_support(d.y,yh,average='binary')
    res.append([accuracy_score(d.y,yh),pr,rc,f,roc_auc_score(d.y,p)])
r=np.array(res); print('Sınıflandırıcı (10-kat CV x20): acc %.3f P %.3f R %.3f F1 %.3f AUC %.3f'%tuple(r.mean(0)))
print('  std', r.std(0).round(3))
print('Kural (hepsi evet): acc %.3f P %.3f R 1.000 F1 %.3f'%(d.y.mean(), d.y.mean(), 2*d.y.mean()/(1+d.y.mean())))
d.to_csv('results/test_beyani_150_sonuc.csv', index=False)

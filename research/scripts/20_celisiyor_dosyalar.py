"""Gerçek test beyanı olan ama 'çelişiyor' denen 29 PR'ın diff dosyalarını listeler.
Çalıştır: python scripts/20_celisiyor_dosyalar.py  -> results/celisiyor_29_dosyalar.csv (bunu yükle)"""
import glob, os, duckdb, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'data', 'aidev')
p = glob.glob(os.path.join(A, '**', 'pr_commit_details*.parquet'), recursive=True)[0]
ids = pd.read_csv(os.path.join(ROOT, 'results', 'celisiyor_evet_29.csv'))
con = duckdb.connect(); con.register('ids', ids)
q = f"""SELECT i.No, d.pr_id, d.filename
        FROM read_parquet('{p.replace(os.sep, '/')}') d JOIN ids i ON d.pr_id = i.id
        ORDER BY i.No, d.filename"""
df = con.execute(q).df().drop_duplicates(['No', 'filename'])
df.to_csv(os.path.join(ROOT, 'results', 'celisiyor_29_dosyalar.csv'), index=False)
print(df.groupby('No').filename.apply(lambda s: ' | '.join(s.dropna().astype(str)[:8])).to_string())
print('\nKaydedildi: results/celisiyor_29_dosyalar.csv')

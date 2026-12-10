"""AIDev inceleme yorumlarini P0 PR'lari icin cikarir (dis gecerlilik kontrolu icin).
Kaynaklar: pr_review_comments (satir yorumlari), pr_comments (genel yorumlar), pr_reviews (inceleme govdesi).
Bot yorumlari ve PR yazarinin kendi yorumlari ayiklanir. Govde 400 karakterle kirpilir.
Kullanim: python scripts/11_aidev_comments.py
Cikti: aidev_comments_small.parquet (yuklenecek dosya)"""
import glob, os
import duckdb, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AIDEV = os.path.join(ROOT, 'data', 'aidev')
con = duckdb.connect()
prs = pd.read_parquet(os.path.join(ROOT, 'data', 'processed', 'aidev_prs.parquet'), columns=['id', 'author'])
ids = set(prs.id); author = dict(zip(prs.id, prs.author.astype(str).str.lower()))
CAND = {'pr': ['pr_id', 'pull_request_id'], 'user': ['user', 'user_login', 'author', 'login'],
        'utype': ['user_type', 'author_type', 'type'], 'body': ['body', 'comment', 'text'],
        'at': ['created_at', 'submitted_at', 'updated_at']}
parts = []
for name in ['pr_review_comments', 'pr_comments', 'pr_reviews']:
    m = [p for p in glob.glob(os.path.join(AIDEV, '**', name + '*.parquet'), recursive=True) if os.path.basename(p).startswith(name)]
    m = [p for p in m if not (name == 'pr_reviews' and 'comments' in os.path.basename(p))]
    if not m: print('YOK:', name); continue
    cols = con.execute(f"DESCRIBE SELECT * FROM '{m[0]}'").df().column_name.tolist()
    print(f'\n== {name}: {cols}')
    pick = {k: next((c for c in v if c in cols), None) for k, v in CAND.items()}
    if not pick['body']: print('  body bulunamadi, atlandi'); continue
    if not pick['pr'] and 'pull_request_review_id' in cols:
        # satir yorumlarinda pr_id yok: inceleme kimligi uzerinden pr_reviews tablosuyla eslenir
        rv = [p for p in glob.glob(os.path.join(AIDEV, '**', 'pr_reviews*.parquet'), recursive=True) if 'comments' not in os.path.basename(p)][0]
        sel = ', '.join(f'c."{c}" AS {k}' for k, c in pick.items() if c and k != 'pr')
        df = con.execute(f"SELECT r.pr_id AS pr, {sel} FROM '{m[0]}' c JOIN (SELECT DISTINCT pull_request_review_id, pr_id FROM '{rv}') r USING (pull_request_review_id)").df()
        print('  pr_id, pull_request_review_id uzerinden eslendi')
    elif not pick['pr']: print('  pr_id bulunamadi, atlandi'); continue
    else:
        sel = ', '.join(f'"{c}" AS {k}' for k, c in pick.items() if c)
        df = con.execute(f"SELECT {sel} FROM '{m[0]}'").df()
    for k in CAND:
        if k not in df: df[k] = None
    df = df[df.pr.isin(ids) & df.body.notna()]
    df = df[df.body.astype(str).str.strip().ne('')]
    u = df.user.astype(str).str.lower()
    bot = u.str.endswith('[bot]') | df.utype.astype(str).str.lower().eq('bot')
    self_ = u.eq(df.pr.map(author))
    print(f'  satir {len(df)}, bot {int(bot.sum())}, yazarin kendi yorumu {int(self_.sum())}')
    df = df[~bot & ~self_]
    df['source'] = name; df['body'] = df.body.astype(str).str.slice(0, 400)
    parts.append(df[['pr', 'source', 'user', 'at', 'body']])
out = pd.concat(parts, ignore_index=True)
out['at'] = out['at'].astype(str)
out.to_parquet(os.path.join(ROOT, 'aidev_comments_small.parquet'), compression='zstd', index=False)
print(f'\nToplam insan yorumu: {len(out)}, PR: {out.pr.nunique()}, dosya: {os.path.getsize(os.path.join(ROOT, "aidev_comments_small.parquet"))/1e6:.1f} MB')

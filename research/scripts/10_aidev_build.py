"""AIDev veri setinden analiz tablosu uretir (P0/P1/P2, hedef, ozellikler, kanit alanlari).

Sutun eslemesi 2 Aralik 2026'da AIDev'in gercek semasiyla (--schema) dogrulandi.
pr_task_type tablosu veri setinde yok; gorev tipi basliktan sezgisel olarak cikarilir.

Kurulum:
  pip install duckdb pandas pyarrow huggingface_hub
  huggingface-cli download hao-li/AIDev --repo-type dataset --local-dir data/aidev
Kullanim:
  python scripts/10_aidev_build.py --schema
  python scripts/10_aidev_build.py
Cikti: data/processed/aidev_prs.parquet, data/processed/aidev_sentences.parquet, results/aidev_filter_flow.csv
"""
import argparse, glob, os, re, sys
import duckdb, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from kalibre_text import clean_body, split_sentences, label_sentence, BEHAVIORS, task_type

AIDEV = os.path.join(ROOT, 'data', 'aidev')
# Tablo -> dosya deseni ve kullanilan sutunlar (veri kartina gore; --schema ile dogrulayin)
TABLES = {
    'pr': 'pull_request*.parquet', 'reviews': 'pr_reviews*.parquet', 'timeline': 'pr_timeline*.parquet',
    'details': 'pr_commit_details*.parquet', 'repo': 'repository*.parquet', 'task': 'pr_task_type*.parquet',
}
COLS = {
    'pr': dict(id='id', title='title', body='body', agent='agent', user='user', created='created_at',
               closed='closed_at', merged='merged_at', repo_id='repo_id', url='html_url', state='state'),
    'reviews': dict(pr_id='pr_id', user='user', user_type='user_type', state='state', at='submitted_at'),
    'timeline': dict(pr_id='pr_id', event='event', actor='actor', at='created_at'),
    'details': dict(pr_id='pr_id', filename='filename', additions='additions', deletions='deletions'),
    'repo': dict(id='id', full_name='full_name', stars='stars', language='language'),
    'task': dict(id='id', type='type'),
}
TEST_FILE = re.compile(r'(?:^|/)(?:tests?|spec|__tests__)/|(?:_test|\.test|\.spec|_spec)\.[a-z]+$|(?:^|/)test_[^/]+\.py$', re.I)

def path(t):
    m = glob.glob(os.path.join(AIDEV, '**', TABLES[t]), recursive=True)
    if not m: raise FileNotFoundError(f'{TABLES[t]} bulunamadi: {AIDEV}')
    return m[0]

def schema():
    con = duckdb.connect()
    for t in TABLES:
        try:
            print(f'\n== {t}: {path(t)}'); print(con.execute(f"DESCRIBE SELECT * FROM '{path(t)}'").df()[['column_name', 'column_type']].to_string())
        except FileNotFoundError as e:
            print(e)

def build():
    con = duckdb.connect()
    c = COLS
    pr = con.execute(f"""SELECT {c['pr']['id']} id, {c['pr']['title']} title, {c['pr']['body']} body, {c['pr']['agent']} agent,
        {c['pr']['user']} author, {c['pr']['created']} created_at, {c['pr']['closed']} closed_at, {c['pr']['merged']} merged_at,
        {c['pr']['repo_id']} repo_id, {c['pr']['url']} url FROM '{path('pr')}' WHERE {c['pr']['closed']} IS NOT NULL""").df()
    n_open = con.execute(f"SELECT count(*) FROM '{path('pr')}' WHERE {c['pr']['closed']} IS NULL").fetchone()[0]
    repo = con.execute(f"SELECT {c['repo']['id']} repo_id, {c['repo']['full_name']} repo, {c['repo']['stars']} stars, {c['repo']['language']} language FROM '{path('repo')}'").df()
    pr = pr.merge(repo, on='repo_id', how='left')
    # Birlestiren / kapatan hesap: zaman cizelgesindeki 'merged' ve 'closed' olaylari
    tl = con.execute(f"SELECT {c['timeline']['pr_id']} id, {c['timeline']['event']} event, {c['timeline']['actor']} actor, {c['timeline']['at']} event_at FROM '{path('timeline')}'").df()
    closer = (tl[tl.event.isin(['merged', 'closed'])].sort_values('event_at').groupby('id').last()[['actor']].rename(columns={'actor': 'closed_by'}))
    pr = pr.merge(closer, left_on='id', right_index=True, how='left')
    auto = set(tl.loc[tl.event.str.contains('auto_merge', na=False), 'id'])
    edited = set(tl.loc[tl.event.isin(['edited']), 'id'])  # olay yoksa bos kalir; sinirlilik olarak raporlayin
    rv = con.execute(f"SELECT {c['reviews']['pr_id']} id, {c['reviews']['user_type']} user_type, {c['reviews']['state']} state FROM '{path('reviews')}'").df()
    human_rv = rv[~rv.user_type.astype(str).str.lower().eq('bot')]
    g = human_rv.groupby('id')
    pr['n_reviews'] = pr.id.map(g.size()).fillna(0).astype(int)
    pr['approved'] = pr.id.isin(human_rv.loc[human_rv.state.str.upper().eq('APPROVED'), 'id'])
    pr['changes_requested'] = pr.id.isin(human_rv.loc[human_rv.state.str.upper().eq('CHANGES_REQUESTED'), 'id'])
    det = con.execute(f"SELECT {c['details']['pr_id']} id, {c['details']['filename']} filename, {c['details']['additions']} n_add, {c['details']['deletions']} n_del FROM '{path('details')}'").df()
    det['is_test'] = det.filename.astype(str).str.contains(TEST_FILE)
    dg = det.groupby('id')
    pr['files_changed'] = pr.id.map(dg.filename.nunique()).fillna(0)
    pr['lines_changed'] = pr.id.map(dg['n_add'].sum() + dg['n_del'].sum()).fillna(0)
    pr['test_files_changed'] = pr.id.map(dg.is_test.sum()).fillna(0)
    try:
        task = con.execute(f"SELECT {c['task']['id']} id, {c['task']['type']} task_type FROM '{path('task')}'").df()
        pr = pr.merge(task, on='id', how='left')
    except Exception:
        pr['task_type'] = pr.title.map(task_type)
    pr['merged'] = pr.merged_at.notna()
    owner = pr.repo.astype(str).str.split('/').str[0].str.lower()
    pr['closer_is_bot'] = pr.closed_by.astype(str).str.lower().str.endswith('[bot]')
    pr['self_closed'] = pr.closed_by.astype(str).str.lower().eq(pr.author.astype(str).str.lower()) | pr.closed_by.astype(str).str.lower().eq(owner)
    pr['auto_merge'] = pr.id.isin(auto)
    pr['body_edited'] = pr.id.isin(edited)
    pr['P0'] = True
    pr['P1'] = pr.closed_by.notna() & ~pr.closer_is_bot & ~pr.self_closed & ~pr.auto_merge
    pr['P2'] = pr.P1 & (pr.n_reviews > 0)
    sents, feats = [], []
    for r in pr.itertuples():
        cb = clean_body(r.body if isinstance(r.body, str) else '', r.agent); ss = split_sentences(cb)
        cnt = {b: 0 for b in BEHAVIORS}
        for i, s in enumerate(ss):
            lab = label_sentence(s)
            for b in lab: cnt[b] += 1
            sents.append({'id': r.id, 'i': i, 'sentence': s, **{b: b in lab for b in BEHAVIORS}})
        feats.append({'id': r.id, 'words': len(cb.split()), 'n_sentences': len(ss),
                      'checklist_items': len(re.findall(r'^\s*[-*]\s+\[[ xX]\]', cb, re.M)), 'headings': len(re.findall(r'^#{1,6}\s', cb, re.M)),
                      **{f'n_{b}': cnt[b] for b in BEHAVIORS}, **{f'has_{b}': cnt[b] > 0 for b in BEHAVIORS}})
    pr = pr.merge(pd.DataFrame(feats), on='id')
    pr['owner_authored'] = pr.self_closed
    pr['reviewed'] = pr.n_reviews > 0
    pr['ci'] = 'none'          # AIDev CI durumu icermez; CI kaniti icin ayrica GitHub API gerekir
    pr['comments'] = pr.id.map(tl[tl.event.eq('commented')].groupby('id').size()).fillna(0).astype(int)
    pr['hours_to_close'] = (pd.to_datetime(pr.closed_at) - pd.to_datetime(pr.created_at)).dt.total_seconds() / 3600
    out = os.path.join(ROOT, 'data', 'processed'); os.makedirs(out, exist_ok=True)
    pr.drop(columns=['body']).to_parquet(os.path.join(out, 'aidev_prs.parquet'), index=False)
    pd.DataFrame(sents).to_parquet(os.path.join(out, 'aidev_sentences.parquet'), index=False)
    flow = [{'adim': 'Acik kalan (sansurlendi)', 'PR': n_open}]
    for name, m in [('P0', pr.P0), ('P1', pr.P1), ('P2', pr.P2)]:
        d = pr[m]; flow.append({'adim': name, 'PR': len(d), 'depo': d.repo.nunique(), 'birlestirme_orani': round(d.merged.mean(), 3)})
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    pd.DataFrame(flow).to_csv(os.path.join(ROOT, 'results', 'aidev_filter_flow.csv'), index=False)
    print(pd.DataFrame(flow).to_string())

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--schema', action='store_true'); a = ap.parse_args()
    schema() if a.schema else build()

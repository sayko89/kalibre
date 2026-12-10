"""AS3 kanit (v3): test dosyalari + eklenen assert'ler, kaynak dosyalara gomulu test isaretleri ve bos PR bilgisi.
Test dosyasi kurallari Haque vd. (MSR 2026) temel alinarak genisletildi: 'Tests'/'Specs' soneki, .slt dosyalari,
test klasorlerindeki YAML/JSON test verileri. Gomulu testler: Rust #[test]/mod tests, Zig test "..", Go func Test..
Cikti: aidev_oracles_small.parquet (yuklenecek dosya)"""
import glob, os, re, warnings
import duckdb, pandas as pd
warnings.filterwarnings('ignore')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, 'data', 'aidev')
p = glob.glob(os.path.join(A, '**', 'pr_commit_details*.parquet'), recursive=True)[0]
pc = [x for x in glob.glob(os.path.join(A, '**', 'pr_commits*.parquet'), recursive=True) if 'details' not in os.path.basename(x)]
TEST_NAME = r"(^|/)(test|tests|testing|cypress|spec|specs|__tests__|e2e|testdata)(/|$)"
TEST_TOKEN = r"(^|[\\/_.\-])(test|spec)s?([\\/_.\-]|$)"
TEST_SUFFIX = r"(Test|Tests|Spec|Specs)(\.|/|$)"
SLT = r"\.slt$"
NON_CODE = r"\.(csv|doc|md|mk|rtf|txt)$"
IS_TEST = f"((regexp_matches(lower(filename), '{TEST_NAME}') OR regexp_matches(lower(filename), '{TEST_TOKEN}') OR regexp_matches(filename, '{TEST_SUFFIX}') OR regexp_matches(lower(filename), '{SLT}')) AND NOT regexp_matches(lower(filename), '{NON_CODE}') AND NOT regexp_matches(lower(filename), '(^|/)\\.github/'))"
INLINE = r"(?m)^\+\s*(#\[(cfg\()?test\)?\]|mod tests\b|test \"|func Test[A-Z_]|@Test\b|def test_|TEST(_F)?\()"
ASSERT = re.compile(r"\bassert\w*\s*[\(\s!]|\bassert\.\w+\s*\(|^\+-{4}\s*$|\bexpect\s*\(|\.to(Be|Equal|Have|Throw|Match|Contain)\w*\s*\(|\bshould\.|\bEXPECT_\w+|\bASSERT_\w+|\brequire\.\w+\(|\bassertThat\s*\(|\bself\.assert\w+\(|\bpytest\.raises\b|\bt\.(Error|Fatal|Fail)\w*\(|\bcheck\.\w+\(|\btry testing\.expect|\boutput:|\bexpected", re.I)
def added_asserts(patch):
    return sum(1 for line in str(patch).splitlines() if line.startswith('+') and not line.startswith('+++') and ASSERT.search(line))
con = duckdb.connect()
# 1) test dosyasi yamalari ve assert'ler (parca parca)
res = con.execute(f"SELECT pr_id, filename, patch FROM '{p}' WHERE {IS_TEST} AND patch IS NOT NULL")
parts = []
while True:
    ch = res.fetch_df_chunk(20)
    if ch is None or len(ch) == 0: break
    ch['added_asserts'] = ch.patch.map(added_asserts)
    parts.append(ch[['pr_id', 'filename', 'added_asserts']])
    print('  test yamasi:', sum(len(x) for x in parts), end='\r')
df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=['pr_id', 'filename', 'added_asserts'])
g = df.groupby('pr_id').agg(test_patches=('filename', 'size'), added_asserts=('added_asserts', 'sum'))
print('\ntest dosyasi yamasi:', len(df), 'PR:', len(g))
# 2) test olmayan dosyalara eklenen gomulu testler (DuckDB icinde aranir)
inl = con.execute(f"SELECT pr_id, count(*) AS inline_test_files FROM '{p}' WHERE NOT {IS_TEST} AND patch IS NOT NULL AND regexp_matches(patch, '{INLINE}') GROUP BY pr_id").df().set_index('pr_id')
print('gomulu test eklenen PR:', len(inl))
# 3) dosya ve commit sayilari (bos PR ile eksik veriyi ayirmak icin)
nf = con.execute(f"SELECT pr_id, count(DISTINCT filename) AS n_files_details, count(DISTINCT sha) AS n_commits_details FROM '{p}' GROUP BY pr_id").df().set_index('pr_id')
out = nf.join(g, how='outer').join(inl, how='outer')
if pc:
    cols = con.execute(f"DESCRIBE SELECT * FROM '{pc[0]}'").df().column_name.tolist()
    if 'pr_id' in cols:
        ncm = con.execute(f"SELECT pr_id, count(*) AS n_commits FROM '{pc[0]}' GROUP BY pr_id").df().set_index('pr_id')
        out = out.join(ncm, how='outer'); print('pr_commits:', len(ncm), 'PR')
    else: print('pr_commits sutunlari:', cols)
out = out.reset_index().rename(columns={'pr_id': 'id', 'index': 'id'})
out.to_parquet(os.path.join(ROOT, 'aidev_oracles_small.parquet'), compression='zstd', index=False)
print('kayit:', len(out), ' dosya MB:', round(os.path.getsize(os.path.join(ROOT, 'aidev_oracles_small.parquet')) / 1e6, 1))

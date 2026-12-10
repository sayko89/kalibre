"""Beyan cikarimi (AS3): PR aciklamasindaki test beyanlarini cumle duzeyinde bulur; kanitla karsilastirma ayri yapilir.
Girdi: data/processed/aidev_sentences.parquet   Cikti: aidev_claims_small.parquet (yuklenecek dosya)
Beyan turleri:
  test_added  : ajan test ekledigini/yazdigini soyluyor ("added unit tests", "new tests for X")
  test_pass   : ajan testlerin gectigini soyluyor ("all tests pass", "42 passed")
  untested    : ajan test etmedigini/dogrulamadigini soyluyor (sozluk; altin standarda gore kappa 0,70)
Sablon kontrol listesi satirlari ("[x] Tests added") ayri sayilir: kutu isaretlemek de bir beyandir ama sablondan gelir."""
import os, re, warnings, pandas as pd
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = pd.read_parquet(os.path.join(ROOT, 'data', 'processed', 'aidev_sentences.parquet'), columns=['id', 'sentence', 'untested'])
NEG = re.compile(r"\b(no|not|without|never|skip(ped)?|missing|lack)\b|n't\b", re.I)
NEG_PASS = re.compile(r"\b(no|not|never|fail(s|ed|ing)?)\b|n't\b", re.I)
TOOL = r"(?!\s*(runner|config|fixtures?|framework|harness|infra|helpers?|utils?|data|environment|setup|command|script))"
ADDED = re.compile(r"\b(add(ed|s|ing)?|wr[io]te|written|writ(e|ing)|creat(ed|es|ing)|introduc(ed|es|ing)|includ(ed|es|ing)|extend(ed|s)?|new|expand(ed|s)?)\b[^.;]{0,40}\btests?\b" + TOOL + r"|\btests?\b[^.;]{0,25}\b(were|was|have been|are)\s+(added|written|created|included)\b|\btest coverage (added|for)\b", re.I)
PASS = re.compile(r"\b(all|the|existing|full|unit|integration)?\s*(tests?|test suite|specs?)\s+(still\s+)?(pass(es|ed|ing)?|succeed(s|ed)?|green)\b|\b\d+\s+(tests?\s+)?passed\b|\bpass(es|ed)? (all|locally)\b", re.I)
# testlerden SOZ EDEN ama test eklemeyen cumleler (belge, rehber, talimat, CI tetikleme) beyan sayilmaz
DOCCTX = re.compile(r"\b(documentation|docs?|guide|section|instructions?|readme|principles|guidelines?|comments?|template|workflows?|ci|pipeline|badge|retest(ed)?|test (step|job|jobs|gate|stage|matrix|workflow|issues?|runner|command)|checklist|dockerignore)\b", re.I)
# gelecek/eksik is: "TODO", "before merge", "should/need to add tests" beyan degildir (v3)
FUTURE = re.compile(r"\b(todo|to do|before merg(e|ing)|follow[- ]?up|should (add|write)|need(s)? to (add|write)|will (add|write)|plan(ned)? to)\b", re.I)
BOX = re.compile(r'^\s*(?:[-*]\s*)?\[\s*[xX]\s*\]')
s = S.sentence.astype(str)
box = s.str.match(BOX)
neg = s.str.contains(NEG)
S['test_added'] = s.str.contains(ADDED) & ~neg & ~box & ~s.str.contains(DOCCTX) & ~s.str.contains(FUTURE) & ~s.str.match(r'^\s*(?:[-*]\s*)?\[\s*\]') & ~s.str.strip().str.endswith('?')
S['test_pass'] = s.str.contains(PASS) & ~s.str.contains(NEG_PASS) & ~box
S['box_tests'] = box & s.str.contains(r'\btests?\b', case=False) & ~s.str.contains(r'\bN/?A\b|not applicable', case=False)
g = S.groupby('id').agg(claim_test_added=('test_added', 'any'), claim_test_pass=('test_pass', 'any'),
                        claim_box_tests=('box_tests', 'any'), claim_untested=('untested', 'any'))
ex = S[S.test_added].groupby('id').sentence.first().str.slice(0, 200).rename('ornek_test_added')
g = g.join(ex).reset_index()
g.to_parquet(os.path.join(ROOT, 'aidev_claims_small.parquet'), compression='zstd', index=False)
print(g[['claim_test_added', 'claim_test_pass', 'claim_box_tests', 'claim_untested']].mean().round(3).to_string())
print('PR:', len(g), ' dosya MB:', round(os.path.getsize(os.path.join(ROOT, 'aidev_claims_small.parquet')) / 1e6, 1))

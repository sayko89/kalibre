"""Kalibre çekirdeği (Python). ../app/kalibre.js ile aynı kurallar ve aynı sınıflandırıcı (app/model.json).
Sınıflandırıcı yalnızca kural tabanlı dedektörün işaretlediği cümlelerle eğitildiği için yalnızca o
cümlelere ikinci aşama filtre olarak uygulanır."""
import json, math, os, re, urllib.parse
from collections import Counter

I = re.I
RX = {
    'NEG': re.compile(r"\b(no|not|without|never|skip(ped)?|missing|lack)\b|n't\b", I),
    'NEG_PASS': re.compile(r"\b(no|not|never|fail(s|ed|ing)?)\b|n't\b", I),
    # Kısmi ya da tamamlanmamış sonuç "testler geçti" sayılmaz (PRTruth'un claims.ts kurallarından uyarlandı, MIT)
    'PARTIAL_PASS': re.compile(r"\b(partial(ly)?|mostly|except|flaky|unstable|skip(s|ped|ping)?|pending|queued|cancel(s|led|ing)?|blocked|timed?\s+out|in\s+progress|inconclusive)\b|\b(some|most|many)\s+(tests?|checks?|specs?)\b", I),
    'ADDED': re.compile(r"\b(add(ed|s|ing)?|wr[io]te|written|writ(e|ing)|creat(ed|es|ing)|introduc(ed|es|ing)|includ(ed|es|ing)|extend(ed|s)?|new|expand(ed|s)?)\b[^.;]{0,40}\btests?\b(?!\s*(runner|config|fixtures?|framework|harness|infra|helpers?|utils?|data|environment|setup|command|script))|\btests?\b[^.;]{0,25}\b(were|was|have been|are)\s+(added|written|created|included)\b|\btest coverage (added|for)\b", I),
    'PASS': re.compile(r"\b(all|the|existing|full|unit|integration)?\s*(tests?|test suite|specs?)\s+(still\s+)?(pass(es|ed|ing)?|succeed(s|ed)?|green)\b|\b\d+\s+(tests?\s+)?passed\b|\bpass(es|ed)? (all|locally)\b", I),
    'DOCCTX': re.compile(r"\b(documentation|docs?|guide|section|instructions?|readme|principles|guidelines?|comments?|template|workflows?|ci|pipeline|badge|retest(ed)?|test (step|job|jobs|gate|stage|matrix|workflow|issues?|runner|command)|testing (commands?|instructions?)|guidance|presubmit|postsubmit|checklist|dockerignore)\b", I),
    # "test" bir nesnenin niteleyicisi (test panosu, test oturumu ...) ya da mevcut testlere atıf: test ekleme beyanı değil
    'MODIFIER': re.compile(r"\btest(ing)?\s+(artifacts?|boards?|sessions?|commands?|failures?|generation|environments?|env|servers?|accounts?|users?|mode|outputs?|logs?|reports?|pages?|dashboards?|projects?|instances?|domains?|networks?|net|keys?|credentials?|tokens?|emails?|databases?|db|ids?|identifiers?|metadata|attributes?)\b", I),
    'SCOPE': re.compile(r"\b(scope|dependenc(y|ies)|deps?) for (unit |integration )?tests?\b", I),
    # sürüm / birleştirme PR'larındaki commit listesi satırı: "chore: add unit tests (#450)"
    'COMMITLINE': re.compile(r"^(KOD\s*[-:]\s*)?(chore|feat|fix|test|tests|refactor|ci|build|docs|perf)(\([^)]*\))?!?:.*\(#\d+\)\s*$", I),
    'ADDVERB': re.compile(r"\b(add(ed|s|ing)?|wr[io]te|written|writ(e|ing)|creat(ed|es|ing)|introduc(ed|es|ing)|new|extend(ed|s)?|expand(ed|s)?)\b", I),
    'EXISTING': re.compile(r"\b(included in|covered by|part of|in) (the )?(existing|current) (tests?|test suite|test cases?)\b", I),
    'FUTURE': re.compile(r"\b(todo|to do|before merg(e|ing)|follow[- ]?up|should (add|write)|need(s)? to (add|write)|will (add|write)|plan(ned)? to)\b", I),
    'BOX': re.compile(r"^\s*(?:[-*]\s*)?\[\s*[xX]\s*\]"),
    'OPENBOX': re.compile(r"^\s*(?:[-*]\s*)?\[\s*\]"),
    'UNTESTED': re.compile(r"\b(not (been |yet )?(tested|verified|run)|untested|unverified|no tests? (were |was )?(added|run|written)|(could ?n[o']t|can ?n[o']t|unable to|did not|didn't|was not able to) (run|test|verify|execute|reproduce)|without (running|testing)|only (tested|verified) (against|with|on|locally))\b", I),
}
F_NAME = re.compile(r"(^|/)(test|tests|testing|cypress|spec|specs|__tests__|e2e|testdata|testcases|test-cases|test_cases|golden|goldens|__snapshots__)(/|$)")
F_TOKEN = re.compile(r"(^|[\\/_.\-])(test|spec)s?([\\/_.\-]|$)")
F_SUFFIX = re.compile(r"(Test|Tests|Spec|Specs)(\.|/|$)")
F_SLT = re.compile(r"\.slt$"); F_NONCODE = re.compile(r"\.(csv|doc|md|mk|rtf|txt)$"); F_GH = re.compile(r"(^|/)\.github/")
F_EXTRA = re.compile(r"\.e2e\.[cm]?[jt]sx?$|\.feature$|\.verified\.\w+$|\.snap$"); F_DOCTEST = re.compile(r"(^|/)(test|tests|spec|specs|__tests__)/.*\.mdx?$")
# Hunk başlığında / bağlamında satır içi test bloğu (Rust mod tests, Zig/Mochi test "...", Go TestX, Julia @testset ...)
INLINE_CTX = re.compile(r"#\[(cfg\()?test\)?\]|\bmod tests?\b|(^|\s)test \"[^\"]*\"\s*\{|\bfn test_\w*|@testset\b|\bdef test_\w*|\bfunc Test[A-Z_]\w*|@Test\b")
INLINE = re.compile(r"^\s*(#\[(cfg\()?test\)?\]|mod tests\b|test \"|func Test[A-Z_]|@Test\b|def test_|TEST(_F)?\()")
ASSERT = re.compile(r"\bassert\w*\s*[\(\s!]|\bassert\.\w+\s*\(|^-{4}\s*$|\bexpect\s*\(|\.to(Be|Equal|Have|Throw|Match|Contain)\w*\s*\(|\bshould\.|\bEXPECT_\w+|\bASSERT_\w+|\brequire\.\w+\(|\bassertThat\s*\(|\bself\.assert\w+\(|\bpytest\.raises\b|\bt\.(Error|Fatal|Fail)\w*\(|\bcheck\.\w+\(|\btry testing\.expect|\boutput:|\bexpected", I)

_MODEL = None
def load_model(path=None):
    global _MODEL
    if _MODEL is None:
        path = path or os.environ.get('KALIBRE_MODEL')
        if path:
            with open(path, encoding='utf-8') as f: _MODEL = json.load(f)
        else:
            from importlib.resources import files
            _MODEL = json.loads(files(__package__).joinpath('model.json').read_text(encoding='utf-8'))
    return _MODEL

# "Next steps", "TODO" gibi başlıkların altındakiler yapılmış iş değil, yapılacak iş (PRTruth'un bölüm temelli okumasından esinlenildi)
PLAN_HEAD = re.compile(r"\b(next steps?|todos?|to-?do|future (work|improvements?|steps?|enhancements?)|follow[- ]?ups?|remaining (work|tasks?|items?)|out of scope|roadmap|not (yet )?(done|implemented|included))\b", I)
HEAD_LINE = re.compile(r"^\s*(?:#{1,6}\s+(.+?)|(?:\*\*|__)(.+?)(?:\*\*|__)\s*:?)\s*$")

def _drop_plan_sections(b):
    out, skip = [], False
    for line in b.split('\n'):
        m = HEAD_LINE.match(line)
        if m:
            skip = bool(PLAN_HEAD.search(m.group(1) or m.group(2) or ''))
            if skip: continue
        if not skip: out.append(line)
    return '\n'.join(out)

def clean_body(b):
    b = re.sub(r"\r\n?", '\n', b or '')
    for p in [r"<!--[\s\S]*?-->", r"(?i)<details>[\s\S]*?</details>", r"```[\s\S]*?```", r"(?i)Generated by CodeRabbit[\s\S]*$"]:
        b = re.sub(p, ' ', b)
    b = _drop_plan_sections(b)
    for p in [r"(?im)^.*Generated (with|by) \[?Claude Code.*$", r"(?im)^.*claude\.ai/code/(session|project).*$", r"(?im)^.*Link to Devin (run|session).*$",
              r"(?im)^.*app\.devin\.ai.*$", r"(?im)^.*cursor\.com/agents.*$", r"(?im)^\s*-?\s*Fixes #\d+.*$", r"(?im)^\s*https?://\S+\s*$"]:
        b = re.sub(p, ' ', b)
    b = re.sub(r"<[^>\n]+>", ' ', b); b = re.sub(r"!\[[^\]]*\]\([^)]*\)", ' ', b); b = re.sub(r"(?m)^[ \t]*>.*$", ' ', b)  # alıntı (">") satırları görev ya da issue metnidir, ajanın beyanı değil
    b = re.sub(r"`[^`\n]*`", ' KOD ', b); b = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", b)
    b = b.replace('**', '').replace('__', ''); b = re.sub(r"[ \t]+", ' ', b)
    return b.strip()

def split_sentences(text):
    out = []
    for line in text.split('\n'):
        line = re.sub(r"^[ \-*#\t]+|[ \-*#\t]+$", '', line)
        if not line or re.fullmatch(r"[-=|:]+", line): continue
        if len(line.split()) <= 3 and not re.search(r"[.!?:;]", line): continue
        out += [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"(])', line) if len(s.strip()) > 3]
    return out

def _words(t):
    toks = re.findall(r"[^\W]{2,}", t.lower()); return toks + [a + ' ' + b for a, b in zip(toks, toks[1:])]
def _chars(t):
    out = []
    for w in t.lower().split():
        w = ' ' + w + ' '
        for n in range(3, 6): out += [w[i:i + n] for i in range(len(w) - n + 1)]
    return out
def _block(tokens, table):
    cnt = Counter(t for t in tokens if t in table)
    vals = [((1 + math.log(k)) * table[t][0], table[t][1], t) for t, k in cnt.items()]
    nrm = math.sqrt(sum(v * v for v, _, _ in vals)) or 1
    contrib = [(t, v / nrm * w) for v, w, t in vals]
    return sum(c for _, c in contrib), contrib

def classify(s, model=None):
    m = model or load_model()
    a, ca = _block(_words(s), m['word']); b, _ = _block(_chars(s), m['char'])
    p = 1 / (1 + math.exp(-(m['intercept'] + a + b)))
    top = sorted(ca, key=lambda x: -abs(x[1]))[:4]
    return p, [t for t, _ in top]

def _only_modifier(s):
    """Cümledeki bütün test kelimeleri bir nesneyi niteliyorsa (test panosu, test oturumu) True."""
    words = list(re.finditer(r"\btest(s|ing)?\b", s, I))
    return bool(words) and all(RX['MODIFIER'].match(s, w.start()) for w in words)

def analyse_sentence(s, model=None):
    r = {'cumle': s, 'kural_beyan': False, 'beyan': False, 'olasilik': None, 'elenme_nedeni': None,
         'test_etmedim': bool(RX['UNTESTED'].search(s)), 'testler_gecti': False}
    box = bool(RX['BOX'].search(s))
    r['testler_gecti'] = bool(RX['PASS'].search(s)) and not RX['NEG_PASS'].search(s) and not RX['PARTIAL_PASS'].search(s) and not box
    if RX['ADDED'].search(s):
        if box: r['elenme_nedeni'] = 'şablon kutusu'
        elif RX['OPENBOX'].search(s): r['elenme_nedeni'] = 'işaretlenmemiş kutu'
        elif RX['NEG'].search(s): r['elenme_nedeni'] = 'olumsuz ifade'
        elif RX['FUTURE'].search(s): r['elenme_nedeni'] = 'gelecek / yapılacak iş'
        elif RX['DOCCTX'].search(s): r['elenme_nedeni'] = 'doküman / CI bağlamı'
        elif RX['EXISTING'].search(s): r['elenme_nedeni'] = 'mevcut testlere atıf'
        elif RX['PASS'].search(s) and not RX['ADDVERB'].search(s): r['elenme_nedeni'] = 'testlerin geçtiği beyanı (ekleme değil)'
        elif RX['SCOPE'].search(s): r['elenme_nedeni'] = 'test kapsamlı bağımlılık / yapılandırma'
        elif RX['COMMITLINE'].search(s.strip()): r['elenme_nedeni'] = 'commit listesi satırı'
        elif _only_modifier(s): r['elenme_nedeni'] = '"test" niteleyici olarak kullanılmış'
        elif s.strip().endswith('?'): r['elenme_nedeni'] = 'soru'
        else:
            r['kural_beyan'] = True
            p, top = classify(s, model); r['olasilik'] = round(p, 3); r['beyan'] = p >= 0.5; r['model_kelimeleri'] = top
    return r

def file_kind(path):
    low = path.lower()
    if F_GH.search(low): return None
    if F_EXTRA.search(low): return 'test'
    if F_DOCTEST.search(low): return 'senaryo'
    if (F_NAME.search(low) or F_TOKEN.search(low) or F_SUFFIX.search(path) or F_SLT.search(low)) and not F_NONCODE.search(low): return 'test'
    return None

def parse_evidence(text):
    text = (text or '').replace('\r', ''); files = {}
    if re.search(r"(?m)^diff --git ", text) or re.search(r"(?m)^\+\+\+ ", text):
        cur = None; hunk_ctx = False; hunk_add = False
        def close():
            if cur is not None and hunk_ctx and hunk_add: cur['inline_ctx'] = True
        for line in text.split('\n'):
            m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
            if m:
                close(); cur = files.setdefault(m[2], {'path': m[2], 'added': [], 'patch': True}); hunk_ctx = hunk_add = False; continue
            m = re.match(r"^\+\+\+ (?:b/)?(.+)$", line)
            if m:
                if m[1] != '/dev/null': close(); cur = files.setdefault(m[1], {'path': m[1], 'added': [], 'patch': True}); hunk_ctx = hunk_add = False
                continue
            if cur is None: continue
            if line.startswith('@@'):
                close(); hunk_add = False; hunk_ctx = bool(INLINE_CTX.search(line.split('@@')[-1])); continue
            if line.startswith('+Subproject commit') or line.startswith(' Subproject commit'): cur['submodule'] = True
            if line.startswith('+') and not line.startswith('+++'):
                cur['added'].append(line[1:]); hunk_add = True
                if INLINE_CTX.search(line[1:]): hunk_ctx = True
            elif line.startswith(' ') and INLINE_CTX.search(line): hunk_ctx = True
        close()
        return 'diff', list(files.values())
    for l in text.split('\n'):
        p = re.sub(r"^[-*]\s+", '', l.strip())
        if p and not re.search(r"\s{2,}", p): files.setdefault(p, {'path': p, 'added': [], 'patch': False})
    return ('list' if files else 'none'), list(files.values())

def analyse_files(fs):
    out = []
    for f in fs:
        kind = file_kind(f['path']); asserts = sum(1 for l in f['added'] if ASSERT.search(l))
        inline = not kind and (any(INLINE.search(l) for l in f['added']) or f.get('inline_ctx', False))
        tur = 'satır içi test' if inline else ('alt modül' if not kind and f.get('submodule') else kind)
        out.append({'dosya': f['path'], 'tur': tur, 'assert': asserts, 'diff_var': f['patch']})
    return out

def verdict(sents, files, mode):
    claims = [s for s in sents if s['beyan']]; untested = [s for s in sents if s['test_etmedim']]; passes = [s for s in sents if s['testler_gecti']]
    tests = [f for f in files if f['tur'] in ('test', 'satır içi test')]; scen = [f for f in files if f['tur'] == 'senaryo']
    wa = [f for f in tests if f['assert'] > 0]; n_assert = sum(f['assert'] for f in wa)
    notes = []
    if untested: notes.append('Açıklama test edilmediğini ya da doğrulanamadığını açıkça belirtiyor.')
    if passes: notes.append('"Testler geçti" beyanı var; CI kaydı olmadan doğrulanamaz.')
    if mode == 'none': lv, t, b = 'kanit_yok', 'Kanıt girilmedi', 'Karşılaştırma için diff ya da dosya listesi verilmedi.'
    elif not files: lv, t, b = 'bos_pr', 'Boş PR', "Diff'te değişen dosya yok; açıklama yapılmamış işi anlatıyor olabilir."
    elif not claims:
        lv = 'beyan_yok'; t = 'Beyan yok, test değişikliği var' if tests else 'Test ekleme beyanı yok'
        b = f"{len(tests)} test dosyası değişmiş ama açıklama bunu söylemiyor." if tests else 'Açıklamada test eklendiğini söyleyen cümle bulunmadı.'
    elif wa: lv, t, b = 'destekleniyor', 'Destekleniyor', f"{len(claims)} test ekleme beyanı, {len(wa)} test dosyasında eklenen {n_assert} doğrulama satırıyla destekleniyor."
    elif tests:
        lv, t = 'zayif_kanit', 'Zayıf kanıt'
        b = f"{len(tests)} test dosyası değişmiş; " + ('diff verilmediği için assert kontrol edilemedi.' if mode == 'list' else "eklenen satırlarda assert bulunamadı.")
    elif scen: lv, t, b = 'zayif_kanit', 'Zayıf kanıt', 'Yalnızca belge biçimli test senaryosu dosyaları değişmiş.'
    elif any(f['tur'] == 'alt modül' for f in files):
        lv, t, b = 'zayif_kanit', 'Doğrulanamadı', 'Test dosyası yok ama bir alt modül (submodule) güncellenmiş; testler alt modülde olabilir, buradan kontrol edilemez.'
    else: lv, t, b = 'olasi_uyumsuzluk', 'Olası uyumsuzluk: kontrol et', f"Açıklama test eklendiğini söylüyor ({len(claims)} cümle) ama {len(files)} değişen dosyanın hiçbiri test dosyası değil ve satır içi test bulunamadı."
    return {'seviye': lv, 'baslik': t, 'aciklama': b, 'notlar': notes,
            'sayilar': {'test_ekleme_beyani': len(claims), 'test_dosyasi': len(tests), 'eklenen_assert': n_assert, 'test_etmedim': len(untested), 'testler_gecti': len(passes)}}

def run(description, evidence, model=None):
    sents = [analyse_sentence(s, model) for s in split_sentences(clean_body(description))]
    mode, fs = parse_evidence(evidence); files = analyse_files(fs)
    return {'sonuc': verdict(sents, files, mode), 'kanit_turu': mode,
            'cumleler': [s for s in sents if s['kural_beyan'] or s['elenme_nedeni'] or s['test_etmedim'] or s['testler_gecti']],
            'dosyalar': files}

FEEDBACK_REPO = os.environ.get('KALIBRE_FEEDBACK_REPO', 'sayko89/kalibre')
BELIRSIZ = (0.4, 0.6)

def feedback_url(cumle, pr_url='', tahmin='', tur=''):
    """Hazır doldurulmuş bir GitHub Issue adresi (yanlış sonuç bildirimi)."""
    q = {'template': 'yanlis-sonuc.yml', 'title': '[Geri bildirim] ' + cumle[:60], 'cumle': cumle[:1500], 'pr': pr_url, 'tahmin': tahmin}
    if tur: q['tur'] = tur
    return f"https://github.com/{FEEDBACK_REPO}/issues/new?" + urllib.parse.urlencode({k: v for k, v in q.items() if v})

def belirsiz(p):
    return p is not None and BELIRSIZ[0] <= p <= BELIRSIZ[1]

def summary_text(r):
    v = r['sonuc']; lines = [f"KALİBRE: {v['baslik']}", v['aciklama']] + [f"- {n}" for n in v['notlar']]
    for s in r['cumleler']:
        tag = 'BEYAN' if s['beyan'] else ('elendi: ' + s['elenme_nedeni'] if s['elenme_nedeni'] else ('model: beyan değil' if s['kural_beyan'] else ''))
        extra = ', '.join(x for x in [tag, 'test etmedim' if s['test_etmedim'] else '', 'testler geçti' if s['testler_gecti'] else ''] if x)
        p = f" (olasılık {s['olasilik']:.2f})" if s['olasilik'] is not None else ''
        lines.append(f"* [{extra}{p}] {s['cumle']}")
    tf = [f for f in r['dosyalar'] if f['tur']]
    if tf: lines.append('Test dosyaları: ' + '; '.join(f"{f['dosya']} ({f['tur']}, {f['assert']} assert)" for f in tf))
    lines.append('Not: Bu bir hüküm değil, inceleme önerisidir. Sınıflandırıcı yalnızca kural tabanlı dedektörün işaretlediği cümlelere uygulanır.')
    pr = r.get('pr_url', '')
    unsure = [s for s in r['cumleler'] if belirsiz(s['olasilik'])]
    for s in unsure:
        lines.append(f"Model bu cümlede emin değil ({s['olasilik']:.2f}); doğrulamak istersen: " + feedback_url(s['cumle'], pr, f"olasılık {s['olasilik']:.2f}"))
    lines.append('Sonuç yanlışsa bildir: ' + feedback_url((r['cumleler'][0]['cumle'] if r['cumleler'] else '(cümle yok)'), pr, 'sonuç: ' + r['sonuc']['seviye']))
    return '\n'.join(lines)

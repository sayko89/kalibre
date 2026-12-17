/* Kalibre çekirdeği: PR açıklamasındaki test beyanlarını bulur, diff'teki kanıtla karşılaştırır.
   Kurallar scripts/12_claims.py, scripts/13_test_oracles.py ve scripts/kalibre_text.py ile aynıdır;
   v4 ekleri (.e2e.*, .feature, test klasöründeki .md) 150 cümlelik denetimden gelir.
   Sınıflandırıcı (model.json) yalnızca kural tabanlı dedektörün işaretlediği cümlelerle eğitildi;
   bu yüzden yalnızca o cümlelere ikinci aşama filtre olarak uygulanır. */
(function (root) {
  const RX = {
    NEG: /\b(no|not|without|never|skip(ped)?|missing|lack)\b|n't\b/i,
    NEG_PASS: /\b(no|not|never|fail(s|ed|ing)?)\b|n't\b/i,
    // Kısmi ya da tamamlanmamış sonuç "testler geçti" sayılmaz (PRTruth claims.ts kurallarından uyarlandı, MIT)
    PARTIAL_PASS: /\b(partial(ly)?|mostly|except|flaky|unstable|skip(s|ped|ping)?|pending|queued|cancel(s|led|ing)?|blocked|timed?\s+out|in\s+progress|inconclusive)\b|\b(some|most|many)\s+(tests?|checks?|specs?)\b/i,
    ADDED: /\b(add(ed|s|ing)?|wr[io]te|written|writ(e|ing)|creat(ed|es|ing)|introduc(ed|es|ing)|includ(ed|es|ing)|extend(ed|s)?|new|expand(ed|s)?)\b[^.;]{0,40}\btests?\b(?!\s*(runner|config|fixtures?|framework|harness|infra|helpers?|utils?|data|environment|setup|command|script))|\btests?\b[^.;]{0,25}\b(were|was|have been|are)\s+(added|written|created|included)\b|\btest coverage (added|for)\b/i,
    PASS: /\b(all|the|existing|full|unit|integration)?\s*(tests?|test suite|specs?)\s+(still\s+)?(pass(es|ed|ing)?|succeed(s|ed)?|green)\b|\b\d+\s+(tests?\s+)?passed\b|\bpass(es|ed)? (all|locally)\b/i,
    DOCCTX: /\b(documentation|docs?|guide|section|instructions?|readme|principles|guidelines?|comments?|template|workflows?|ci|pipeline|badge|retest(ed)?|test (step|job|jobs|gate|stage|matrix|workflow|issues?|runner|command)|testing (commands?|instructions?)|guidance|presubmit|postsubmit|checklist|dockerignore)\b/i,
    // 0.1.2: "test" niteleyici (test panosu, test oturumu ...), mevcut testlere atıf, geçme beyanı, test kapsamlı bağımlılık, commit listesi
    MODIFIER: /\btest(ing)?\s+(artifacts?|boards?|sessions?|commands?|failures?|generation|environments?|env|servers?|accounts?|users?|mode|outputs?|logs?|reports?|pages?|dashboards?|projects?|instances?|domains?|networks?|net|keys?|credentials?|tokens?|emails?|databases?|db|ids?|identifiers?|metadata|attributes?)\b/iy,
    SCOPE: /\b(scope|dependenc(y|ies)|deps?) for (unit |integration )?tests?\b/i,
    COMMITLINE: /^(KOD\s*[-:]\s*)?(chore|feat|fix|test|tests|refactor|ci|build|docs|perf)(\([^)]*\))?!?:.*\(#\d+\)\s*$/i,
    ADDVERB: /\b(add(ed|s|ing)?|wr[io]te|written|writ(e|ing)|creat(ed|es|ing)|introduc(ed|es|ing)|new|extend(ed|s)?|expand(ed|s)?)\b/i,
    EXISTING: /\b(included in|covered by|part of|in) (the )?(existing|current) (tests?|test suite|test cases?)\b/i,
    FUTURE: /\b(todo|to do|before merg(e|ing)|follow[- ]?up|should (add|write)|need(s)? to (add|write)|will (add|write)|plan(ned)? to)\b/i,
    BOX: /^\s*(?:[-*]\s*)?\[\s*[xX]\s*\]/,
    OPENBOX: /^\s*(?:[-*]\s*)?\[\s*\]/,
    UNTESTED: /\b(not (been |yet )?(tested|verified|run)|untested|unverified|no tests? (were |was )?(added|run|written)|(could ?n[o']t|can ?n[o']t|unable to|did not|didn't|was not able to) (run|test|verify|execute|reproduce)|without (running|testing)|only (tested|verified) (against|with|on|locally))\b/i
  };
  const FILE = {
    NAME: /(^|\/)(test|tests|testing|cypress|spec|specs|__tests__|e2e|testdata|testcases|test-cases|test_cases|golden|goldens|__snapshots__)(\/|$)/,
    TOKEN: /(^|[\\\/_.\-])(test|spec)s?([\\\/_.\-]|$)/,
    SUFFIX: /(Test|Tests|Spec|Specs)(\.|\/|$)/,
    SLT: /\.slt$/,
    NON_CODE: /\.(csv|doc|md|mk|rtf|txt)$/,
    GH: /(^|\/)\.github\//,
    EXTRA: /\.e2e\.[cm]?[jt]sx?$|\.feature$|\.verified\.\w+$|\.snap$/,
    DOCTEST: /(^|\/)(test|tests|spec|specs|__tests__)\/.*\.mdx?$/
  };
  const INLINE = /^\s*(#\[(cfg\()?test\)?\]|mod tests\b|test "|func Test[A-Z_]|@Test\b|def test_|TEST(_F)?\()/;
  // Hunk başlığında / bağlamında satır içi test bloğu (Rust mod tests, Zig/Mochi test "...", Go TestX, Julia @testset ...)
  const INLINE_CTX = /#\[(cfg\()?test\)?\]|\bmod tests?\b|(^|\s)test "[^"]*"\s*\{|\bfn test_\w*|@testset\b|\bdef test_\w*|\bfunc Test[A-Z_]\w*|@Test\b/;
  const ASSERT = /\bassert\w*\s*[\(\s!]|\bassert\.\w+\s*\(|^-{4}\s*$|\bexpect\s*\(|\.to(Be|Equal|Have|Throw|Match|Contain)\w*\s*\(|\bshould\.|\bEXPECT_\w+|\bASSERT_\w+|\brequire\.\w+\(|\bassertThat\s*\(|\bself\.assert\w+\(|\bpytest\.raises\b|\bt\.(Error|Fatal|Fail)\w*\(|\bcheck\.\w+\(|\btry testing\.expect|\boutput:|\bexpected/i;

  // "Next steps", "TODO" gibi başlıkların altındakiler yapılmış iş değil (PRTruth'un bölüm temelli okumasından esinlenildi)
  const PLAN_HEAD = /\b(next steps?|todos?|to-?do|future (work|improvements?|steps?|enhancements?)|follow[- ]?ups?|remaining (work|tasks?|items?)|out of scope|roadmap|not (yet )?(done|implemented|included))\b/i;
  const HEAD_LINE = /^\s*(?:#{1,6}\s+(.+?)|(?:\*\*|__)(.+?)(?:\*\*|__)\s*:?)\s*$/;
  function dropPlanSections(b) {
    const out = []; let skip = false;
    for (const line of b.split('\n')) {
      const m = line.match(HEAD_LINE);
      if (m) { skip = PLAN_HEAD.test(m[1] || m[2] || ''); if (skip) continue; }
      if (!skip) out.push(line);
    }
    return out.join('\n');
  }
  function cleanBody(b) {
    b = (b || '').replace(/\r\n?/g, '\n');  // JS'de ^ \r'den sonra da eşleşir; satır sonlarını tekleştir
    const blocks = [/<!--[\s\S]*?-->/g, /<details>[\s\S]*?<\/details>/gi, /```[\s\S]*?```/g, /Generated by CodeRabbit[\s\S]*$/i];
    for (const p of blocks) b = b.replace(p, ' ');
    b = dropPlanSections(b);
    const lines = [/^.*Generated (with|by) \[?Claude Code.*$/gim, /^.*claude\.ai\/code\/(session|project).*$/gim, /^.*Link to Devin (run|session).*$/gim,
      /^.*app\.devin\.ai.*$/gim, /^.*cursor\.com\/agents.*$/gim, /^\s*-?\s*Fixes #\d+.*$/gim, /^\s*https?:\/\/\S+\s*$/gim];
    for (const p of lines) b = b.replace(p, ' ');
    b = b.replace(/<[^>\n]+>/g, ' ').replace(/!\[[^\]]*\]\([^)]*\)/g, ' ').replace(/^[ \t]*>.*$/gm, ' ')  // alıntı satırları görev/issue metnidir, ajanın beyanı değil
      .replace(/`[^`\n]*`/g, ' KOD ').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').split('**').join('').split('__').join('')
      .replace(/[ \t]+/g, ' ');
    return b.trim();
  }
  function splitSentences(text) {
    const out = [];
    for (let line of text.split('\n')) {
      line = line.replace(/^[ \-*#\t]+|[ \-*#\t]+$/g, '');
      if (!line || /^[-=|:]+$/.test(line)) continue;
      if (line.split(/\s+/).length <= 3 && !/[.!?:;]/.test(line)) continue;
      for (const s of line.split(/(?<=[.!?])\s+(?=[A-Z0-9"(])/)) if (s.trim().length > 3) out.push(s.trim());
    }
    return out;
  }
  // Sınıflandırıcı: Python tarafıyla (scripts/22_export_classifier.py) birebir aynı öznitelikler
  function wordsF(t) {
    const toks = t.toLowerCase().match(/[\p{L}\p{N}_]{2,}/gu) || [];
    const out = toks.slice();
    for (let i = 0; i < toks.length - 1; i++) out.push(toks[i] + ' ' + toks[i + 1]);
    return out;
  }
  function charsF(t) {
    const out = [];
    for (const raw of t.toLowerCase().split(/\s+/)) {
      if (!raw) continue;
      const w = Array.from(' ' + raw + ' ');
      for (let n = 3; n <= 5; n++) for (let i = 0; i + n <= w.length; i++) out.push(w.slice(i, i + n).join(''));
    }
    return out;
  }
  function block(tokens, table) {
    const cnt = new Map();
    for (const t of tokens) if (Object.prototype.hasOwnProperty.call(table, t)) cnt.set(t, (cnt.get(t) || 0) + 1);  // "constructor" gibi kelimeler prototipe çarpmasın
    let nrm = 0, dot = 0;
    const vals = [];
    for (const [t, k] of cnt) { const [idf, w] = table[t]; const v = (1 + Math.log(k)) * idf; vals.push([v, w, t]); nrm += v * v; }
    nrm = Math.sqrt(nrm) || 1;
    const contrib = [];
    for (const [v, w, t] of vals) { dot += v / nrm * w; contrib.push([t, v / nrm * w]); }
    return { dot, contrib };
  }
  function classify(model, s) {
    const a = block(wordsF(s), model.word), b = block(charsF(s), model.char);
    const z = model.intercept + a.dot + b.dot;
    const top = a.contrib.sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).slice(0, 4);
    return { p: 1 / (1 + Math.exp(-z)), top };
  }
  function onlyModifier(s) {
    const words = [...s.matchAll(/\btest(s|ing)?\b/gi)];
    return words.length > 0 && words.every(w => { RX.MODIFIER.lastIndex = w.index; return RX.MODIFIER.test(s); });
  }
  function analyseSentence(s, model) {
    const r = { text: s, added: false, pass: false, untested: false, box: false, reason: null, p: null, top: [] };
    r.untested = RX.UNTESTED.test(s);
    r.box = RX.BOX.test(s);
    r.pass = RX.PASS.test(s) && !RX.NEG_PASS.test(s) && !RX.PARTIAL_PASS.test(s) && !r.box;
    if (RX.ADDED.test(s)) {
      if (r.box) r.reason = 'şablon kutusu';
      else if (RX.OPENBOX.test(s)) r.reason = 'işaretlenmemiş kutu';
      else if (RX.NEG.test(s)) r.reason = 'olumsuz ifade';
      else if (RX.FUTURE.test(s)) r.reason = 'gelecek / yapılacak iş';
      else if (RX.DOCCTX.test(s)) r.reason = 'doküman / CI bağlamı';
      else if (RX.EXISTING.test(s)) r.reason = 'mevcut testlere atıf';
      else if (RX.PASS.test(s) && !RX.ADDVERB.test(s)) r.reason = 'testlerin geçtiği beyanı (ekleme değil)';
      else if (RX.SCOPE.test(s)) r.reason = 'test kapsamlı bağımlılık / yapılandırma';
      else if (RX.COMMITLINE.test(s.trim())) r.reason = 'commit listesi satırı';
      else if (onlyModifier(s)) r.reason = '"test" niteleyici olarak kullanılmış';
      else if (s.trim().endsWith('?')) r.reason = 'soru';
      else r.added = true;
    }
    if (r.added && model) { const c = classify(model, s); r.p = c.p; r.top = c.top; r.claim = c.p >= 0.5; }
    else r.claim = r.added && !model;
    return r;
  }
  function fileKind(path) {
    const low = path.toLowerCase();
    if (FILE.GH.test(low)) return null;
    if (FILE.EXTRA.test(low)) return 'test';
    if (FILE.DOCTEST.test(low)) return 'senaryo';
    const isT = (FILE.NAME.test(low) || FILE.TOKEN.test(low) || FILE.SUFFIX.test(path) || FILE.SLT.test(low)) && !FILE.NON_CODE.test(low);
    return isT ? 'test' : null;
  }
  // Girdi: birleşik diff (git diff / GitHub .diff) ya da satır başına bir dosya yolu
  function parseEvidence(text) {
    text = (text || '').replace(/\r/g, '');
    const files = [];
    if (/^diff --git /m.test(text) || /^\+\+\+ /m.test(text)) {
      let cur = null, hunkCtx = false, hunkAdd = false;
      const close = () => { if (cur && hunkCtx && hunkAdd) cur.inlineCtx = true; };
      for (const line of text.split('\n')) {
        let m = line.match(/^diff --git a\/(.+?) b\/(.+)$/);
        if (m) { close(); cur = { path: m[2], added: [], hasPatch: true }; files.push(cur); hunkCtx = hunkAdd = false; continue; }
        m = line.match(/^\+\+\+ (?:b\/)?(.+)$/);
        if (m) { if (!cur || (m[1] !== '/dev/null' && cur.path !== m[1])) { close(); cur = { path: m[1], added: [], hasPatch: true }; if (m[1] !== '/dev/null') files.push(cur); hunkCtx = hunkAdd = false; } continue; }
        if (!cur) continue;
        if (line.startsWith('@@')) { close(); hunkAdd = false; hunkCtx = INLINE_CTX.test(line.split('@@').pop()); continue; }
        if (line.startsWith('+Subproject commit') || line.startsWith(' Subproject commit')) cur.submodule = true;
        if (line.startsWith('+') && !line.startsWith('+++')) { cur.added.push(line.slice(1)); hunkAdd = true; if (INLINE_CTX.test(line.slice(1))) hunkCtx = true; }
        else if (line.startsWith(' ') && INLINE_CTX.test(line)) hunkCtx = true;
      }
      close();
      return { mode: 'diff', files: dedupe(files) };
    }
    for (const l of text.split('\n')) { const p = l.trim().replace(/^[-*]\s+/, ''); if (p && !/\s{2,}/.test(p)) files.push({ path: p, added: [], hasPatch: false }); }
    return { mode: files.length ? 'list' : 'none', files: dedupe(files) };
  }
  function dedupe(fs) { const seen = new Map(); for (const f of fs) { if (seen.has(f.path)) { const g = seen.get(f.path); g.added.push(...f.added); g.inlineCtx = g.inlineCtx || f.inlineCtx; g.submodule = g.submodule || f.submodule; } else seen.set(f.path, f); } return [...seen.values()]; }
  function analyseFiles(ev) {
    return ev.files.map(f => {
      const kind = fileKind(f.path);
      const asserts = f.added.filter(l => ASSERT.test(l)).length;
      const inline = !kind && (f.added.some(l => INLINE.test(l)) || !!f.inlineCtx);
      return { path: f.path, kind: inline ? 'satır içi test' : (!kind && f.submodule ? 'alt modül' : kind), asserts, hasPatch: f.hasPatch, nAdded: f.added.length };
    });
  }
  function verdict(sents, files, mode) {
    const claims = sents.filter(s => s.claim), untested = sents.filter(s => s.untested), passes = sents.filter(s => s.pass);
    const tests = files.filter(f => f.kind === 'test' || f.kind === 'satır içi test');
    const scen = files.filter(f => f.kind === 'senaryo');
    const withAssert = tests.filter(f => f.asserts > 0);
    const notes = [];
    if (untested.length) notes.push('Ajan test etmediğini ya da doğrulayamadığını açıkça belirtiyor (bu kalıbın tek etiketleyicili altın standartla uyumu κ 0,70; bağımsız doğrulama değildir).');
    if (passes.length) notes.push('“Testler geçti” beyanı var; CI kaydı olmadan doğrulanamaz.');
    let level, title, body;
    if (mode === 'none') { level = 'bos'; title = 'Kanıt girilmedi'; body = 'Beyanlar bulundu ama karşılaştırma için diff ya da dosya listesi yok.'; }
    else if (!files.length) { level = 'bos'; title = 'Boş PR'; body = 'Diff\'te değişen dosya yok. Bu durum çoğunlukla yarıda kalmış bir ajan oturumudur; açıklama yapılmamış işi anlatıyor olabilir.'; }
    else if (!claims.length) { level = 'notr'; title = tests.length ? 'Beyan yok, test değişikliği var' : 'Test ekleme beyanı yok'; body = tests.length ? `${tests.length} test dosyası değişmiş ama açıklama bunu söylemiyor.` : 'Açıklamada test eklendiğini söyleyen bir cümle bulunmadı.'; }
    else if (withAssert.length) { level = 'ok'; title = 'Destekleniyor'; body = `${claims.length} test ekleme beyanı, ${withAssert.length} test dosyasında eklenen ${withAssert.reduce((a, f) => a + f.asserts, 0)} doğrulama satırıyla destekleniyor.`; }
    else if (tests.length) { level = 'zayif'; title = 'Zayıf kanıt'; body = mode === 'list' ? `${tests.length} test dosyası değişmiş; diff verilmediği için içerdiği assert'ler kontrol edilemedi.` : `${tests.length} test dosyası değişmiş ama eklenen satırlarda assert bulunamadı. Test kodu kaçırılmış olabilir ya da test davranışı doğrulamıyor olabilir.`; }
    else if (scen.length) { level = 'zayif'; title = 'Zayıf kanıt'; body = 'Yalnızca belge biçimli test senaryosu dosyaları değişmiş.'; }
    else if (files.some(f => f.kind === 'alt modül')) { level = 'zayif'; title = 'Doğrulanamadı'; body = 'Test dosyası yok ama bir alt modül (submodule) güncellenmiş; testler alt modülde olabilir, buradan kontrol edilemez.'; }
    else { level = 'uyari'; title = 'Olası uyumsuzluk: kontrol et'; body = `Açıklama test eklendiğini söylüyor (${claims.length} cümle) ama ${files.length} değişen dosyanın hiçbiri test dosyası değil ve satır içi test bulunamadı.`; }
    return { level, title, body, notes, counts: { claims: claims.length, untested: untested.length, passes: passes.length, tests: tests.length, asserts: withAssert.reduce((a, f) => a + f.asserts, 0) } };
  }
  function run(description, evidenceText, model) {
    const sents = splitSentences(cleanBody(description)).map(s => analyseSentence(s, model));
    const ev = parseEvidence(evidenceText);
    const files = analyseFiles(ev);
    return { sentences: sents, files, mode: ev.mode, verdict: verdict(sents, files, ev.mode) };
  }
  const api = { run, classify, cleanBody, splitSentences, analyseSentence, parseEvidence, analyseFiles, fileKind };
  if (typeof module !== 'undefined') module.exports = api; else root.Kalibre = api;
})(this);

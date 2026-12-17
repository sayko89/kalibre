"""Kalibre çekirdeği için temel testler.  Çalıştırma: pytest"""
import pytest
from kalibre_mcp import core

CLAIM = "Added unit tests for the week parser."
SRC_ONLY = "diff --git a/src/date.py b/src/date.py\n+++ b/src/date.py\n+x = 1"
WITH_TEST = SRC_ONLY + "\ndiff --git a/tests/test_date.py b/tests/test_date.py\n+++ b/tests/test_date.py\n+def test_week():\n+    assert parse('2026-W05') == (2026, 5)"


def test_olasi_uyumsuzluk():
    assert core.run(CLAIM, SRC_ONLY)["sonuc"]["seviye"] == "olasi_uyumsuzluk"


def test_destekleniyor():
    r = core.run(CLAIM, WITH_TEST)
    assert r["sonuc"]["seviye"] == "destekleniyor"
    assert r["sonuc"]["sayilar"]["eklenen_assert"] == 1


def test_bos_pr_ve_kanit_yok():
    assert core.run(CLAIM, "")["sonuc"]["seviye"] == "kanit_yok"
    assert core.run(CLAIM, "diff --git a/x b/x\n")["sonuc"]["seviye"] in ("bos_pr", "olasi_uyumsuzluk")


def test_elenen_cumleler():
    r = core.run("- [ ] Add tests for edge cases\nWe should add tests later.", SRC_ONLY)
    assert r["sonuc"]["seviye"] == "beyan_yok"
    assert all(s["elenme_nedeni"] for s in r["cumleler"])


def test_test_etmedim():
    r = core.run("Fixed the bug. I could not run the e2e suite locally.", SRC_ONLY)
    assert r["sonuc"]["sayilar"]["test_etmedim"] == 1


def test_dosya_turleri():
    assert core.file_kind("apps/gateway/src/chat.e2e.ts") == "test"
    assert core.file_kind("features/site.feature") == "test"
    assert core.file_kind("src/main.go") is None
    assert core.file_kind(".github/workflows/test.yml") is None


def test_siniflandirici_python_js_ile_ayni():
    # Değerler app/kalibre.js ile aynı modelden hesaplandı (Node ile doğrulandı).
    p, _ = core.classify("Added regression test cases")
    assert abs(p - 0.9506) < 1e-3


def test_geri_bildirim_adresi():
    u = core.feedback_url("Added tests for X.", "https://github.com/a/b/pull/1", "olasılık 0,55")
    assert u.startswith("https://github.com/sayko89/kalibre/issues/new?template=yanlis-sonuc.yml")
    assert "cumle=Added+tests" in u and "pr=https" in u
    assert core.belirsiz(0.5) and not core.belirsiz(0.9) and not core.belirsiz(None)


def test_ozet_geri_bildirim_satiri():
    r = core.run(CLAIM, SRC_ONLY)
    assert "Sonuç yanlışsa bildir: https://github.com/" in core.summary_text(r)


# --- 0.1.2 ---
RUST_INLINE = """diff --git a/src/plaintext_vec.rs b/src/plaintext_vec.rs
@@ -163,8 +163,12 @@ mod tests {
     fn encode_decode() {
+        let v = PlaintextVec::try_encode(&a, Encoding::simd(), &params)?;
+        assert_eq!(v.0.len(), 2);
     }
"""


def test_rust_satir_ici_test_hunk_baglami():
    r = core.run("Expand encode/decode tests to cover SIMD encoding.", RUST_INLINE)
    assert r["dosyalar"][0]["tur"] == "satır içi test"
    assert r["sonuc"]["seviye"] == "destekleniyor"


def test_alt_modul_dogrulanamadi():
    sub = "diff --git a/xmcl b/xmcl\n@@ -1 +1 @@\n-Subproject commit 461a5d9\n+Subproject commit f1cb1d5\n"
    r = core.run("Added comprehensive unit tests for the launcher.", sub)
    assert r["sonuc"]["seviye"] == "zayif_kanit" and r["sonuc"]["baslik"] == "Doğrulanamadı"


def test_niteleyici_ve_gecme_beyani_elenir():
    for s, neden in [("Added console logging for debugging test board filtering", '"test" niteleyici olarak kullanılmış'),
                     ("All unit tests pass, including existing validation tests", "testlerin geçtiği beyanı (ekleme değil)"),
                     ("Added junit with test scope for unit tests", "test kapsamlı bağımlılık / yapılandırma"),
                     ("chore: add unit tests (#450)", "commit listesi satırı")]:
        assert core.analyse_sentence(s)["elenme_nedeni"] == neden, s
    assert core.analyse_sentence("Added unit tests for the parser")["beyan"]


def test_yeni_test_klasorleri():
    assert core.file_kind("packages/emitter/testcases/a/TypeGuards.cs") == "test"
    assert core.file_kind("Gen.Tests/AbstractTests.Concrete1.verified.txt") == "test"


# --- 0.1.4 ---
# Aşağıdaki "testler geçti" örnekleri PRTruth'un test/claims.test.ts dosyasından uyarlandı
# (github.com/eissasoubhi/PRTruth, MIT lisansı, Copyright (c) 2026 Eissa Soubhi).
GECTI = ["Frontend tests pass.", "Unit tests pass.", "All tests pass."]
GECMEDI = ["Backend tests failed because the fixture service was unavailable.",
           "Tests passed before the dependency update, but the current build failed.",
           "Backend tests did not pass on ARM64.", "Frontend tests aren't passing in Chromium.",
           "Backend tests were not run on ARM64.", "Unit tests were skipped because this is docs-only.",
           "Tests partially pass.", "Most tests pass.", "Tests pass except on Windows.",
           "All tests pass except two flaky ones.", "Backend tests queued on ARM64."]


@pytest.mark.parametrize("cumle", GECTI)
def test_testler_gecti(cumle):
    assert core.analyse_sentence(cumle)["testler_gecti"]


@pytest.mark.parametrize("cumle", GECMEDI)
def test_testler_gecti_sayilmaz(cumle):
    assert not core.analyse_sentence(cumle)["testler_gecti"]


def test_alinti_satirlari_beyan_degil():
    govde = "Fixes the parser.\n\n> Original issue:\n> 5. Add tests covering the empty input case.\n"
    r = core.run(govde, "src/parser.py")
    assert r["sonuc"]["seviye"] == "beyan_yok"


# --- 0.1.5 ---
def test_sonraki_adimlar_bolumu_beyan_degil():
    govde = "## Summary\nFixed the parser.\n\n### Next Steps\n- Add comprehensive test coverage for all services\n"
    assert core.run(govde, "src/parser.py")["sonuc"]["seviye"] == "beyan_yok"
    govde2 = "## Summary\nAdded unit tests for the parser.\n\n**TODO:**\n- Document the API\n"
    assert core.run(govde2, "src/parser.py")["sonuc"]["seviye"] == "olasi_uyumsuzluk"

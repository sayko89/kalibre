"""Kalibre çekirdeği için temel testler.  Çalıştırma: pytest"""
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

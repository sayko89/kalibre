"""MCP araçlarını sunucu üzerinden çağıran testler (ağ yok, GitHub çağrısı sahte)."""
import asyncio, json, subprocess

import pytest

from kalibre_mcp import server

DIFF = "diff --git a/tests/test_parser.py b/tests/test_parser.py\n+def test_parse():\n+    assert parse('1') == 1\n"


def call(name, args):
    out = asyncio.run(server.mcp.call_tool(name, args))
    blocks = out[0] if isinstance(out, tuple) else out
    return "".join(getattr(b, "text", "") for b in blocks)


def test_araclar_ve_isaretler():
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    assert set(tools) == {"kalibre_denetle", "kalibre_yerel_denetle", "kalibre_pr_denetle"}
    for name, t in tools.items():
        a = t.annotations
        assert a.readOnlyHint is True and a.destructiveHint is False and a.idempotentHint is True
        assert a.openWorldHint is (name == "kalibre_pr_denetle")


def test_kalibre_denetle_destekleniyor():
    assert "Destekleniyor" in call("kalibre_denetle", {"aciklama": "Added unit tests for the parser.", "diff_veya_dosyalar": DIFF})


def test_kalibre_denetle_olasi_uyumsuzluk():
    text = call("kalibre_denetle", {"aciklama": "Added unit tests for the parser.", "diff_veya_dosyalar": "src/parser.py\nREADME.md"})
    assert "Olası uyumsuzluk" in text


def test_kalibre_yerel_denetle(tmp_path):
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    g("init", "-q", "-b", "main"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    (tmp_path / "a.py").write_text("x = 1\n"); g("add", "."); g("commit", "-qm", "ilk")
    g("checkout", "-qb", "ozellik"); (tmp_path / "a.py").write_text("x = 2\n"); g("commit", "-qam", "degisiklik")
    text = call("kalibre_yerel_denetle", {"aciklama": "Added unit tests for a.", "repo_yolu": str(tmp_path), "taban_dal": "main"})
    assert "Olası uyumsuzluk" in text


@pytest.mark.parametrize("dal", ["--output=/tmp/x", "-p", "", "main;rm"])
def test_kalibre_yerel_denetle_gecersiz_dal(dal):
    assert call("kalibre_yerel_denetle", {"aciklama": "x", "taban_dal": dal}) == "Geçersiz dal adı."


def test_kalibre_pr_denetle(monkeypatch):
    def fake_gh(url):
        if url.endswith("/files?per_page=100&page=1"):
            return [{"filename": "tests/test_parser.py", "patch": "@@ -0,0 +1,2 @@\n+def test_parse():\n+    assert parse('1') == 1"}]
        return {"title": "Parser", "body": "Added unit tests for the parser."}
    monkeypatch.setattr(server, "_gh", fake_gh)
    text = call("kalibre_pr_denetle", {"pr_url": "https://github.com/o/r/pull/1"})
    assert text.startswith("PR: Parser") and "Destekleniyor" in text


def test_kalibre_pr_denetle_gecersiz_adres():
    assert call("kalibre_pr_denetle", {"pr_url": "https://example.com/x"}) == "Geçerli bir GitHub PR adresi değil."

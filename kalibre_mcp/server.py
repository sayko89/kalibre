"""Kalibre MCP sunucusu (stdio).
Kodlama ajanları (Claude Code, Cursor, Claude Desktop vb.) PR açmadan önce açıklamalarındaki test beyanlarını
diff'teki kanıtla karşılaştırmak için bu araçları çağırabilir.

Çalıştırma:  kalibre-mcp     (ya da: uvx kalibre-mcp, python -m kalibre_mcp)
"""
import json, os, re, subprocess, urllib.request
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from . import core as K

mcp = FastMCP("kalibre", instructions=(
    "Kalibre, bir PR açıklamasındaki test beyanlarını ('test ekledim', 'test etmedim', 'testler geçti') bulur ve "
    "diff'teki test dosyaları ve assert satırlarıyla karşılaştırır. PR açmadan ya da açıklamayı göndermeden önce "
    "kalibre_yerel_denetle veya kalibre_denetle çağır. Sonuç 'Olası uyumsuzluk' ise ya eksik testi ekle ya da "
    "açıklamayı yapılan işe göre düzelt. Sonuç bir hüküm değil, inceleme önerisidir."))

# Bütün araçlar salt okunur: hiçbir dosyayı, depoyu ya da GitHub'daki PR'ı değiştirmez.
def _ann(title, open_world):
    return ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=open_world)

def _report(r):
    return K.summary_text(r) + "\n\nAyrıntı (JSON):\n" + json.dumps(r, ensure_ascii=False, indent=1)

@mcp.tool(annotations=_ann("PR açıklamasını diff ile karşılaştır", False))
def kalibre_denetle(aciklama: str, diff_veya_dosyalar: str = "") -> str:
    """PR açıklamasını diff ile karşılaştırır.
    aciklama: PR açıklaması (markdown olabilir).
    diff_veya_dosyalar: birleşik diff (git diff çıktısı) ya da satır başına bir değişen dosya yolu."""
    return _report(K.run(aciklama, diff_veya_dosyalar))

@mcp.tool(annotations=_ann("Yerel git deposunda PR açıklamasını denetle", False))
def kalibre_yerel_denetle(aciklama: str, repo_yolu: str = ".", taban_dal: str = "main") -> str:
    """Yereldeki git deposunda taban_dal ile HEAD arasındaki diff'i alır ve verilen PR açıklamasıyla karşılaştırır.
    PR açmadan hemen önce kullanılmak için tasarlandı."""
    # Dal adı git'e seçenek olarak geçmesin (ör. "--output=dosya" diff'i bir dosyaya yazardı)
    if not re.fullmatch(r"[A-Za-z0-9._/][A-Za-z0-9._/-]*", taban_dal or ""):
        return "Geçersiz dal adı."
    try:
        diff = subprocess.run(["git", "-C", repo_yolu, "diff", f"{taban_dal}...HEAD", "--"], capture_output=True, text=True, timeout=60, check=True).stdout
    except Exception as e:
        return f"git diff alınamadı: {e}"
    return _report(K.run(aciklama, diff))

def _gh(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "kalibre-mcp"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok: req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)

@mcp.tool(annotations=_ann("GitHub PR'ını denetle", True))
def kalibre_pr_denetle(pr_url: str) -> str:
    """GitHub'daki açık bir PR'ı (ör. https://github.com/sahip/depo/pull/12) indirip denetler.
    Ortamda GITHUB_TOKEN varsa kullanılır; yoksa GitHub'ın saatlik anonim istek sınırı geçerlidir."""
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)", pr_url.strip())
    if not m: return "Geçerli bir GitHub PR adresi değil."
    api = f"https://api.github.com/repos/{m[1]}/{m[2]}/pulls/{m[3]}"
    try:
        pr = _gh(api); files, page = [], 1
        while True:
            batch = _gh(f"{api}/files?per_page=100&page={page}"); files += batch
            if len(batch) < 100 or page >= 30: break
            page += 1
    except Exception as e:
        return f"GitHub'dan okunamadı: {e}"
    diff = "\n".join(f"diff --git a/{f['filename']} b/{f['filename']}\n+++ b/{f['filename']}\n{f.get('patch', '')}" for f in files)
    r = K.run(pr.get("body") or "", diff)
    r['pr_url'] = pr_url
    return f"PR: {pr.get('title', '')} ({pr_url})\n" + _report(r)

def main():
    mcp.run()


if __name__ == "__main__":
    main()

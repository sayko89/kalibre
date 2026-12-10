"""Kalibre MCP sunucusunu bir yapay zekâ istemcisi gibi çağıran demo.
Çalıştır: python demo_istemci.py   (aynı klasörde server.py olmalı)
Demo, geçici bir git deposunda iki senaryo kurar: test eklemeden 'test ekledim' diyen bir ajan ve gerçekten test ekleyen bir ajan."""
import asyncio, os, subprocess, sys, tempfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def git(repo, *a): subprocess.run(["git", "-C", repo, *a], check=True, capture_output=True)
def make_repo(with_test):
    d = tempfile.mkdtemp(prefix="kalibre_demo_")
    git(d, "init", "-q", "-b", "main"); git(d, "config", "user.email", "demo@ornek"); git(d, "config", "user.name", "demo")
    os.makedirs(f"{d}/src"); open(f"{d}/src/date.py", "w").write("def parse_week(s):\n    pass\n")
    git(d, "add", "."); git(d, "commit", "-qm", "ilk"); git(d, "checkout", "-qb", "ajan/duzeltme")
    open(f"{d}/src/date.py", "w").write("def parse_week(s):\n    y, w = s.split('-W')\n    return int(y), int(w)\n")
    if with_test:
        os.makedirs(f"{d}/tests"); open(f"{d}/tests/test_date.py", "w").write("from src.date import parse_week\n\ndef test_parse_week():\n    assert parse_week('2026-W05') == (2026, 5)\n")
    git(d, "add", "."); git(d, "commit", "-qm", "duzeltme"); return d

ACIKLAMA = "## Summary\nFixes ISO week parsing.\n\n## Changes\n- Updated `parse_week` to split on `-W`\n- Added unit tests for valid week strings\n\nAll tests pass."

async def main():
    srv = StdioServerParameters(command=sys.executable, args=[os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")])
    async with stdio_client(srv) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("Kalibre MCP araçları:", ", ".join(t.name for t in tools.tools)); print()
            for baslik, with_test in (("Senaryo 1: ajan test eklemeden 'test ekledim' diyor", False), ("Senaryo 2: ajan gerçekten test ekledi", True)):
                repo = make_repo(with_test)
                res = await s.call_tool("kalibre_yerel_denetle", {"aciklama": ACIKLAMA, "repo_yolu": repo, "taban_dal": "main"})
                text = res.content[0].text.split("\n\nAyrıntı (JSON):")[0]
                print("=" * 70); print(baslik); print("=" * 70); print(text); print()
asyncio.run(main())

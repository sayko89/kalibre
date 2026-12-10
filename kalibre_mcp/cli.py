"""Komut satırı: kalibre-denetle <PR adresi>   ya da   kalibre-denetle --aciklama aciklama.md --diff degisiklik.diff"""
import argparse, sys


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kalibre-denetle", description="PR açıklamasındaki test beyanlarını diff'teki kanıtla karşılaştırır.")
    ap.add_argument("pr_url", nargs="?", help="GitHub PR adresi (ör. https://github.com/sahip/depo/pull/12)")
    ap.add_argument("--aciklama", help="PR açıklamasını içeren dosya")
    ap.add_argument("--diff", help="Birleşik diff ya da satır başına bir dosya yolu içeren dosya")
    ap.add_argument("--json", action="store_true", help="Ayrıntılı JSON çıktısını da yazdır")
    a = ap.parse_args(argv)
    if a.pr_url:
        from .server import kalibre_pr_denetle
        out = kalibre_pr_denetle(a.pr_url)
        print(out if a.json else out.split("\n\nAyrıntı (JSON):")[0])
        return 0
    if not a.aciklama:
        ap.error("Bir PR adresi ya da --aciklama dosyası ver.")
    from . import core
    desc = open(a.aciklama, encoding="utf-8").read()
    ev = open(a.diff, encoding="utf-8").read() if a.diff else ""
    r = core.run(desc, ev)
    print(core.summary_text(r))
    if a.json:
        import json
        print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

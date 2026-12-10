"""kalibre_pr_denetle aracını tek bir PR ile dener.
Çalıştırma:  python mcp\\pr_dene.py https://github.com/sahip/depo/pull/123"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kalibre_mcp import server
url = sys.argv[1] if len(sys.argv) > 1 else 'https://github.com/pmndrs/docs/pull/531'
print(server.kalibre_pr_denetle(url).split('\n\nAyrıntı (JSON):')[0])

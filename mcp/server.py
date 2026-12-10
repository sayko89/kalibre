"""Geriye uyumluluk için: depoyu indirip doğrudan çalıştıranlar (python mcp/server.py).
Paket kuruluysa bunun yerine `kalibre-mcp` ya da `uvx kalibre-mcp` kullan."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kalibre_mcp.server import main

if __name__ == "__main__":
    main()

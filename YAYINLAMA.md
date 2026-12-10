# PyPI'ye yayınlama (bakımcı için)

1. https://pypi.org/account/register/ adresinden hesap aç, e-postayı doğrula, iki adımlı doğrulamayı aç.
2. Account settings → API tokens → **Add API token** (kapsam: "Entire account"; ilk yayından sonra yalnızca bu projeye daraltılabilir). Token'ı kimseyle paylaşma.
3. Depo klasöründe:
   ```bash
   pip install build twine
   python -m build                 # dist/ altına .whl ve .tar.gz üretir
   twine upload dist/*             # kullanıcı adı: __token__ , şifre: pypi-... token
   ```
4. Dene: `uvx kalibre-mcp` ve `uvx --from kalibre-mcp kalibre-denetle --help`.

Yeni sürüm: `pyproject.toml` ve `kalibre_mcp/__init__.py` içindeki sürüm numarasını artır (ör. 0.1.1), `dist/` klasörünü sil, 3. adımı tekrarla.

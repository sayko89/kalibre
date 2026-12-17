# Kalibre

**Kodlama ajanlarının PR açıklamalarındaki test beyanlarını kaynak kodla karşılaştıran denetim aracı.**

Bir yapay zekâ kodlama ajanı pull request açıklamasına "Added unit tests for …" yazdığında bu gerçekten doğru mu? Kalibre açıklamadaki test beyanlarını (*test ekledim*, *test etmedim*, *testler geçti*) bulur, PR'ın diff'indeki test dosyaları ve eklenen assert satırlarıyla karşılaştırır ve olası uyumsuzlukları gösterir.

![Kalibre arayüzü: apache/arrow #48984 için "Olası uyumsuzluk" sonucu](docs/images/kalibre_arayuz.png)

Kalibre, Samsun Üniversitesi Yazılım Mühendisliği **Veri Madenciliği** dersi final projesi *"Ajan öz-bildirimleri: neyi ölçebiliyoruz, neyi ölçemiyoruz?"* kapsamında geliştirildi (danışman: Dr. Öğr. Üyesi Alper Talha Karadeniz). Araştırma [AIDev](https://huggingface.co/datasets/hao-li/AIDev) veri setindeki 332 bin kapanmış ajan PR'ı üzerinde yapıldı.

## Nasıl çalışır?

1. **Beyanı bul.** Açıklama temizlenir ve cümlelere bölünür. Kurallar "test ekledim" kalıplarını arar; olumsuz, gelecek zaman, doküman ya da CI bağlamındaki cümleleri ve işaretlenmemiş kutuları eler.
2. **Beyanı süz.** Kuralların işaretlediği cümleler, 150 elle etiketli cümleyle eğitilmiş bir metin sınıflandırıcısından geçer (kelime ve karakter n-gram TF-IDF + lojistik regresyon; AUC 0,85).
3. **Kanıtla karşılaştır.** Değişen dosyalar test dosyası kurallarıyla, eklenen satırlar assert kalıplarıyla ve Rust, Go, Zig gibi dillerdeki satır içi test işaretleriyle taranır.
4. **Sonuç.** *Destekleniyor*, *Zayıf kanıt*, *Olası uyumsuzluk: kontrol et*, *Boş PR* ya da *Beyan yok*.

> Sonuç bir hüküm değil, **inceleme önerisidir.** Araştırmada elle incelenen 29 şüpheli vakanın 15'i canlı GitHub verisiyle doğrulanmış gerçek çelişkiydi. Daha önce hiç kullanılmamış 6.000 PR'lık rastgele bir örnekte 0.1.2 sürümünün işaretlediği 12 PR'ın 3'ü gerçek uyumsuzluktu (%25); yani "olası uyumsuzluk" mutlaka elle kontrol edilmeli. Değişiklikler için [CHANGELOG.md](CHANGELOG.md).

## Kullanım

### 1. Web arayüzü
```bash
python app/serve.py        # http://localhost:8000
```
PR açıklamasını ve diff'i yapıştır ya da bir GitHub PR adresi yazıp **Getir ve analiz et**'e bas. İsteğe bağlı: `GITHUB_TOKEN` ortam değişkeni (anonim sınır saatte 60 istek). Yalnızca standart kütüphane gerekir.

### 2. Ajan eklentisi (MCP): tek satırla kurulum
Kalibre, [Model Context Protocol](https://modelcontextprotocol.io) sunucusu olarak Claude Code, Claude Desktop, Cursor gibi ajanlara bağlanır. Ajan PR açmadan önce kendi açıklamasını kendi diff'iyle karşılaştırabilir. Kurulum için yalnızca [uv](https://docs.astral.sh/uv/) gerekir; paket ilk çalıştırmada kendiliğinden indirilir.

**Claude Code**
```bash
claude mcp add kalibre -- uvx kalibre-mcp
```

**Claude Desktop** (`claude_desktop_config.json`) ve **Cursor** (`.cursor/mcp.json`)
```json
{ "mcpServers": { "kalibre": { "command": "uvx", "args": ["kalibre-mcp"] } } }
```

Sonra ajana şunu yazman yeterli: *"https://github.com/apache/arrow/pull/48984 PR'ını Kalibre ile denetle."*

| Araç | Ne yapar |
|---|---|
| `kalibre_yerel_denetle` | Yerel depoda `git diff taban...HEAD` alır, açıklamayla karşılaştırır |
| `kalibre_denetle` | Verilen açıklamayı verilen diff ya da dosya listesiyle karşılaştırır |
| `kalibre_pr_denetle` | GitHub'daki bir PR'ı indirip denetler (isteğe bağlı `GITHUB_TOKEN`) |

Araçların hepsi salt okunurdur: dosyaları, depoyu ya da PR'ı değiştirmez. Bu, MCP araç işaretleriyle (`readOnlyHint`, `destructiveHint` vb.) ajanlara da bildirilir.

### 3. Komut satırı
```bash
uvx --from kalibre-mcp kalibre-denetle https://github.com/apache/arrow/pull/48984
uvx --from kalibre-mcp kalibre-denetle --aciklama aciklama.md --diff degisiklik.diff
```
`pip install kalibre-mcp` ile kurulursa `kalibre-mcp` ve `kalibre-denetle` komutları doğrudan kullanılabilir.

Depoyu indirerek çalıştırma, demo betikleri ve ayrıntılar: [`mcp/README.md`](mcp/README.md).

![MCP demo çıktısı](docs/images/kalibre_mcp_demo.png)

## Geri bildirim: modeli birlikte geliştirelim

Kalibre bir cümleyi yanlış sınıflandırdıysa ya da bir test dosyasını tanımadıysa, arayüzdeki ya da komut satırı çıktısındaki **"Yanlış mı? Bildir"** bağlantısı hazır doldurulmuş bir [GitHub kaydı](https://github.com/sayko89/kalibre/issues/new?template=yanlis-sonuc.yml) açar. Model bir cümlede kararsız kaldığında (olasılık 0,4–0,6) bunu ayrıca belirtir ve doğrulama ister.

Model **kendiliğinden ve denetimsiz öğrenmez**: bildirimler elle incelenir, etiketleme kılavuzuna göre onaylanır ve yeni bir model sürümünde eğitim verisine eklenir. Her sürüm, eğitimde hiç kullanılmayan sabit bir test setiyle ölçülür; eskisinden kötüyse yayınlanmaz.

## Sınırlar

- Sınıflandırıcı yalnızca kural tabanlı dedektörün işaretlediği cümlelerle eğitildi; bu yüzden yalnızca o cümlelere ikinci aşama filtre olarak uygulanır. Kuralların hiç yakalamadığı beyanları bulamaz.
- Eğitim verisi 150 cümle ve tek etiketleyiciye ait; model bağımsız bir veriyle henüz sınanmadı.
- Testlerin çalışıp geçtiğini görmez (CI kaydı kullanmaz) ve testin anlamlı olup olmadığını değerlendirmez.
- "✅ Unit tests for all operators" gibi fiilsiz kontrol listesi maddelerini beyan saymaz.

## Depo yapısı

```
app/          Web arayüzü (index.html, kalibre.js, model.json) ve yerel sunucu (serve.py)
kalibre_mcp/  Python paketi: çekirdek (core.py), MCP sunucusu (server.py), komut satırı (cli.py)
mcp/          Depodan çalıştırma için sarmalayıcı ve demo betikleri
tests/        Çekirdek testleri (pytest)
research/   Araştırma betikleri (veri kurulumu, etiketleme, deneyler, doğrulama)
docs/       Ekran görüntüleri
```

`app/kalibre.js` ve `kalibre_mcp/core.py` aynı kuralları ve aynı modeli kullanır; iki sürümün 150 cümlede aynı olasılıkları verdiği test edildi. Model `research/scripts/22_export_classifier.py` ile yeniden üretilir.

### Araştırmayı yeniden üretmek
`research/scripts/` altındaki betikler numara sırasıyla çalıştırılır; veri `research/data/` altına indirilir (AIDev, CC-BY-4.0). Python ortamı `research/requirements.lock` ile sabitlenmiştir; rastgele tohum her yerde 42'dir. Elle etiketlenmiş veri setleri makale aşaması tamamlanınca paylaşılacaktır. Gong vd. (2026) PR-MCI etiketleri yalnızca doğrulama için yerel olarak kullanıldı ve depoya eklenmedi.

## Kaynaklar
- Li, H., Zhang, H. ve Hassan, A. E. (2026). AIDev: Studying AI coding agents on GitHub. *MSR '26.*
- Gong, J., Pinna, G., Bian, Y. ve Zhang, J. M. (2026). Analyzing message-code inconsistency in AI coding agent-authored pull requests. arXiv:2601.04886.
- Haque, S., Ingale, S. ve Csallner, C. (2026). An empirical study of tests in agentic pull requests. *MSR '26.*

## Lisans
Kod [MIT](LICENSE) lisanslıdır. AIDev verisi kendi lisansına (CC-BY-4.0) tabidir.

---

*English: see [README.en.md](README.en.md). Summary: Kalibre checks whether a coding agent's test claims in a pull-request description ("added unit tests…") are backed by the PR's diff (test files, added assertions, inline tests). It ships as a web UI and as an MCP server for coding agents. Built as a data-mining course project on 332k agent PRs from the AIDev dataset.*

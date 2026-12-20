# Krizde temettü testi: Borsa İstanbul, 2014 ve 2018

**Borsa kötü gittiğinde ucuzlamış, kaliteli ve temettü veren hisseleri alırsanız, yalnızca aldığınız temettüler paranızın ne kadarını enflasyondan arındırılmış olarak geri getirir?**

Bu depo, bu soruyu Borsa İstanbul'da iki kriz anı için test eden backtest'in kodunu ve toplu sonuçlarını içerir:

- **31.12.2018:** 2018 kur krizinin ortası (ana test)
- **31.01.2014:** Gezi ve Fed'in parasal sıkılaştırması sonrası (kontrol)

Her giriş tarihinde, **yalnızca o gün bilinen bilgilerle** (point-in-time), üç portföy kuruldu. Her portföy 15 hisse, eşit ağırlık, al ve tut:

| Portföy | Seçim |
|---|---|
| **A** | Kaliteli ve ucuz temettü hisseleri (çarpanlar + kalite + temettü geçmişi) |
| **B** | En yüksek temettü verimli hisseler |
| **C** | Ucuz ama temettü vermeyen hisseler (karşılaştırma) |

Sonra bugüne kadar ödenen her temettü stopaj sonrası alındı, TÜFE ile giriş gününün parasına çevrildi ve toplandı.

*English: A point-in-time backtest on Borsa Istanbul. For two crisis entry dates (Dec 2018, Jan 2014) it builds 15-stock portfolios of cheap, high-quality dividend payers (A), highest-yield stocks (B) and cheap non-payers (C), and measures how much of the principal came back as inflation-adjusted, after-tax dividends. Code and aggregate results only; the underlying data is not redistributed.*

## Bulgular

**Temettülerle geri dönen tutar, ana paranın yüzdesi (reel, stopaj sonrası, giriş gününe TÜFE ile indirgenmiş)**

| Giriş | Portföy | 1 yıl | 3 yıl | 5 yıl | 7 yıl | 10 yıl | Ekim 2026'ya kadar |
|---|---|---|---|---|---|---|---|
| Aralık 2018 | A: kaliteli + ucuz | %10 | %26 | %41 | %45 | — | **%46** |
| Aralık 2018 | B: en yüksek verim | %12 | %30 | %65 | %98 | — | **%106** |
| Aralık 2018 | C: temettüsüz ucuz | %1 | %2 | %6 | %7 | — | %7 |
| Ocak 2014 | A: kaliteli + ucuz | %6 | %21 | %36 | %47 | %66 | **%80** |
| Ocak 2014 | B: en yüksek verim | %6 | %18 | %31 | %43 | %70 | **%91** |
| Ocak 2014 | C: temettüsüz ucuz | %0 | %3 | %6 | %10 | %16 | %19 |

**Bugüne kadar toplam reel getiri (temettüler hisseye yeniden yatırılmış)**

| Giriş | A | B | C | Piyasa | Mevduat |
|---|---|---|---|---|---|
| Aralık 2018 | +%21 | +%122 | +%73 | +%74 | −%27 |
| Ocak 2014 | +%132 | +%154 | +%265 | +%99 | −%23 |

Kısaca:

- Temettüler 5 yılda ana paranın reel olarak **yaklaşık üçte biri ile üçte ikisi** arasını geri getirdi. Bu kısım, fiyat ne olursa olsun "kesinleşmiş" getiridir.
- Toplam getiride temettü stratejisi piyasayı her zaman yenmedi: 2018 A portföyü piyasanın gerisinde kaldı. Temettünün değeri, fiyat kötü gittiğinde bile geri gelen nakitte.
- Giriş ayını kaydırınca da (2018 için Ağustos 2018–Mayıs 2019 arasındaki her ay sonu) 5 yıllık sonuçlar benzer: A'da medyan %34 (aralık %27–41), B'de medyan %54 (10 girişte %39–67; tek başına Aralık 2018 girişi %65).

Toplu sonuç tabloları [`sonuc/`](sonuc/) klasöründe, yöntem [`docs/YONTEM.md`](docs/YONTEM.md) dosyasında.

## Bilinen sınırlamalar

Sonuçları yorumlamadan önce okuyun:

- **2014 sonuçları tek bir hisseye duyarlı:** HEKTS. Bu yüzden temettü ve bedelli ödemeleri ayrı raporlanıyor.
- **FAVÖK tanımı geniş:** Taramadaki FAVÖK, yatırım faaliyeti ve iştirak gelirlerini de içeriyor. Bu tanım iştiraki büyük şirketleri olduğundan ucuz gösterebilir. Operasyonel FAVÖK ile yapılan bir denemede A portföyünün 15 hissesinin 12'si aynı kaldı.
- **2023 sonrası ham fiyatlar türetilmiş:** Düzeltilmiş fiyatlardan geri hesaplandı. En temiz çözüm 2023–2026 bültenlerini kullanmak.
- **Hesapta olmayanlar:** hisse geri alımları ve mevduat stopajı.
- **Son veri:** Ekim 2026 sonu.

Yapay zekâ destekli kod incelemesinin bulguları ve hangilerinin uygulandığı [`docs/DENETIM.md`](docs/DENETIM.md) dosyasında.

## Depoda ne var

| Yol | İçerik |
|---|---|
| [`analiz/`](analiz/) | Bütün kod |
| [`sonuc/`](sonuc/) | Yalnızca toplu sonuçlar: kademeli girişler, ufuk ve yıllık özet tabloları (`web/` altında okunaklı hâlleri) |
| [`docs/YONTEM.md`](docs/YONTEM.md) | Önerme, tarama kriterleri, nakit akışı motoru, ölçümler, hipotezler |
| [`docs/VERI.md`](docs/VERI.md) | Gereken veri dosyaları ve kaynakları |
| [`docs/DENETIM.md`](docs/DENETIM.md) | Yapay zekâ destekli kod incelemesi ve uygulanan düzeltmeler |

### Kodların görevi

| Dosya | Görevi |
|---|---|
| `common.py` | Veri yükleme, stopaj oranları, birleşme eşlemeleri |
| `prices.py`, `fund.py` | Aylık fiyat paneli ve giriş tarihinde bilinen finansallar |
| `screen.py` | Giriş tarihindeki tarama (A/B/C seçimi) |
| `engine.py` | Pay adedi, bedelsiz/bedelli, temettü, stopaj, indirgeme |
| `run_all.py` | Bütün senaryolar |
| `validate.py` | Motorun toplam getirisini bağımsız bir getiri serisiyle karşılaştırır |
| `export.py`, `show.py` | Sonuç tabloları ve konsol özeti |
| `snapshot.py` | "Bugün 2018'e benziyor mu" piyasa göstergeleri |
| `today.py`, `parse_fin.py` | Güncel finansallarla aynı taramayı çalıştırma (veri dosyalarını siz sağlarsınız) |
| `elle_secim.py`, `secim_ekrani.py` | Kendi seçtiğiniz hisselerle aynı testi çalıştırma |

## Veri ve lisans

Bu depoda veri ve veriden türetilmiş hisse bazında dosya **yok**. Çalışmanın bir kısmı ticari bir veri sağlayıcının verisiyle yapıldı. Sağlayıcının sözleşmesi veriyi kişisel kullanımla sınırladığı için 19 Aralık 2026'da şu dosyalar depodan kaldırıldı: portföylerin hisse bazında nakit akışları (`cf_*.csv`), aylık portföy serileri (`seri_*.csv`, `web/aylik.csv`), giriş tablosu ve hisse çarpanları (`ozet.json`, `web/portfoyler.csv`) ve güncel piyasa göstergeleri (`web/bugun.csv`). Kalan dosyalar portföy düzeyinde toplu sonuçlardır.

**Kamu kaynaklarından yeniden üretim.** Fiyatlar Borsa İstanbul günlük bültenlerinden, finansallar KAP bildirimlerinden [bistpanel](https://github.com/onuryuksel17/bistpanel) ile kendiniz üretilebilir:

```python
from bistpanel import bulletin, panel
from bistpanel.kap import archive, items

bulletin.download("2013-01-01", "2026-10-31", "data/thb")      # günlük bültenler, kottan çıkanlar dahil
prices, _ = bulletin.parse_dir("data/thb", equities_only=True)
html, _ = archive.parse_folder("data/kap", kind="html")           # KAP'tan indirdiğiniz 2016+ bildirimler
legacy, _ = archive.parse_folder("data/kap", kind="legacy")       # 2009–2016 MT_<KOD>.xls dosyaları
q = panel.quarterly_panel(pd.concat([items.from_legacy(legacy), items.from_html(html)]))
```

Bu çalışmanın 2016 öncesi finansalları ve 2022'ye kadarki fiyatları zaten bu kamu kaynaklarından geliyordu. Ticari kaynaktan gelen kısımlar şunlar: 2016 sonrası nakit, amortisman ve holding finansalları, 2023 sonrası fiyatlar ve sermaye olayları. Bu kısımların bistpanel ile yeniden üretimi [#1](https://github.com/onuryuksel17/bist-temettu-testi/issues/1) numaralı issue'da takip ediliyor. Sermaye olayları ve temettüler için bistpanel 0.4 doğrulanmış tarih ister (`actions.DividendEvent`, `actions.CapitalEvent`). KAP duyurularından bu takvimi çıkarmak açık bir iştir.

## Çalıştırma

Gereken dosyalar ve biçimleri [`docs/VERI.md`](docs/VERI.md) dosyasında.

Veri `data/` ve `work/` altına konduktan sonra, deponun kökünden sırasıyla:

```bash
pip install -r requirements.txt
python analiz/prices.py data data/bulten_parquet work
python analiz/fund.py data work
python analiz/validate.py
python analiz/run_all.py      # 15–20 dakika
python analiz/export.py
```

## Uyarı

Bu çalışma araştırma amaçlıdır; **yatırım tavsiyesi değildir.** Geçmiş getiriler gelecekteki getirileri garanti etmez. Portföylerdeki hisseler, yalnızca geçmiş tarihlerde mekanik bir taramanın seçtiği hisselerdir.

## İlgili projeler

- [bistpanel](https://github.com/onuryuksel17/bistpanel): Borsa İstanbul bültenleri ve KAP'tan şirket paneli
- [qmj-bist](https://github.com/onuryuksel17/qmj-bist): *Quality Minus Junk* faktörünün Borsa İstanbul replikasyonu
- [tms29](https://github.com/onuryuksel17/tms29): TMS 29 enflasyon düzeltmesi
- [awesome-bist](https://github.com/onuryuksel17/awesome-bist): BIST veri kaynakları listesi

## Lisans

Kod ve depodaki toplu sonuç tabloları [MIT](LICENSE) lisanslıdır. Bu lisans, çalışmada kullanılan üçüncü taraf verileri üzerinde hak vermez.

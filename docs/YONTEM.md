# Yöntem

_Çalışma 3 Aralık 2026'da yapıldı; son veri Ekim 2026 sonu._

## Test edilen önerme
Uzun süren düşüş/yatay dönemlerde ucuzlamış kaliteli şirketlerden kurulan bir temettü portföyünde getirinin ne kadarı **çarpan toparlanmasından bağımsız olarak nakit** (temettü) şeklinde geri gelir? Bu "kesinleşmiş kısım", fiyatın piyasaya bağlı kısmına karşı ne kadar koruma sağlar?

```
Bugünkü değer = Σ Dₜ·DF(t)        +   P_T·DF(T)
                kesinleşmiş kısım      piyasaya bağlı kısım
```

## Tasarım kararları
- **Dönemler:** Ana test 2018 kur krizi. Kontrol 2013 sonrası (Gezi + Fed'in parasal sıkılaştırması).
- **Seçim:** Mekanik tarama (asıl), elle seçilen liste (yan karşılaştırma).
- **Evren:** Bankalar ve diğer finansallar hariç. Holdingler dahil olabilir. Kottan çıkanlar evrende kalır.
- **Kriterler:** düşük F/K, düşük FD/FAVÖK, düşük net borç/FAVÖK, makul ÖK kârlılığı, büyüme, serbest nakit akışı.
- **Temettüler:** Üç yöntem ayrı ayrı uygulanacak: (1) hisseye yeniden yatırım, (2) mevduat gibi garanti getiriye yatırım, (3) yatırım yapmadan, alındığı günkü değerin giriş gününe indirgenmesi.

## Bugün 2018'e benziyor mu? (Aralık 2026)

`analiz/snapshot.py` ile hesaplandı; veri `analiz/snapshot_monthly.csv`.
| | Ara 2026 (bugün) | Ara 2018 | Oca 2014 |
|---|---|---|---|
| USD bazlı XU100, 36 aylık zirveden düşüş | −%33 | −%46 | −%43 |
| Zirveden bu yana geçen süre | 30 ay (Haz 2024) | 11 ay (Oca 2018) | 9 ay (Nis 2013) |
| Medyan F/K (kârlı şirketler, panel) | 12,3 (Eki 26) | 7,7 | 14,3 |
| Medyan FD/FAVÖK (Fintables, finans dışı) | 7,4 | 6,6 | — |
| Medyan PD/DD (panel) | 0,86 (Eki 26; Fintables 3 Ara: 0,75) | 1,28 | 1,25 |
| Değer ağırlıklı 12 aylık temettü verimi | %2,1 (Eki 26) | %4,6 | %3,9 |
| 3 aylık mevduat faizi | ~%43 | %23 | %9 |

Notlar:
- PD/DD bugün 2009'dan beri en düşük seviyede, ama TMS 29 (enflasyon muhasebesi) özkaynakları büyüttüğü için 2023 öncesiyle doğrudan karşılaştırılamaz.
- 36 aylık USD zirvesinden %30'u aşan uzun epizotlar: 2008/08–2009/11 (16 ay), 2015/02–2017/04 (27 ay), **2018/05–2021/03 (35 ay)**, 2026/10'dan bu yana devam eden epizot.
- Bugün USD bazındaki düşüş ve FD/FAVÖK açısından 2018'e benziyor. **Temettü verimi açısından benzemiyor:** başlangıçtaki temettü yastığı 2018'e göre çok daha ince (verim/mevduat oranı 0,05; 2018'de 0,20).

## Yöntem
**Girişler**
- Ana dönem: baz giriş 31.12.2018 (çöküşten ~4 ay sonra; bugünkü konuma benzer). Kademeli girişler: 2018/08–2019/05 arası her ay sonu.
- Kontrol: baz giriş 31.01.2014. Kademeli girişler: 2013/08–2014/03. Ek giriş: 2015/09.
- Ufuklar: 1, 3, 5, 7 ve 10 yıl, bir de bugüne kadar.

**Tarama** (yalnız giriş tarihine kadar yayımlanmış finansallar kullanılır)
- Eşik filtreleri:
  - Son 3 mali yılın her birinde net kâr > 0
  - FAVÖK > 0
  - Son 3 yıllık toplam serbest nakit akışı (İFNA − capex) > 0
  - Net borç/FAVÖK < 2,5
  - Son 5 yılın en az 3'ünde nakit temettü
  - Likidite: son 3 ay medyan günlük işlem hacmi evrenin alt %30'unda olmamalı
- Sıralama, eşit ağırlıklı sıra-z skoru:
  - Ucuzluk: F/K, FD/FAVÖK, serbest nakit akışı verimi
  - Kalite: ROE, net borç/FAVÖK, 3 yıllık USD bazlı satış ve hisse başı kâr büyümesi
- Portföy: ilk 15 hisse, eşit ağırlık, al ve tut. Duyarlılık için 10 ve 20 hisselik sürümler.

**Karşılaştırma grupları**
- A: Kaliteli ve ucuz temettü hisseleri
- B: Yalnız en yüksek temettü verimi
- C: Ucuz ama temettü vermeyen hisseler
- D: Piyasa (evrenin değer ağırlıklı toplam getirisi ve XU100)
- E: Mevduat
- F: USD

**Nakit akışı motoru**
- Başlangıçta 100 TL; adetler ham fiyattan hesaplanır.
- Bedelsiz artırım: adet artar.
- Bedelli artırım: katılınır, ödenen tutar negatif nakit akışı sayılır. Böylece net hissedar getirisi = temettü − bedelli.
- Temettüden stopaj düşülür: 2021/12 öncesi %15, 2021/12–2024/12 arası %10, sonrası %15 (**doğrulanacak**).
- Birleşmede pay değişim oranıyla devralan şirkete geçilir. Diğer kottan çıkışlarda son fiyattan nakde dönülür.

**Temettünün üç değerlendirme yöntemi**
1. Hisseye yeniden yatırım (toplam getiri).
2. Mevduatta biriktirme (gerçekleşmiş 3 aylık mevduat zinciri). T anındaki kasa değeri.
3. Yalnız indirgeme: Σ Dₜ·DF(t). DF şu bazlarda hesaplanır: (a) TL mevduat zinciri, (b) TÜFE (reel), (c) USD (Dₜ/USDTRYₜ, ABD T-bill ile).

Not: 2. yöntemin T anındaki değeri mevduat zinciriyle bugüne indirgenince 3a ile birebir aynı çıkar.

**Ölçümler**
- Temettü geri ödeme oranı: PV(temettüler, 0→T) / yatırım. Ayrıca %50 ve %100'e ulaşma süresi.
- Kesinleşmiş pay: PV(temettüler) / (PV(temettüler) + PV(çıkış değeri)).
- "Çarpan düzelmeseydi" senaryosu: çıkış değeri = T anındaki kâr/FAVÖK × giriş çarpanı. Bir de bunun %30 aşağısı.
- Maksimum düşüş ve toparlanma süresi: temettü dahil ve hariç, reel ve USD bazında.
- Portföy temettüsünün reel ve USD bazında büyümesi; temettü kesintisi/atlama sayısı.
- Shiller tipi grafik: fiyat ile gerçekleşen temettülerin indirgenmiş değeri yan yana.

**Hipotezler** (sonuca bakmadan sabit)
- H1: A, kriz ve yatay dönemde piyasadan daha az kaybettirir.
- H2: Çarpan düzelmese bile 5 yılda reel PV(temettü) ana paranın anlamlı bir kısmını geri getirir.
- H3: A'nın reel hisse başı temettüsü kriz sonrasında artar.
- H4: A, C'ye göre daha az düşer ve daha hızlı toparlanır.

## Bulgular
- Motor doğrulaması (`analiz/validate.py`): QMJ toplam getiri zinciriyle medyan fark %1.
- Ana bulgular (reel, TÜFE ile giriş gününe):
  - Temettülerin bugünkü değeri / ana para:
    - 2018: A %46, B %106, C %7
    - 2014: A %80, B %91, C %19
    - 5 yılda: 2018 A %41, B %65; 2014 A %36, B %31
  - Kademeli girişlerde 5 yıllık medyan (2018: 2018/08–2019/05 ay sonları; 2014: 2013/08–2014/03 ve 2015/09):
    - 2018: A %34 (aralık 27–41), B %54 (39–67)
    - 2014: A %31 (26–36), B %26 (18–31)
  - Çarpan sabit kalsaydı 7. yılda: 2018 A %60, bunun 45 puanı temettü; B %166.
  - Bugüne kadar toplam reel getiri (yeniden yatırımlı):
    - 2018: A +%21, B +%122, C +%73, piyasa +%74, mevduat −%27, dolar +%3
    - 2014: A +%132, B +%154, C +%265, piyasa +%99 (denetim düzeltmeleri sonrası)
  - İlk 36 ayın en büyük reel düşüşü:
    - 2018: A −%27, B −%29, C −%38, piyasa −%21
    - 2014: A −%12, C −%11, piyasa −%17
- Bilinen sınırlamalar: 2014 sonuçlarını HEKTS domine ediyor (2024 bedelli artırımı temettü PV'sini eksiye çekmesin diye temettü ve bedelli ayrı raporlandı). Son veri Ekim 2026 sonu.

## FAVÖK tanımı sorunu ve güncel tarama (Aralık 2026)
- **Bulunan tanım sorunu: backtest'teki FAVÖK = "finansman öncesi faaliyet kârı + amortisman".** Bu tanım yatırım gelirlerini ve iştirak kârını içeriyor; örneğin AYGAZ'ı olduğundan ucuz gösteriyor. Bugünkü taramada Fintables'ın operasyonel FAVÖK'ü de denendi: A'nın 15 hissesinin 12'si aynı kaldı. Geçmiş taramalar henüz operasyonel FAVÖK'le yeniden çalıştırılmadı.
- Giriş temettü verimleri:
  - Bugün: A %4,3 (operasyonel FAVÖK) veya %5,5 (geniş tanım), B %11,1
  - 2018: A %9,6, B %14,0
  - 2014: A %7,3, B %10,6
- Reel mevduat getirisi (3 aylık mevduat / yıllık TÜFE): bugün ~%10, 2018 ~%2,4, 2014 ~%1,2.

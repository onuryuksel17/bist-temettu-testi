# Yapay zekâ destekli kod incelemesi

Yayından önceki incelemede yapay zekâ kullanıldığı kayıtlıdır; ilk incelemeyi yapan kişinin adı ve kullandığı araç belgelenmemiştir. Bu açıklamayı dot (GPT-6.2 Astra) güncelledi; bu, bağımsız bir mali denetim veya araştırmanın yeniden üretimi değildir. İlk incelemede şu konular ele alındı: ileriye bakma hatası, hayatta kalan yanlılığı, kurumsal işlemler, stopaj, indirgeme matematiği, fiyat zinciri ve sonuçların nakit akışlarından bağımsız olarak yeniden hesaplanması. İlk incelemenin notu aşağıda korunmuştur.

## Uygulanan düzeltmeler

- **1:** Aynı gün bedelli + bedelsiz artık toplanıyor. Geri alınan payların itfası, dışarıdaki yatırımcının pay adedini düşürmüyor.
- **2:** 2023 sonrası türetilmiş fiyatlar Ekim 2026 kapanışına sabitlendi.
- **3:** Motor, yedi eski kod için `MERGE_RATIO_OFFICIAL` tablosunda resmî pay değişim oranı olarak kayıtlı değerleri kullanıyor. KILER → CRFSA ve DYHOL → DOHOL yalnızca devralan eşlemesi. Eşleme var ama tabloda oran yoksa hedefin son işlem günü kapanışı, devralanın o günkü veya daha önceki son kapanışına bölünüyor. Bu fiyat oranı resmî değişim oranı değil.
- **4:** Mevduat hesabında gün kesri düzeltildi. Mevduat kovası ile mevduatla indirgeme artık birebir aynı (oran 1,0000).
- **6.1:** Giriş tarihindeki yayın tarihi (PIT) kontrolü düzeltildi.

Etkisi: portföy seçimleri ve temettü rakamları değişmedi. 2014 portföylerinin bugüne kadarki toplam reel getirisi A'da +%162'den +%132'ye, B'de +%187'den +%154'e indi. 2018 rakamları en fazla birkaç puan değişti.

## Uygulanmayanlar

- **5 (FAVÖK tanımı):** Denetime göre etkisi küçük. README'deki sınırlamalarda belirtildi.
- **6.2 (12 kottan çıkan şirketin eksik kayıtları):** Kontrol edilmedi.
- **2b (piyasa getiri serisinde temettünün çift sayılması):** Yalnız piyasa kıyas serisini etkiliyor.

Aşağıdaki satır numaraları düzeltmelerden **önceki** koda aittir.

---

Bu dosya, mevcut hiçbir proje dosyası değiştirilmeden hazırlanmış teknik düzeltme önerilerini içerir. Bulgular önem derecesine göre sıralanmıştır.

---

## 1. [KRİTİK] Aynı gün bedelli + bedelsiz çarpım hatası ve geri alınan pay itfası (`analiz/engine.py`)

### Sorun
1. `analiz/engine.py` satır 54–59'da aynı gün hem bedelli (`r.rights > 0`) hem bedelsiz (`r.bonus != 0`) sermaye artırımı olduğunda oranlar mevcut pay adedine **toplamsal** (`1 + rights + bonus`) yerine **çarpımsal** (`(1 + rights) * (1 + bonus)`) uygulanıyor.
   - BIST'te eşzamanlı bedelli + bedelsiz artırımlarda iki oran da mevcut ödenmiş sermaye üzerinden hesaplanır (ör. `analiz/screen.py` satır 57 ve 74'te doğru biçimde `1 + bonus + rights` yazılmıştır).
   - Etkisi: `2014-01` A ve B portföylerinde `HEKTS` pay adedi **+%80,7** (`200,85x` vs gerçek `111,13x`), `EGSER` pay adedi **+%58,3** (`15,20x` vs gerçek `9,60x`) şişiyor. `2014 A` net temettü+bedelli PV'si gerçekte **+%21,0** iken **−%9,9** görünüyor; `V_drip` reel getirisi **30,6 puan** fazla çıkıyor.
2. `analiz/engine.py` satır 58–59'da `b < 0` ve `split == 1.0` olan geri alınan payların itfası yoluyla sermaye azaltımları (ör. `ALARK 2026-04-29`, `b = -0.041379, split = 1.0`) dışarıdaki yatırımcının pay adedini azaltıyormuş gibi işleniyor.

### Önerilen Düzeltme (`analiz/engine.py` satır 53–59)
```python
                    for _, r in g.iterrows():
                        if r.rights > 0:
                            pay = n * r.rights * 1.0
                            cfs.append((d, "rights", -pay, -pay, code)); month_net -= pay
                        # Geri alinan pay itfasi (split == 1.0 ve yalniz b < 0) dis yatirimcinin payini azaltmaz
                        bonus_eff = 0.0 if (r.bonus < 0 and r.rights == 0 and abs(r.split - 1.0) < 1e-6) else r.bonus
                        if r.rights > 0 or bonus_eff != 0:
                            n *= (1 + r.rights + bonus_eff)
```

*(Ek iyileştirme: primli bedelli artırımlar için `ca_all.csv`'ye rüçhan kullanım fiyatı sütunu eklenip `1.0` yerine kullanılması.)*

---

## 2. [YÜKSEK] 2023+ sentetik ham fiyat ölçek hatası (`analiz/common.py`)

### Sorun
`analiz/common.py` satır 82–100'de `r = r * (1 + ret) / s` zinciri `bulten` 2022-12 fiyatından başlatılıyor. Ancak `me_monthly.csv` içinde `1 + ret = (me_raw_t / me_raw_{t-1}) * ca_all.split_t` olduğundan `s` cebirsel olarak sadeleşiyor ve formül `r_t = bulten_202212 * (me_raw_t / me_raw_202212)` sonucunu veriyor.
- `me_monthly.raw` 2022-12'de bazı hisselerde `A` çarpanı kaynaklı sapma içerirken, son ay `2026-10`'da `A = 1,0` olduğu için `me_monthly.raw` gerçek BIST kapanışıdır.
- Bu nedenle 2022-12'deki `A` hatası sabit bir ölçek hatası olarak 2026-10'a taşınıyor (`DOAS` −%9,5, `ISDMR` −%6,8, `PSDTC` +%11,5, `INDES` +%7,1, `TTRAK` +%6,8). `pv_divonly` etkilenmese de `V_price` ve 2023+ DRIP yeniden yatırım adetleri etkileniyor.
- Ayrıca `me_monthly.ret` bazı temettü aylarında (ör. `TTRAK 2022-03`, `VESBE 2022-06`, `AYGAZ 2020-03`, `DOAS 2023-08`) temettü çarpanını çift saydığı için `market_series` (`engine.py:157-170`) ve `validate.py` karşılaştırmasında sapma yaratıyor.

### Önerilen Düzeltme
1. **En temiz çözüm**: 2023–2026/10 döneminin gerçek ham (düzeltilmemiş) BIST ay sonu kapanışlarını doğrudan Fintables / BIST günlük verisinden çekip `px_m.parquet` içine eklemek (sentetik türetmeyi kaldırmak).
2. **Mevcut veriyle acil düzeltme (`analiz/common.py` satır 82–101)**: `me_monthly.p` Fintables'ın düzeltilmiş kapanışı ve `2026-10`'da `A = 1,0` (ham fiyat) olduğu için, 2023+ ham fiyatları `2022-12`'den ileri değil `2026-10`'dan geriye `ca_all.split` (doğrulanmış kurumsal işlem çarpanları) veya doğrudan `me_monthly.raw` (en azından `ym >= 202301` için `bulten_202212 / me_raw_202212` ölçek hatası taşımadan) ile kurmak; ancak öncesinde `me_monthly.A` ile `ca_all.split` uyumsuzluğu bulunan ~%20 hissenin (DOAS, TTRAK, PSDTC, INDES vb.) 2023–2026 temettü kayıtlarını Fintables `hisse_senedi_temettuler` ile eşitlemek.

---

## 3. [ORTA] Resmi SPK birleşme değişim oranları ve dönüşüm ayı olayları (`analiz/common.py`, `analiz/engine.py`)

### Sorun
1. `analiz/engine.py` satır 27–31'deki `merge_ratio`, resmi SPK/KAP pay değişim oranı yerine son işlem günü fiyat oranını (`pt / a.close`) kullanıyor.
   - `BOLUC → OYAKC` −%13,37 (`0,83161` vs `0,95993`), `UNYEC → OYAKC` −%12,83 (`0,93058` vs `1,06749`), `TRKCM → SISE` −%3,22, `SODA → SISE` −%2,25, `DENCM → SISE` +%176,20 (`0,91393` vs `0,33089`).
2. `analiz/engine.py` satır 63–66'da dönüşüm `ym` ayında yapıldığında devralan şirketin o ay içindeki (birleşme sonrası) kurumsal işlemleri atlanıyor; ayrıca ay ortasında kapanan hisselerde (ör. 20.05.2020) ay sonu değerlemesi kapanış gününün eski fiyatıyla kalıyor.

### Önerilen Düzeltme
1. `analiz/common.py`'ye resmi KAP/SPK değişim oranları sözlüğü eklemek:
```python
MERGE_RATIO_OFFICIAL = {
    "TRKCM": 0.67615,
    "ANACM": 0.88239,
    "SODA":  1.15997,
    "DENCM": 0.33089,
    "ASLAN": 6.16545574,
    "BOLUC": 0.95992901,
    "UNYEC": 1.06748908,
}
```
2. `analiz/engine.py`'de `merge_ratio` fonksiyonunun öncelikle `MERGE_RATIO_OFFICIAL` tablosunu kullanmasını, ayrıca hedef hissenin son işlem günü `dt` bulunduğunda dönüşümün **aynı ay içinde (`dt <= m1`)** gerçekleşip `dt`'den sonra `acq` hissesinde oluşan kurumsal işlemlerin de işlenmesini sağlamak.

---

## 4. [ORTA] Mevduat kovası (`bucket_dep`) ile mevduat indirgemesi (`df_at`) zamanlama tutarlılığı (`analiz/engine.py`)

### Sorun
`TEMETTU_PLAN.md:93`, `bucket_dep[T] / g_tl[T]` ile `pvdiv_tl[T] + pvexit_tl[T]` değerlerinin birebir aynı çıkacağını belirtiyor. Ancak:
- `df_at("tl")` (`engine.py:96-98`) gün içi kesir `frac = d.day / d.days_in_month` kullanırken,
- `bucket_dep` (`engine.py:137`) ay içindeki nakit akışlarını ay sonunda ekleyip o ayda 0 faiz işletiyor.
Bu nedenle iki seri arasında %0,4–%1,8 tutarlılık sapması oluşuyor.

### Önerilen Düzeltme (`analiz/engine.py` satır 129–139)
Ay içi her nakit akışına ay sonuna kadar kalan `(1 - frac)` gün oranında mevduat faizi işletilerek iki yöntem matematiksel özdeşliğe kavuşturulabilir:
```python
    cf_act = CF[CF.kind.isin(["div", "rights", "exit"])].copy()
    cf_act["rem"] = 1.0 - cf_act.date.dt.day / cf_act.date.dt.days_in_month
    cf_act["rf"] = cf_act.ym.map(m.rf)
    cf_act["eom_net"] = cf_act.net * (1.0 + cf_act.rf) ** cf_act.rem
    flows_eom = cf_act.groupby("ym").eom_net.sum().reindex(m.index).fillna(0.0)
    # Dongude: b = b * (1 + r) + flows_eom[ym]
```
*(Alternatif olarak, ay sonu konvansiyonunda kalınmak istenirse `df_at("tl")` içinde `frac = 1.0` yapılabilir.)*

---

## 5. [ORTA] Operasyonel FAVÖK tanımı (`analiz/fund.py`, `analiz/screen.py`)

### Sorun
`analiz/fund.py:106` `F["ebitda"] = F.eb + F.dp` tanımı `Finansman Öncesi Faaliyet Kârı` kullandığı için yatırım faaliyetlerinden gelirleri, özkaynak yöntemiyle değerlenen iştirak kârlarını ve diğer faaliyet kur farkı gelirlerini FAVÖK'e dahil ediyor.
- 2018-12 Portföy A'da 15/15 hisse aynı kalsa ve 2014-01 Portföy A'da 14/15 hisse aynı kalsa da (`ECILC → TKFEN`, 5y PV etkisi −1,9 puan), **Portföy C** (2018'de `METRO`, `VANGD`, `DOHOL`, `HURGZ`) ve **bugünkü tarama** (12/15) belirgin biçimde etkileniyor.

### Önerilen Düzeltme
- **2016+**: Fintables gelir tablosundan `Brüt Kâr + Genel Yönetim + Pazarlama + Ar-Ge + Amortisman` (Fintables operasyonel FAVÖK) çekilip `fund_q.parquet` içine `ebitda_op` olarak eklenmeli ve `screen.py`'de kullanılmalı.
- **2009–2016**: Mevcut `data/isy_raw/raw/*.json` içindeki `3H` (Net Faaliyet Kârı) + `dp` ile operasyonel FAVÖK doğrudan hesaplanabiliyor; eksik kalan az sayıdaki şirkette `kap_items.parquet` ile tamamlanmalı.

---

## 6. [DÜŞÜK] Savunmacı PIT ve kottan çıkan veri temizliği (`analiz/screen.py`, `analiz/common.py`)

1. `analiz/screen.py:38`: `old = F[(F.k == k) & (F.q == q3)]` yerine `old = fk[fk.q == q3]` yazılarak 3 yıl önceki çeyrek için de `pbd <= Ed` garantilenmeli.
2. `analiz/common.py:29-42`: `data/ext/dl_events.csv` (ve kottan çıkanların KAP nakit temettü kayıtları) `load_ca()` içine entegre edilerek `ca_all.csv`'de kaydı olmayan 12 kottan çıkan şirketin temettü/sermaye geçmişi tamamlanmalı.
3. `analiz/common.py:7-10`: `KCHOL` ve `SAHOL`'un neden evrende olmadığı (banka iştirakli finansal holding dışlaması ise `EXCLUDE` listesine yazılıp belgelenmesi) açıkça kodlanmalı.

# Veri

Veri bu depoda **yok**. Bir kısmı ticari kaynaklardan (Fintables, İş Yatırım) geldiği için yeniden dağıtılamıyor. Kodu çalıştırmak için aşağıdaki dosyaları kendiniz oluşturup deponun köküne `data/` ve `work/` olarak koymanız gerekir. Her iki klasör de `.gitignore` ile dışarıda tutulur.

Borsa İstanbul günlük bültenleri ve KAP mali tabloları için [bistpanel](https://github.com/onuryuksel17/bistpanel) kullanılabilir. TÜFE serisi (`analiz/tufe_evds.csv`, TCMB EVDS `TP.FG.J0`) depoda var.

## Beklenen klasör yapısı

```
data/
  bt_long/      me_monthly.csv, ca_all.csv, fx_monthly.csv, panel_q.csv, univ.csv, mkt_xu100.csv
  ext/          dl_meta.csv, dl_px_monthly.csv, dl_events.csv, panel_isy.csv
  bulten_parquet/  bist_gunluk_hisse_2008_2015H1.parquet, bist_gunluk_hisse_2015H2_2022.parquet
  isy_raw/      İş Yatırım mali tablo JSON'ları (2008–2016)
work/
  fin_cash_da.csv           nakit ve TTM amortisman (Fintables)
  hold_inc.csv, hold_bal.csv, hold_bal2.csv   holding finansalları 2016+ (Fintables)
  hold_px.csv               holding ay sonu fiyatları 2022/12–2026/10 (Fintables)
```

`prices.py` ve `fund.py`, `work/` altına ara dosyaları (`px_m.parquet`, `fund_q.parquet`) üretir.

## Envanter


| İhtiyaç | Kaynak | Kapsam | Durum |
|---|---|---|---|
| Aylık ham ve düzeltilmiş fiyat, pay adedi, piyasa değeri | `bt_long/me_monthly.csv` | 2008–2026/10, kottan çıkanlar dahil | hazır |
| Günlük ham fiyat (kottan çıkanlar dahil) | `bist_gunluk_hisse_*.parquet` (bülten) | 2008–2022 | hazır (pyarrow gerekli) |
| Temettü, bedelsiz, bedelli | `bt_long/ca_all.csv` (`div` = nominalin %'si, yani hisse başı brüt TL × 100) | 2005–2026/10, yaşayan şirketler | hazır |
| Temettü (ikinci kaynak, brüt ve net) | Fintables `hisse_senedi_temettuler` | 1996+ | çapraz kontrol için |
| Kottan çıkanların temettü ve sermaye olayları | `ext/dl_events.csv`, KAP nakit akışı; 2015/11+ için bülten `ca`/`ref` | kısmi | **tamamlanacak** |
| Çeyreklik bilanço/gelir (PIT, yayın tarihli) | `bt_long/panel_q.csv` | 2008–2026 | hazır |
| Nakit, finansal borç, amortisman (FAVÖK için) ≤2016 | İş Yatırım ham JSON (`data/isy_raw`) | 2008–2016 | hazır, işlenecek |
| Aynı kalemler 2016+ (ayrıca İFNA, capex, ödenen temettü) | Fintables finansal tablo kalemleri | 2016+ | sorgu ile çekilecek |
| Holdingler | KAP dönem zip'leri (tüm şirketler) + Fintables | 2009–2022 / 2016+ | **çekilecek** |
| Tarihsel çarpanlar | Fintables `hisse_senedi_tarihsel_carpanlar` | 2016/07+ | hazır; öncesi panelden hesaplanır |
| USDTRY, 3 aylık mevduat, ABD 3 aylık T-bill | `bt_long/fx_monthly.csv` | 2004/12–2026/10 | hazır |
| TÜFE | EVDS TP.FG.J0 (`analiz/tufe_evds.csv`) | 2011/12–2026/01 | 2026/02+ yeni baz serisiyle **zincirlenecek** |
| XU100 | `bt_long/mkt_xu100.csv` + Fintables | 2005–bugün | hazır |

"""Fintables veri_sorgula cikti dosyalarini (tool-results/*.txt) tabloya cevirir.
Kullanim: python parse_fin.py <cikti.csv> <dosya1> [<dosya2> ...]
Her dosyadaki row_count ile ayrisan satir sayisini karsilastirir (sessiz kesilme kontrolu)."""
import json, sys, io
import pandas as pd

def parse(path):
    txt = open(path, encoding="utf-8").read()
    try:
        obj = json.loads(txt)
    except json.JSONDecodeError:
        obj = json.loads(txt[txt.index("{"):])
    if isinstance(obj, list):
        obj = json.loads(obj[0]["text"])
    tab = obj["table"]
    lines = [l for l in tab.split("\n") if l.startswith("|")]
    hdr = [h.strip() for h in lines[0].strip("|").split("|")]
    rows = []
    for l in lines[2:]:
        rows.append([c.strip() for c in l.strip().strip("|").split("|")])
    df = pd.DataFrame(rows, columns=hdr)
    df = df.replace("", None)
    rc = obj.get("row_count")
    if rc is not None and rc != len(df):
        print(f"UYARI {path}: row_count={rc} ayristirilan={len(df)}")
    return df

if __name__ == "__main__":
    out = sys.argv[1]
    dfs = [parse(p) for p in sys.argv[2:]]
    df = pd.concat(dfs, ignore_index=True)
    if "pad" in df.columns:
        df = df.drop(columns="pad")
    df.to_csv(out, index=False)
    print(out, df.shape, "benzersiz k:", df.iloc[:, 0].nunique())

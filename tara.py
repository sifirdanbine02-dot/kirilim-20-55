import json
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

import pandas as pd
import borsapy as bp

PERIYOTLAR = [20, 55]
ATR_GUN = 20
TZ = ZoneInfo("Europe/Istanbul")
SIMDI = datetime.now(TZ)

# Hisse listesi hisseler.txt dosyasından okunur
with open("hisseler.txt", encoding="utf-8-sig") as f:
    HISSELER = sorted(set(f.read().upper().replace(",", " ").split()))

sonuc = {str(n): [] for n in PERIYOTLAR}
hatalar = []

for kod in HISSELER:
    try:
        df = bp.Ticker(kod).history(period="1y", interval="1d")
        df = df[["High", "Low", "Close"]].dropna()
        if len(df) < max(PERIYOTLAR) + 2:
            print(kod, "yeterli veri yok, atlandı")
            continue

        onceki = df["Close"].shift(1)
        tr = pd.concat([df["High"] - df["Low"],
                        (df["High"] - onceki).abs(),
                        (df["Low"] - onceki).abs()], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1 / ATR_GUN, adjust=False).mean().iloc[-1]

        fiyat = float(df["Close"].iloc[-1])
        son_tarih = df.index[-1].date()
        canli = son_tarih == SIMDI.date() and SIMDI.time() < dtime(18, 20)

        for n in PERIYOTLAR:
            # bugün hariç, önceki n günün en yükseği
            seviye = df["High"].rolling(n).max().shift(1)
            ustunde = df["Close"] > seviye

            # kesintisiz üstte kapanışın başladığı ilk gün
            kirilim_tarihi = None
            if ustunde.iloc[-1]:
                i = len(df) - 1
                while i > 0 and ustunde.iloc[i - 1]:
                    i -= 1
                kirilim_tarihi = df.index[i].date().isoformat()

            sonuc[str(n)].append({
                "hisse": kod,
                "fiyat": round(fiyat, 2),
                "seviye": round(float(seviye.iloc[-1]), 2),
                "atr": round(float(atr), 2),
                "atr_yuzde": round(float(atr) / fiyat * 100, 2),
                "kirildi": bool(ustunde.iloc[-1]),
                "yeni": bool(ustunde.iloc[-1] and not ustunde.iloc[-2]),
                "kirilim_tarihi": kirilim_tarihi,
                "tarih": son_tarih.isoformat(),
                "canli": bool(canli),
            })
    except Exception as e:
        hatalar.append(kod)
        print(kod, "hata:", e)

if not sonuc["20"]:
    raise SystemExit("Hiç veri alınamadı, veri.json değiştirilmedi")

# en yeni kırılan en üstte; aynı gün olanlar alfabetik, kırılmayanlar en altta
for liste in sonuc.values():
    liste.sort(key=lambda h: h["hisse"])
    liste.sort(key=lambda h: h["kirilim_tarihi"] or "", reverse=True)

with open("veri.json", "w", encoding="utf-8") as f:
    json.dump({"guncelleme": SIMDI.strftime("%d.%m.%Y %H:%M"),
               "hatalar": hatalar, "sonuc": sonuc}, f, ensure_ascii=False, indent=1)

print(len(sonuc["20"]), "hisse tarandı,", len(hatalar), "hata")

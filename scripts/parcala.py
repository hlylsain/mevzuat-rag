"""
Hedef kanunları madde bazında parçalara (chunk) böler.

Çalıştırma (proje klasöründen, önce veri_kesif.py çalışmış olmalı):
    python scripts/parcala.py
"""

import json
import re
from collections import Counter
from pathlib import Path

GIRDI = Path("data/processed/hedef_kanunlar.jsonl")
CIKTI = Path("data/processed/chunks.jsonl")

# mevzuat.gov.tr'deki son madde numaraları (yürütme maddesi dahil)
BEKLENEN_MADDE_SAYISI = {6098: 649, 4857: 121, 6502: 84, 6698: 33}

# İnceleyeceğimiz örnek parçalar
ORNEK_IDLER = ["6098-m344", "4857-m17", "1475-m14", "6698-m11"]

# "MADDE 344 –", "Madde 17 –", "GEÇİCİ MADDE 1 –", "Ek Madde 2 –" başlıklarını yakalar
BASLIK_DESENI = re.compile(
    r"(?:\b(?P<tur>GEÇİCİ|Geçici|EK|Ek)\s+)?"
    r"\b(?:MADDE|Madde)\s+(?P<no>\d+)\s*[-–—]"
)

# "(Ek: 6/2/2014-6518/57 md.)", "(Değişik: ...)", "(Mülga: ...)" notlarını yakalar
DEGISIKLIK_DESENI = re.compile(r"\((?:Ek|Değişik|Mülga)[^()]{0,150}\)")

URL_NO_DESENI = re.compile(r"MevzuatNo=(\d+)")


def oku(yol: Path) -> list[dict]:
    with yol.open(encoding="utf-8") as f:
        return [json.loads(satir) for satir in f]


def url_numarasi(url: str) -> int | None:
    eslesme = URL_NO_DESENI.search(url or "")
    return int(eslesme.group(1)) if eslesme else None


def madde_turu(tur: str | None) -> str:
    if tur is None:
        return "normal"
    if tur.startswith("G"):
        return "gecici"
    return "ek"


def parcala(kanun: dict) -> tuple[list[dict], int]:
    """Bir kanunu maddelerine böler. (parçalar, atlanan tekrar sayısı) döndürür."""
    kanun_no = url_numarasi(kanun["url"])
    metin = kanun["text"]
    basliklar = list(BASLIK_DESENI.finditer(metin))
    if not basliklar:
        return [], 0

    kanun_adi = metin[: basliklar[0].start()].split(" Kanun Numarası")[0].strip()
    kisaltma = {"normal": "m", "gecici": "g", "ek": "e"}

    parcalar = []
    gorulen = set()
    tekrar = 0

    for i, baslik in enumerate(basliklar):
        bitis = basliklar[i + 1].start() if i + 1 < len(basliklar) else len(metin)
        tur = madde_turu(baslik["tur"])
        madde_no = int(baslik["no"])
        parca_id = f"{kanun_no}-{kisaltma[tur]}{madde_no}"

        if parca_id in gorulen:
            tekrar += 1
            continue
        gorulen.add(parca_id)

        parca_metni = metin[baslik.start(): bitis].strip()
        govde = metin[baslik.end(): bitis].strip()

        parcalar.append({
            "id": parca_id,
            "kanun_no": kanun_no,
            "kanun_adi": kanun_adi,
            "madde_turu": tur,
            "madde_no": madde_no,
            "mulga": govde.startswith("(Mülga"),
            "degisiklik_notlari": DEGISIKLIK_DESENI.findall(govde),
            "karakter": len(parca_metni),
            "metin": parca_metni,
        })

    return parcalar, tekrar


def main():
    kanunlar = oku(GIRDI)
    tum_parcalar = []

    print("=== KANUN BAZINDA ÖZET ===")
    for kanun in kanunlar:
        parcalar, tekrar = parcala(kanun)
        kanun_no = url_numarasi(kanun["url"])
        turler = Counter(p["madde_turu"] for p in parcalar)
        mulga = sum(1 for p in parcalar if p["mulga"])
        normal_en_buyuk = max(
            (p["madde_no"] for p in parcalar if p["madde_turu"] == "normal"), default=0
        )

        print(f"\n{kanun_no} - {parcalar[0]['kanun_adi'] if parcalar else '?'}")
        print(f"  Parça sayısı     : {len(parcalar)}")
        print(f"  Türlere göre     : {dict(turler)}")
        print(f"  Mülga madde      : {mulga}")
        print(f"  Atlanan tekrar   : {tekrar}")
        print(f"  En büyük madde no: {normal_en_buyuk}", end="")
        if kanun_no in BEKLENEN_MADDE_SAYISI:
            beklenen = BEKLENEN_MADDE_SAYISI[kanun_no]
            durum = "✓" if normal_en_buyuk == beklenen else "✗"
            print(f"  (beklenen {beklenen}) {durum}")
        else:
            print()

        tum_parcalar.extend(parcalar)

    uzunluklar = sorted(p["karakter"] for p in tum_parcalar)
    print("\n=== PARÇA UZUNLUKLARI (karakter) ===")
    print(f"  Toplam parça: {len(tum_parcalar)}")
    print(f"  En kısa     : {uzunluklar[0]}")
    print(f"  Medyan      : {uzunluklar[len(uzunluklar) // 2]}")
    print(f"  En uzun     : {uzunluklar[-1]}")

    print("\n=== ÖRNEK PARÇALAR ===")
    sozluk = {p["id"]: p for p in tum_parcalar}
    for parca_id in ORNEK_IDLER:
        p = sozluk.get(parca_id)
        if p is None:
            print(f"\n[{parca_id}] BULUNAMADI")
            continue
        print(f"\n[{parca_id}] {p['kanun_adi']} | {p['karakter']} karakter | mülga={p['mulga']}")
        print(f"  Değişiklik notları: {p['degisiklik_notlari']}")
        print(f"  BAŞI: {p['metin'][:300]}")
        print(f"  SONU: ...{p['metin'][-80:]}")

    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    with CIKTI.open("w", encoding="utf-8") as f:
        for p in tum_parcalar:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"\n{len(tum_parcalar)} parça kaydedildi: {CIKTI}")


if __name__ == "__main__":
    main()
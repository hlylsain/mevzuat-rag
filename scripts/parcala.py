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

# mevzuat.gov.tr'de kontrol edilmiş son madde numaraları (yürütme maddesi dahil)
BEKLENEN_MADDE_SAYISI = {6098: 649, 4857: 122, 6502: 88, 6698: 33}

# İnceleyeceğimiz örnek parçalar
ORNEK_IDLER = ["6098-m344", "4857-m17", "1475-m14", "1475-m15", "6098-m649"]

# Madde başlıkları:
#   "MADDE 344 –"  "Madde 17 -"  "GEÇİCİ MADDE 1 –"  "Ek Madde 2 –"
#   Toplu kaldırılan maddeler: "Madde 15-110- (Mülga: ...)"  "Madde 1-13/E- (Mülga: ...)"
BASLIK_DESENI = re.compile(
    r"(?:\b(?P<tur>GEÇİCİ|Geçici|EK|Ek)\s+)?"
    r"\b(?:MADDE|Madde)\s+(?P<no>\d+)"
    r"(?:\s*-\s*(?P<bitis>\d+(?:/[A-Z])?))?"
    r"\s*[-–—]"
)

# "(Ek: 6/2/2014-6518/57 md.)", "(Değişik: ...)", "(Mülga: ...)" notlarını yakalar
DEGISIKLIK_DESENI = re.compile(r"\((?:Ek|Değişik|Mülga)[^()]{0,150}\)")

# Bir maddenin metninin bittiği yer:
#   - Nokta + boşluk, ama "III. ", "E. ", "1. " gibi numaralandırmalar hariç
#   - ya da değişiklik notunun kapanış parantezi: "... md.) "
METIN_SONU_DESENI = re.compile(r"(?:(?<![IVX\d])(?<!\b[A-Z])\.|\))\s")

# Başlık temizliği: dipnot işaretleri "[3]", numaralandırmalar "II. ", "E. ", "1. ",
# BÜYÜK HARFLİ bölüm adları "ÜÇÜNCÜ BÖLÜM" ve sondaki tek başına sayılar
DIPNOT_DESENI = re.compile(r"\[\d+\]")
NUMARA_DESENI = re.compile(r"\b(?:[IVX]+|[A-Z]|\d+)\.\s")
BOLUM_DESENI = re.compile(r"\b[A-ZÇĞİÖŞÜ]{2,}(?:\s+[A-ZÇĞİÖŞÜ]{2,})+\b")
SONDAKI_SAYI_DESENI = re.compile(r"(?:\s+\d+)+$")

# Bir sonraki maddenin başlığı en fazla bu kadar karakter olabilir
MAKS_BASLIK_UZUNLUGU = 150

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


def ekleri_kes(metin: str, kanun_no: int) -> str:
    """Kanunun sonundaki 'XXXX SAYILI KANUNA İŞLENEMEYEN HÜKÜMLER' gibi ekleri atar."""
    konum = metin.find(f"{kanun_no} SAYILI ")
    return metin[:konum] if konum != -1 else metin


def sondaki_basligi_ayir(metin: str) -> tuple[str, str]:
    """
    Bir parçanın sonuna yapışmış, bir sonraki maddenin başlığını ayırır.
    (temiz metin, sonraki maddenin başlığı) döndürür.
    """
    sonlar = list(METIN_SONU_DESENI.finditer(metin))
    if not sonlar:
        return metin, ""
    son_cumle_bitisi = sonlar[-1].end()
    kuyruk = metin[son_cumle_bitisi:].strip()
    if 0 < len(kuyruk) <= MAKS_BASLIK_UZUNLUGU:
        return metin[:son_cumle_bitisi].strip(), basligi_temizle(kuyruk)
    return metin, ""


def basligi_temizle(baslik: str) -> str:
    """'E. Kira bedeli II. Belirlenmesi 2 [3]' -> 'Kira bedeli Belirlenmesi'"""
    baslik = DIPNOT_DESENI.sub(" ", baslik)
    baslik = NUMARA_DESENI.sub(" ", baslik + " ")
    baslik = BOLUM_DESENI.sub(" ", baslik)
    baslik = SONDAKI_SAYI_DESENI.sub("", baslik.strip())
    return " ".join(baslik.split())


def parcala(kanun: dict) -> tuple[list[dict], int]:
    """Bir kanunu maddelerine böler. (parçalar, atlanan tekrar sayısı) döndürür."""
    kanun_no = url_numarasi(kanun["url"])
    metin = ekleri_kes(kanun["text"], kanun_no)
    basliklar = list(BASLIK_DESENI.finditer(metin))
    if not basliklar:
        return [], 0

    kunye = metin[: basliklar[0].start()]
    kanun_adi = kunye.split(" Kanun Numarası")[0].strip()
    # Künyenin sonunda ilk maddenin başlığı olabilir
    _, ilk_madde_basligi = sondaki_basligi_ayir(kunye)

    kisaltma = {"normal": "m", "gecici": "g", "ek": "e"}
    parcalar = []
    gorulen = set()
    tekrar = 0
    siradaki_baslik = ilk_madde_basligi

    for i, baslik in enumerate(basliklar):
        bitis = basliklar[i + 1].start() if i + 1 < len(basliklar) else len(metin)
        parca_metni = metin[baslik.start(): bitis].strip()

        # Bu parçanın sonundaki yapışık başlık, bir sonraki maddeye ait
        madde_basligi = siradaki_baslik
        if i + 1 < len(basliklar):
            parca_metni, siradaki_baslik = sondaki_basligi_ayir(parca_metni)

        tur = madde_turu(baslik["tur"])
        madde_no = int(baslik["no"])
        parca_id = f"{kanun_no}-{kisaltma[tur]}{madde_no}"

        if parca_id in gorulen:
            tekrar += 1
            continue
        gorulen.add(parca_id)

        govde = metin[baslik.end(): bitis]
        parcalar.append({
            "id": parca_id,
            "kanun_no": kanun_no,
            "kanun_adi": kanun_adi,
            "madde_turu": tur,
            "madde_no": madde_no,
            "madde_araligi": f"{madde_no}-{baslik['bitis']}" if baslik["bitis"] else None,
            "madde_basligi": madde_basligi,
            "mulga": "(Mülga" in govde[:80],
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
        basliksiz = sum(1 for p in parcalar if not p["madde_basligi"])
        normal_en_buyuk = max(
            (p["madde_no"] for p in parcalar if p["madde_turu"] == "normal"), default=0
        )

        print(f"\n{kanun_no} - {parcalar[0]['kanun_adi'] if parcalar else '?'}")
        print(f"  Parça sayısı     : {len(parcalar)}")
        print(f"  Türlere göre     : {dict(turler)}")
        print(f"  Mülga madde      : {mulga}")
        print(f"  Başlığı boş olan : {basliksiz}")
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
        print(f"  Başlık  : {p['madde_basligi']!r}")
        print(f"  Aralık  : {p['madde_araligi']}")
        print(f"  Notlar  : {p['degisiklik_notlari'][:3]}")
        print(f"  BAŞI: {p['metin'][:200]}")
        print(f"  SONU: ...{p['metin'][-80:]}")

    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    with CIKTI.open("w", encoding="utf-8") as f:
        for p in tum_parcalar:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"\n{len(tum_parcalar)} parça kaydedildi: {CIKTI}")


if __name__ == "__main__":
    main()
"""
Ham mevzuat verisini inceler (veri keşfi / EDA) ve hedef kanunları ayıklar.

Çalıştırma (proje klasöründen, önce veri_indir.py çalışmış olmalı):
    python scripts/veri_kesif.py
"""

import json
import re
import statistics
from collections import Counter
from pathlib import Path

GIRDI = Path("data/raw/kanunlar.jsonl")
CIKTI = Path("data/processed/hedef_kanunlar.jsonl")

HEDEF_KANUNLAR = {
    6098: "Türk Borçlar Kanunu",
    4857: "İş Kanunu",
    1475: "İş Kanunu (eski) - kıdem tazminatı m.14",
    6502: "Tüketicinin Korunması Hakkında Kanun",
    6698: "Kişisel Verilerin Korunması Kanunu",
}

# Örnek olarak tam metnini göreceğimiz madde: (kanun no, madde no)
ORNEK_MADDE = (6098, 344)

# "MADDE 344 –" gibi madde başlıklarını yakalayan desen
MADDE_DESENI = re.compile(r"MADDE\s+(\d+)\s*[-–—]")

# URL içindeki "MevzuatNo=6098" kısmını yakalayan desen
URL_NO_DESENI = re.compile(r"MevzuatNo=(\d+)")


def oku(yol: Path) -> list[dict]:
    with yol.open(encoding="utf-8") as f:
        return [json.loads(satir) for satir in f]


def url_numarasi(url: str) -> int | None:
    eslesme = URL_NO_DESENI.search(url or "")
    return int(eslesme.group(1)) if eslesme else None


def main():
    kanunlar = oku(GIRDI)

    # 1. Genel bilgi
    print("=== 1. GENEL BİLGİ ===")
    print(f"Toplam kayıt: {len(kanunlar)}")
    print(f"Alanlar: {list(kanunlar[0].keys())}")

    # 2. Eksik değerler
    print("\n=== 2. EKSİK DEĞERLER ===")
    for alan in kanunlar[0].keys():
        eksik = sum(1 for k in kanunlar if k.get(alan) in (None, ""))
        print(f"  {alan:18} {eksik} eksik")

    # 3. Metin uzunlukları
    print("\n=== 3. METİN UZUNLUKLARI (karakter) ===")
    uzunluklar = [len(k["text"]) for k in kanunlar]
    print(f"  En kısa : {min(uzunluklar):,}")
    print(f"  Medyan  : {int(statistics.median(uzunluklar)):,}")
    print(f"  En uzun : {max(uzunluklar):,}")
    print(f"  Toplam  : {sum(uzunluklar):,}")

    # 4. Tutarlılık: law_number alanı URL'deki numarayla aynı mı?
    print("\n=== 4. TUTARLILIK: law_number ve URL ===")
    uyusmayan = [
        k for k in kanunlar
        if url_numarasi(k["url"]) != k["law_number"]
    ]
    print(f"  Uyuşmayan kayıt sayısı: {len(uyusmayan)}")
    for k in uyusmayan[:5]:
        print(f"    law_number={k['law_number']}  url_no={url_numarasi(k['url'])}")

    tekrar = {
        no: adet
        for no, adet in Counter(url_numarasi(k["url"]) for k in kanunlar).items()
        if adet > 1
    }
    print(f"  Birden fazla kez geçen kanun numarası: {len(tekrar)}")

    # 5. Hedef kanunlar
    print("\n=== 5. HEDEF KANUNLAR ===")
    bulunanlar = []
    for no, ad in HEDEF_KANUNLAR.items():
        eslesen = [k for k in kanunlar if url_numarasi(k["url"]) == no]
        if not eslesen:
            print(f"  ✗ {no} {ad}: BULUNAMADI")
            continue

        kanun = eslesen[0]
        madde_nolari = MADDE_DESENI.findall(kanun["text"])
        print(f"  ✓ {no} {ad}")
        print(f"      Uzunluk         : {len(kanun['text']):,} karakter")
        print(f"      Madde başlığı   : {len(madde_nolari)} adet")
        print(f"      İlk 150 karakter: {kanun['text'][:150]!r}")
        bulunanlar.append(kanun)

    # 6. Örnek madde
    kanun_no, madde_no = ORNEK_MADDE
    print(f"\n=== 6. ÖRNEK: {kanun_no} sayılı kanun, MADDE {madde_no} ===")
    for kanun in bulunanlar:
        if url_numarasi(kanun["url"]) == kanun_no:
            desen = re.compile(rf"MADDE\s+{madde_no}\s*[-–—]")
            eslesme = desen.search(kanun["text"])
            if eslesme:
                print(kanun["text"][eslesme.start(): eslesme.start() + 800])
            else:
                print("  Madde metinde bulunamadı.")

    # 7. Hedef kanunları kaydet
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    with CIKTI.open("w", encoding="utf-8") as f:
        for kanun in bulunanlar:
            f.write(json.dumps(kanun, ensure_ascii=False) + "\n")
    print(f"\n{len(bulunanlar)} hedef kanun kaydedildi: {CIKTI}")


if __name__ == "__main__":
    main()
"""
Arama yöntemlerini dener ve karşılaştırır.

Kullanım (proje klasöründen, önce indeks_olustur.py çalışmış olmalı):
    python scripts/ara.py                          # tüm yöntemleri baseline sorularıyla karşılaştır
    python scripts/ara.py "kiracı kirayı ödemezse"  # kendi sorunla arama (hibrit+atif)
"""

import sys

from arama import AramaMotoru
from baseline import SORULAR

K = 5
YONTEMLER = ["vektor", "bm25", "hibrit", "hibrit+atif"]

# Her baseline sorusunun cevabının bulunduğu madde(ler)
BEKLENEN = {
    1: ["6098-m344"],
    2: ["6098-m350", "6098-m351", "6098-m352", "6098-m315"],
    3: ["4857-m17"],
    4: ["1475-m14"],
    5: ["6502-m48"],
    6: ["6502-m11"],
    7: ["6098-m344"],
    8: ["4857-m17"],
    9: ["6698-m11"],
    10: [],  # tuzak soru: doğru cevap yok
}


def sira_bul(idler: list[str], beklenen: list[str]) -> int | None:
    """Beklenen maddelerden ilkinin kaçıncı sırada olduğunu döndürür (yoksa None)."""
    for sira, parca_id in enumerate(idler, start=1):
        if parca_id in beklenen:
            return sira
    return None


def serbest_arama(motor: AramaMotoru, soru: str):
    sonuc = motor.ara(soru)
    print(f"Soru: {soru}\n")
    if sonuc["atif"]:
        durum = "VAR" if sonuc["atif_var_mi"] else "YOK, böyle bir madde bulunamadı"
        print(f"Atıf yakalandı: {sonuc['atif']} → {durum}\n")
    for sira, parca_id in enumerate(sonuc["idler"], start=1):
        p = motor.sozluk[parca_id]
        print(f"  {sira}. {parca_id:12} {p['madde_basligi'][:50]}")


def karsilastir(motor: AramaMotoru):
    # Tablo başlığı
    print(f"{'Soru':<6}" + "".join(f"{y:>14}" for y in YONTEMLER))
    print("-" * (6 + 14 * len(YONTEMLER)))

    bulunan = {y: 0 for y in YONTEMLER}
    mrr = {y: 0.0 for y in YONTEMLER}
    test_edilen = 0

    for kayit in SORULAR:
        beklenen = BEKLENEN[kayit["id"]]
        satir = f"{kayit['id']:<6}"
        for yontem in YONTEMLER:
            sonuc = motor.ara(kayit["soru"], yontem, K)
            if not beklenen:
                hucre = "atıf yok!" if sonuc["atif_var_mi"] is False else "-"
            else:
                sira = sira_bul(sonuc["idler"], beklenen)
                hucre = f"{sira}." if sira else "✗"
                if sira:
                    bulunan[yontem] += 1
                    mrr[yontem] += 1 / sira
            satir += f"{hucre:>14}"
        if beklenen:
            test_edilen += 1
        print(satir)

    print("-" * (6 + 14 * len(YONTEMLER)))
    print(f"{'R@5':<6}" + "".join(f"{f'{bulunan[y]}/{test_edilen}':>14}" for y in YONTEMLER))
    print(f"{'MRR':<6}" + "".join(f"{mrr[y] / test_edilen:>14.2f}" for y in YONTEMLER))


def main():
    motor = AramaMotoru()
    if len(sys.argv) > 1:
        serbest_arama(motor, " ".join(sys.argv[1:]))
    else:
        karsilastir(motor)


if __name__ == "__main__":
    main()
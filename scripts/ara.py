"""
Vektör aramasını dener.

Kullanım (proje klasöründen, önce indeks_olustur.py çalışmış olmalı):
    python scripts/ara.py                          # baseline sorularıyla test
    python scripts/ara.py "kiracı kirayı ödemezse"  # kendi sorunla arama
"""

import sys

from baseline import SORULAR
from ortak import embed, koleksiyon_ac, mesafeden_benzerlige

K = 5  # kaç sonuç getirilecek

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


def ara(koleksiyon, soru: str, k: int = K) -> list[dict]:
    """Soruya en yakın k parçayı döndürür (mülga maddeler hariç)."""
    vektor = embed([soru])[0]
    sonuc = koleksiyon.query(
        query_embeddings=[vektor],
        n_results=k,
        where={"mulga": False},
    )
    return [
        {
            "id": sonuc["ids"][0][j],
            "baslik": sonuc["metadatas"][0][j]["madde_basligi"],
            "benzerlik": mesafeden_benzerlige(sonuc["distances"][0][j]),
            "metin": sonuc["documents"][0][j],
        }
        for j in range(len(sonuc["ids"][0]))
    ]


def sonuclari_yazdir(sonuclar: list[dict], beklenen: list[str] | None = None):
    for sira, s in enumerate(sonuclar, start=1):
        isaret = "★" if beklenen and s["id"] in beklenen else " "
        print(f"  {isaret} {sira}. {s['id']:12} {s['benzerlik']:.3f}  {s['baslik'][:45]}")


def main():
    koleksiyon = koleksiyon_ac()

    # Kendi sorunla arama
    if len(sys.argv) > 1:
        soru = " ".join(sys.argv[1:])
        print(f"Soru: {soru}\n")
        sonuclar = ara(koleksiyon, soru)
        sonuclari_yazdir(sonuclar)
        print(f"\nEn yakın parçanın başı:\n{sonuclar[0]['metin'][:400]}")
        return

    # Baseline sorularıyla test
    bulunan = 0
    test_edilen = 0
    for kayit in SORULAR:
        beklenen = BEKLENEN[kayit["id"]]
        sonuclar = ara(koleksiyon, kayit["soru"])
        print(f"\n[{kayit['id']}] {kayit['soru']}")
        print(f"  Beklenen: {beklenen or 'yok (tuzak)'}")
        sonuclari_yazdir(sonuclar, beklenen)

        if beklenen:
            test_edilen += 1
            if any(s["id"] in beklenen for s in sonuclar):
                bulunan += 1

    print(f"\n=== Recall@{K}: {bulunan}/{test_edilen} ===")


if __name__ == "__main__":
    main()
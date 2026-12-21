"""
Arama yöntemleri: vektör, BM25, hibrit (RRF) ve doğrudan atıf yakalama.
"""

import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

from ortak import embed, koleksiyon_ac

PARCALAR_DOSYASI = Path("data/processed/chunks.jsonl")
ADAY_SAYISI = 20   # hibrit aramada her yöntemden kaç aday alınacak
RRF_K = 60         # RRF formülündeki sabit
KOK_UZUNLUGU = 5   # BM25'te kelimelerin ilk kaç harfi kullanılacak

# Aramada önemsiz sayılan sık kelimeler
DURAK_KELIMELER = {
    "ve", "veya", "ile", "bu", "bir", "da", "de", "için", "olan", "olarak",
    "her", "en", "ne", "mi", "mı", "mu", "mü", "kadar", "gibi", "daha", "göre",
}

# Kanun adlarından ve kısaltmalarından kanun numarasına
KANUN_KISALTMALARI = {
    "tbk": 6098, "borçlar kanunu": 6098,
    "iş kanunu": 4857,
    "kvkk": 6698, "kişisel verilerin korunması": 6698,
    "tkhk": 6502, "tüketicinin korunması": 6502,
}

# "6098 sayılı"
KANUN_NO_DESENI = re.compile(r"\b(\d{3,4})\s+sayılı")
# "344. madde", "344 üncü madde", "17 nci maddesi", "madde 344", "m. 344", "md. 344"
MADDE_NO_DESENI = re.compile(
    r"\b(\d+)\s*(?:\.|['’]?\s*(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü))\s*madde"
    r"|\bmadde\s+(\d+)"
    r"|\bmd?\.\s*(\d+)"
)


# ---------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------
def kucult(metin: str) -> str:
    """Türkçe kurallarına uygun küçük harfe çevirme (I→ı, İ→i)."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def kelimelere_ayir(metin: str) -> list[str]:
    """BM25 için: küçük harf, noktalama yok, durak kelimeler yok, ilk 5 harf."""
    kelimeler = re.findall(r"\w+", kucult(metin))
    return [
        k if k.isdigit() else k[:KOK_UZUNLUGU]
        for k in kelimeler
        if k not in DURAK_KELIMELER
    ]


def gomulecek_metin(parca: dict) -> str:
    baslik = f" - {parca['madde_basligi']}" if parca["madde_basligi"] else ""
    return f"{parca['kanun_adi']} ({parca['kanun_no']} sayılı){baslik}\n{parca['metin']}"


# ---------------------------------------------------------------
# Arama motoru
# ---------------------------------------------------------------
class AramaMotoru:
    def __init__(self):
        with PARCALAR_DOSYASI.open(encoding="utf-8") as f:
            tum = [json.loads(satir) for satir in f]
        self.parcalar = [p for p in tum if not p["mulga"]]
        self.sozluk = {p["id"]: p for p in self.parcalar}
        self.bm25 = BM25Okapi([kelimelere_ayir(gomulecek_metin(p)) for p in self.parcalar])
        self.koleksiyon = koleksiyon_ac()

    # --- 1. Vektör araması ---
    def vektor_ara(self, soru: str, k: int) -> list[str]:
        vektor = embed([soru])[0]
        sonuc = self.koleksiyon.query(
            query_embeddings=[vektor], n_results=k, where={"mulga": False}
        )
        return sonuc["ids"][0]

    # --- 2. BM25 araması ---
    def bm25_ara(self, soru: str, k: int) -> list[str]:
        skorlar = self.bm25.get_scores(kelimelere_ayir(soru))
        en_iyiler = sorted(range(len(skorlar)), key=lambda i: skorlar[i], reverse=True)
        return [self.parcalar[i]["id"] for i in en_iyiler[:k]]

    # --- 3. Hibrit: iki listeyi RRF ile birleştir ---
    def hibrit_ara(self, soru: str, k: int) -> list[str]:
        listeler = [
            self.vektor_ara(soru, ADAY_SAYISI),
            self.bm25_ara(soru, ADAY_SAYISI),
        ]
        puanlar: dict[str, float] = {}
        for liste in listeler:
            for sira, parca_id in enumerate(liste, start=1):
                puanlar[parca_id] = puanlar.get(parca_id, 0) + 1 / (RRF_K + sira)
        sirali = sorted(puanlar, key=puanlar.get, reverse=True)
        return sirali[:k]

    # --- 4. Doğrudan atıf yakalama ---
    def atif_yakala(self, soru: str) -> str | None:
        """Soruda 'X sayılı kanunun Y. maddesi' gibi bir atıf varsa parça kimliğini döndürür."""
        metin = kucult(soru)

        kanun_no = None
        eslesme = KANUN_NO_DESENI.search(metin)
        if eslesme:
            kanun_no = int(eslesme.group(1))
        else:
            for ad, no in KANUN_KISALTMALARI.items():
                if ad in metin:
                    kanun_no = no
                    break

        madde = MADDE_NO_DESENI.search(metin)
        if kanun_no is None or madde is None:
            return None
        madde_no = next(g for g in madde.groups() if g)
        return f"{kanun_no}-m{madde_no}"

    # --- Hepsini birleştiren ana fonksiyon ---
    def ara(self, soru: str, yontem: str = "hibrit+atif", k: int = 5) -> dict:
        """
        yontem: "vektor", "bm25", "hibrit" ya da "hibrit+atif"
        Dönüş: {"idler": [...], "atif": "6098-m344" | None, "atif_var_mi": bool | None}
        """
        atif = None
        atif_var_mi = None
        if yontem.endswith("+atif"):
            atif = self.atif_yakala(soru)
            if atif is not None:
                atif_var_mi = atif in self.sozluk
            yontem = yontem.removesuffix("+atif")

        if yontem == "vektor":
            idler = self.vektor_ara(soru, k)
        elif yontem == "bm25":
            idler = self.bm25_ara(soru, k)
        else:
            idler = self.hibrit_ara(soru, k)

        # Atıf varsa ve madde gerçekten varsa en başa koy
        if atif_var_mi:
            idler = [atif] + [i for i in idler if i != atif][: k - 1]

        return {"idler": idler, "atif": atif, "atif_var_mi": atif_var_mi}
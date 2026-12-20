"""
Parçaları (chunks.jsonl) embedding'e çevirir ve ChromaDB'ye kaydeder.

Çalıştırma (proje klasöründen, önce parcala.py çalışmış olmalı):
    python scripts/indeks_olustur.py
"""

import json
import time
from pathlib import Path

from ortak import EMBED_MODEL, embed, koleksiyon_ac

GIRDI = Path("data/processed/chunks.jsonl")
PAKET_BOYUTU = 16


def oku(yol: Path) -> list[dict]:
    with yol.open(encoding="utf-8") as f:
        return [json.loads(satir) for satir in f]


def gomulecek_metin(parca: dict) -> str:
    """Embedding'e verilecek metin: kanun adı ve madde başlığı + madde metni."""
    baslik = f" - {parca['madde_basligi']}" if parca["madde_basligi"] else ""
    return f"{parca['kanun_adi']} ({parca['kanun_no']} sayılı){baslik}\n{parca['metin']}"


def metadata(parca: dict) -> dict:
    """ChromaDB'ye kaydedilecek ek bilgiler (sadece str, int, float, bool olabilir)."""
    return {
        "kanun_no": parca["kanun_no"],
        "kanun_adi": parca["kanun_adi"],
        "madde_no": parca["madde_no"],
        "madde_turu": parca["madde_turu"],
        "madde_basligi": parca["madde_basligi"],
        "mulga": parca["mulga"],
    }


def main():
    parcalar = oku(GIRDI)
    koleksiyon = koleksiyon_ac(sifirla=True)
    print(f"{len(parcalar)} parça, model: {EMBED_MODEL}")

    baslangic = time.time()
    for i in range(0, len(parcalar), PAKET_BOYUTU):
        paket = parcalar[i: i + PAKET_BOYUTU]
        vektorler = embed([gomulecek_metin(p) for p in paket])

        koleksiyon.add(
            ids=[p["id"] for p in paket],
            embeddings=vektorler,
            documents=[p["metin"] for p in paket],
            metadatas=[metadata(p) for p in paket],
        )

        bitti = min(i + PAKET_BOYUTU, len(parcalar))
        print(f"  [{bitti}/{len(parcalar)}] {time.time() - baslangic:.0f} sn")

    print(f"\nBitti. Koleksiyonda {koleksiyon.count()} parça var.")
    print(f"Vektör boyutu: {len(vektorler[0])}")


if __name__ == "__main__":
    main()
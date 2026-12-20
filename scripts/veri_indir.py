"""
Hugging Face'ten Türk mevzuatı veri setini indirir ve data/raw/ altına kaydeder.

Çalıştırma (proje klasöründen):
    python scripts/veri_indir.py
"""

import json
from pathlib import Path

from datasets import load_dataset

VERI_SETI = "hasankursun/turkish-legislation-corpus"
CIKTI = Path("data/raw/kanunlar.jsonl")


def main():
    CIKTI.parent.mkdir(parents=True, exist_ok=True)

    print(f"İndiriliyor: {VERI_SETI}")
    ds = load_dataset(VERI_SETI, split="train")
    print(ds)

    with CIKTI.open("w", encoding="utf-8") as f:
        for satir in ds:
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")

    boyut_mb = CIKTI.stat().st_size / 1_000_000
    print(f"\nKaydedildi: {CIKTI} ({len(ds)} kanun, {boyut_mb:.1f} MB)")


if __name__ == "__main__":
    main()
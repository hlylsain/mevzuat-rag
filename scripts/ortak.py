"""
Birden fazla scriptin kullandığı ortak ayarlar ve fonksiyonlar.
"""

import math
from pathlib import Path

import chromadb
import ollama

EMBED_MODEL = "bge-m3"
CHROMA_YOLU = Path("data/chroma")
KOLEKSIYON_ADI = "mevzuat"


def normalize(vektor: list[float]) -> list[float]:
    """Vektörü uzunluğu 1 olacak şekilde ölçekler."""
    uzunluk = math.sqrt(sum(x * x for x in vektor))
    return [x / uzunluk for x in vektor]


def embed(metinler: list[str]) -> list[list[float]]:
    """Metin listesini embedding (vektör) listesine çevirir."""
    cevap = ollama.embed(
        model=EMBED_MODEL,
        input=metinler,
        options={"num_ctx": 8192},
    )
    return [normalize(v) for v in cevap["embeddings"]]


def koleksiyon_ac(sifirla: bool = False):
    """ChromaDB koleksiyonunu açar. sifirla=True ise önce siler."""
    istemci = chromadb.PersistentClient(path=str(CHROMA_YOLU))
    if sifirla:
        try:
            istemci.delete_collection(KOLEKSIYON_ADI)
        except Exception:
            pass  # koleksiyon zaten yoksa sorun değil
    return istemci.get_or_create_collection(
        name=KOLEKSIYON_ADI,
        embedding_function=None,
    )


def mesafeden_benzerlige(mesafe: float) -> float:
    """
    ChromaDB'nin verdiği mesafeyi (kare alınmış L2) kosinüs benzerliğine çevirir.
    Normalize vektörlerde: mesafe = 2 - 2·cos  →  cos = 1 - mesafe / 2
    """
    return 1 - mesafe / 2
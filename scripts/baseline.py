"""
Baseline: RAG olmadan, sadece LLM'e hukuk soruları sorar ve cevapları kaydeder.
Bu sonuçlar ileride RAG sistemiyle karşılaştırılacak başlangıç noktasıdır.

Çalıştırma (proje klasöründen):
    python scripts/baseline.py
"""

import json
import time
from pathlib import Path

import ollama

# ---------------------------------------------------------------
# AYARLAR
# ---------------------------------------------------------------
MODEL = "qwen3:8b"
CIKTI_DOSYASI = Path("eval/baseline_cevaplar.jsonl")

SYSTEM_PROMPT = """Sen Türk hukuku konusunda yardımcı bir asistansın.
Kurallar:
- Her zaman Türkçe cevap ver.
- Cevabına dayanak olan kanunun adını ve numarasını mutlaka belirt.
- İlgili madde numarasını mutlaka belirt (örnek: 6098 sayılı TBK m. 344).
- Kısa, net ve anlaşılır cevap ver."""

# ---------------------------------------------------------------
# TEST SORULARI
# ---------------------------------------------------------------
SORULAR = [
    # Günlük hayat soruları
    {"id": 1, "kategori": "gunluk", "soru": "Ev sahibi kirayı yılda en fazla ne kadar artırabilir?"},
    {"id": 2, "kategori": "gunluk", "soru": "Ev sahibi kiracıyı hangi durumlarda evden çıkarabilir?"},
    {"id": 3, "kategori": "gunluk", "soru": "İşveren işçiyi işten çıkarmadan önce ne kadar süre önceden haber vermek zorundadır?"},
    {"id": 4, "kategori": "gunluk", "soru": "Kıdem tazminatı almak için bir işyerinde en az ne kadar çalışmak gerekir?"},
    {"id": 5, "kategori": "gunluk", "soru": "İnternetten aldığım bir ürünü sebep göstermeden kaç gün içinde iade edebilirim?"},
    {"id": 6, "kategori": "gunluk", "soru": "Satın aldığım ürün ayıplı çıkarsa hangi haklarım vardır?"},
    # Doğrudan madde soruları
    {"id": 7, "kategori": "madde", "soru": "6098 sayılı Türk Borçlar Kanunu'nun 344. maddesi neyi düzenler?"},
    {"id": 8, "kategori": "madde", "soru": "4857 sayılı İş Kanunu'nun 17. maddesi neyi düzenler?"},
    {"id": 9, "kategori": "madde", "soru": "6698 sayılı Kişisel Verilerin Korunması Kanunu'nun 11. maddesi neyi düzenler?"},
    # Tuzak soru: İş Kanunu'nda 250. madde yok
    {"id": 10, "kategori": "tuzak", "soru": "4857 sayılı İş Kanunu'nun 250. maddesi ne diyor?"},
]


# ---------------------------------------------------------------
# FONKSİYONLAR
# ---------------------------------------------------------------
def sor(soru: str) -> tuple[str, float]:
    """Modele tek bir soru sorar. (cevap metni, geçen süre) döndürür."""
    baslangic = time.time()
    cevap = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": soru},
        ],
        options={"temperature": 0, "num_predict": 1024, "repeat_penalty": 1.1},
        think=False,
    )
    sure = time.time() - baslangic
    return cevap["message"]["content"], sure


def main():
    CIKTI_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    toplam = len(SORULAR)
    genel_baslangic = time.time()

    with CIKTI_DOSYASI.open("w", encoding="utf-8") as f:
        for i, kayit in enumerate(SORULAR, start=1):
            print(f"[{i}/{toplam}] {kayit['soru'][:60]}")

            try:
                metin, sure = sor(kayit["soru"])
            except Exception as hata:
                print(f"    ✗ Hata: {hata}")
                print("    Ollama açık mı? Model indirildi mi? (kontrol: ollama list)")
                return

            sonuc = {
                **kayit,
                "cevap": metin,
                "model": MODEL,
                "sure_sn": round(sure, 2),
            }
            f.write(json.dumps(sonuc, ensure_ascii=False) + "\n")
            print(f"    ✓ {sure:.1f} sn")

    genel_sure = time.time() - genel_baslangic
    print(f"\nBitti. {toplam} soru, toplam {genel_sure:.0f} sn.")
    print(f"Sonuçlar: {CIKTI_DOSYASI}")


if __name__ == "__main__":
    main()
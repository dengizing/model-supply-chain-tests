# Deney 3: 12 GGUF modeli için CycloneDX AI BOM

**Soru:** 12 açık GGUF modeli için standartlara uygun bir "içindekiler listesi" (AI BOM) çıkarabilir miyiz? Bu liste, değiştirilmiş bir modeli yakalamaya yardım eder mi?

## Adımlar
1. `extract_gguf_meta.py` (sec02-lab konteyneri, ağsız): GGUF metadata'sını okur. Lisans, köken (base model), quantized_by, mimari ve **chat template'in SHA-256'sı** buradan gelir.
2. Hugging Face public API: her repo'nun **sabit revision'ındaki** kart bilgisi (lisans, base_model, gated). Ham veri: `raw/hf_api.json`.
3. `build_bom.py`: CycloneDX JSON üretir.
   - Her dosya bir `machine-learning-model` bileşeni: SHA-256, SPDX lisans, purl, dağıtım URL'si (revision sabit), model kartı linki, `modelCard.modelParameters`, `pedigree.ancestors` (köken) ve `sec02:*` özellikleri (quantization, şablon hash'i, köken beyanları, bulunan sorunlar).
   - Çıktı: `results/bom-1.6.json` (ana) ve `results/bom-1.7.json` (aynı içerik).
4. `validate_bom.py`: Resmi şemaya göre doğrulama (cyclonedx-python-lib 11.14.0, `JsonStrictValidator`) ve 5 negatif test → `results/validation.md`.
5. `verify_bom.py`: BOM'daki hash'leri gerçek dosyalarla karşılaştırır, Deney 4'ün gizli şablonlu kopyasını da kontrol eder → `results/verify_bom.json`.
6. Bağımsız karşılaştırma: Syft 1.57.2 (`anchore/syft@sha256:e97e20b6…`), ağsız → `results/syft_bom.json`.

## Sonuçlar
- **Şema:** Üretilen BOM, 1.6 ve 1.7 şemalarının ikisinde de geçerli. Negatif testlerin 4'ü beklendiği gibi reddedildi: eksik zorunlu alan, bozuk hash uzunluğu, geçersiz bileşen tipi, geçersiz SPDX kimliği.
- **Şemanın sınırı:** Formatı doğru ama değeri yanlış bir hash, iki şemadan da **geçiyor**. Şema doğrulaması "BOM düzgün yazılmış mı?" sorusuna cevap verir, "dosya doğru mu?" sorusuna vermez.
- **Değer doğrulaması:** 12 dosyanın 12'si BOM'la uyuşuyor. Deney 4'ün gizli şablonlu kopyası BOM'a karşı **hem dosya hash'inde hem şablon hash'inde uyuşmuyor**. Şablon hash'i BOM'da ayrıca durduğu için, değişikliğin "şablonda" olduğu da görülüyor.
- **Köken sorunları** (`results/koken_bulgulari.md`):
  - Ministral: GGUF dosyası köken olarak "Base" modeli yazıyor, HF kartı "Instruct" modeli yazıyor. Çelişki var.
  - Granite: GGUF'ta köken ve quantized_by bilgisi yok.
  - Gemma (E2B, E4B): lisans adı "apache-2.0" ama lisans linki Google'ın Gemma 4 lisans sayfasına gidiyor. Doğrulanmalı.
  - 12 dosyanın hepsinde: köken modelin hangi commit'ten türetildiği hiçbir yerde yazmıyor.
- **Syft karşılaştırması:** Syft 12 GGUF'u `machine-learning-model` olarak buldu. Ama sürümü "UNKNOWN" yazıyor, hash'leri model kaydında değil ayrı "file" kaydında tutuyor ve purl, pedigree, modelCard, şablon hash'i bilgilerini içermiyor. Dosya boyutunu 0 yazıyor (muhtemelen hata). Kısacası hızlı bir envanter çıkarıyor ama köken ve bütünlük için yetmiyor.

## Sınırlar
Lisans bilgisi, kartta ve dosyada yazana göre alındı; lisans metinleri tek tek okunmadı. Köken zinciri sadece bir seviye var (GGUF → yayınlanan model). Base modelin revision'ı bilinmiyor. BOM henüz imzalı değil (öneri: OMS veya cosign ile imzalamak).

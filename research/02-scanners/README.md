# Deney 2: Model dosyası tarayıcılarının karşılaştırması

**Soru:** Açık kaynak model tarayıcıları, bilinen saldırı sınıflarını ne kadar yakalıyor? Temiz dosyalara ne kadar yanlış alarm veriyorlar?

> **Güvenlik notu:** Örneklerdeki "zararlı" yükler yalnızca `/canary/<ID>` adlı boş bir işaret dosyası oluşturur. Ağ erişimi, silme veya başka bir yan etki yoktur. Binary örnekler paylaşılmaz. Paylaşılan şey, örnekleri çalışma anında üreten `gen_samples.py` ve örneklerin hash'leridir (`results/sample_hashes.txt`).

## Kurulum
- Taban imaj: `python:3.12-slim@sha256:5b5fe805…`
- Tarayıcılar ayrı venv'lerde ve sabit sürümlerde: picklescan 1.0.5, modelscan 0.8.8, fickling 0.1.13, modelaudit 0.2.61. Tam listeler `results/scanners_freeze.txt` dosyasında.
- Adil kurulum varyantları:
  - `modelscan_np1`: modelscan + numpy 1.26.4. Varsayılan kurulum numpy 2.x getiriyor ve `.npy` taramasında hata veriyor.
  - `fickling_torch`: `fickling[torch]`.
- Laboratuvar imajı (örnek üretme ve doğrulama): torch 2.15.0+cpu, numpy 2.5.5, joblib 1.6.0, safetensors 0.8.0, gguf 0.19.0, Jinja2 3.1.6.
- Bütün koşular `docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges` ile çalışır. Örnekler salt okunur bağlanır.

## Yöntem
1. **Örnek üretimi** (`gen_samples.py`), toplam 28 örnek:
   - 15 pickle ailesi örneği (M01–M15)
   - 5 yan dosya örneği (S01–S05: auto_map/remote code, gizli talimatlı şablon, Jinja SSTI, GGUF içinde SSTI, GGUF sonuna eklenmiş byte)
   - 8 temiz kontrol (B01–B08)
2. **Doğrulama** (`ground_truth.py`): Her örnek kendi konteynerinde gerçek yükleyiciyle açılır. Güvensiz modda 18 örnek gerçekten ateşledi. Güvenli varsayılanlar, var oldukları her durumda saldırıyı engelledi: `torch.load` varsayılanı, `np.load(allow_pickle=False)`, Jinja `ImmutableSandboxedEnvironment` ve `trust_remote_code=False`. Kod çalıştırmayan iki örnek (S02, S05) ayrıca raporlanır.
3. **Tarama** (`scan_inside.sh`): 8 tarayıcı modu × 28 örnek, örnek başına ayrı dizin.
4. **Karar** (`analyze.py`): KRİTİK / UYARI / TEMİZ / DESTEKSİZ / HATA. fickling'e verilen pickle dışı dosyalar (json, gguf, jinja, safetensors, py) "desteksiz" sayılır.
5. **Tekrar:** Bütün tarama iki kez yapıldı. 224 kararın 224'ü aynı çıktı. Hiçbir tarayıcı işaret dosyası oluşturmadı, yani taranan örnekleri çalıştırmadı.

## Yeniden üretmek
```bash
docker build -t sec02-lab:1 -f docker/lab.Dockerfile docker
docker build -t sec02-scanners:1 -f docker/scanners.Dockerfile docker
docker build -t sec02-scanners:2 -f docker/scanners2.Dockerfile docker
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD":/work -w /work sec02-lab:1 python gen_samples.py
# ground truth ve tarama komutları: deney günlüğünde
python3 analyze.py raw_run1
```

## Sonuçlar
- `results/scanner_summary.md`: özet tablo
- `results/scanner_table.md`: örnek × tarayıcı tablosu
- `results/verdicts.csv`: notlarla birlikte ham kararlar

## Sınırlar
- Küçük ve kendi ürettiğimiz bir test seti (18 zararlı, 8 temiz). Bu sonuçlar, tarayıcıların "genel doğruluğu" değil, bu test setindeki davranışlarıdır. Araştırma raporunun ana fikri de bu: sonuç test setine bağlı.
- Exception-Oriented Programming gadget'ları (USENIX 2026) dahil edilmedi, çünkü gadget veritabanı erişime kapalı.
- Temiz set de küçük. Yanlış alarm oranı gerçek modellerde farklı çıkabilir.

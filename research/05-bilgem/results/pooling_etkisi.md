# Ağırlık aynı, ayar dosyası farklı: Bilge-embedding-1B (XQuAD-tr, 240 belge, 150 sorgu)

| Varyant | nDCG@10 | Recall@1 | Orijinale ort. kosinüs (sorgu) |
|---|---|---|---|
| orijinal | 0.972 | 0.933 | 1.000 |
| pooling_cls | 0.870 | 0.793 | 0.341 |
| pooling_last | 0.848 | 0.700 | 0.811 |
| yonerge_yok | 0.966 | 0.920 | 0.853 |
| yonerge_degisti | 0.948 | 0.887 | 0.746 |

Çalışma koşulu: CPU, float32, max_seq_length 512, torch 2.9.0 / transformers 4.57.1 / sentence-transformers 5.1.2. 150 sorgu küçük bir örnek; farklar birkaç puan oynayabilir, ama cls/lasttoken düşüşü (~10-12 puan) bu aralığın çok üstünde.

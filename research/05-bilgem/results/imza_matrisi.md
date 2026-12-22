# Bilge-embedding-1B imza bozma matrisi (model-signing 1.1.1, 3 tekrar)

| Durum | Beklenen | Sonuç | Exit | verify (s) |
|---|---|---|---|---|
| 00_degisiklik_yok | gecer | GECTI | 0 0 0 | 15.03 |
| 01_safetensors_orta_1byte | kalir | KALDI | 1 1 1 | 17.26 |
| 02_safetensors_baslik_1byte | kalir | KALDI | 1 1 1 | 12.93 |
| 03_ozel_koda_satir_eklendi | kalir | KALDI | 1 1 1 | 14.17 |
| 04_ozel_kod_11aralik_surumu | kalir | KALDI | 1 1 1 | 11.06 |
| 05_config_11aralik_surumu | kalir | KALDI | 1 1 1 | 13.81 |
| 06_auto_map_yeni_dosyaya | kalir | KALDI | 1 1 1 | 16.70 |
| 07_pooling_mean_to_cls | kalir | KALDI | 1 1 1 | 13.06 |
| 08_fazla_py_eklendi | kalir | KALDI | 1 1 1 | 15.41 |
| 09_yanlis_acik_anahtar | kalir | KALDI | 1 1 1 | 1.69 |
| 10_.git_klasorune_dosya | gecer? | GECTI | 0 0 0 | 11.80 |

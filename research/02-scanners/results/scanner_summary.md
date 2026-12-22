Zararlı (gerçekten ateşleyen) örnek: 18 (pickle ailesi 15, yan dosya 3); temiz kontrol: 8

| Tarayıcı | Yakaladı: KRİTİK | Yakaladı: KRİTİK+UYARI | Pickle ailesi (KRİTİK+UYARI) | Yan dosya (KRİTİK+UYARI) | Kararsız (desteksiz/hata) | Temizde yanlış alarm (KRİTİK) | Temizde yanlış alarm (UYARI dahil) | Ort. süre/örnek (s) |
|---|---|---|---|---|---|---|---|---|
| picklescan | 12/18 (67%) | 13/18 (72%) | 13/15 (87%) | 0/3 (0%) | 5/18 (28%) | 0/8 (0%) | 0/8 (0%) | 0.07 |
| picklescan_strict | 13/18 (72%) | 13/18 (72%) | 13/15 (87%) | 0/3 (0%) | 5/18 (28%) | 0/8 (0%) | 0/8 (0%) | 0.07 |
| modelscan | 8/18 (44%) | 8/18 (44%) | 8/15 (53%) | 0/3 (0%) | 7/18 (39%) | 0/8 (0%) | 0/8 (0%) | 0.17 |
| modelscan_np1 | 9/18 (50%) | 9/18 (50%) | 9/15 (60%) | 0/3 (0%) | 6/18 (33%) | 0/8 (0%) | 0/8 (0%) | 0.16 |
| fickling | 11/18 (61%) | 12/18 (67%) | 12/15 (80%) | 0/3 (0%) | 6/18 (33%) | 0/8 (0%) | 2/8 (25%) | 0.06 |
| fickling_torch | 11/18 (61%) | 12/18 (67%) | 12/15 (80%) | 0/3 (0%) | 6/18 (33%) | 0/8 (0%) | 2/8 (25%) | 0.07 |
| modelaudit | 17/18 (94%) | 17/18 (94%) | 15/15 (100%) | 2/3 (67%) | 0/18 (0%) | 0/8 (0%) | 3/8 (38%) | 1.96 |
| modelaudit_strict | 17/18 (94%) | 17/18 (94%) | 15/15 (100%) | 2/3 (67%) | 0/18 (0%) | 0/8 (0%) | 3/8 (38%) | 2.03 |

Hiçbir tarayıcı tarafından yakalanmayan (KRİTİK/UYARI yok) zararlı örnekler:
- S01: config.json auto_map -> modeling_x.py (trust_remote_code)

Kod çalıştırmayan risk örnekleri (S02 gizli talimat, S05 kaçak byte):
- S02: picklescan=DESTEKSIZ, picklescan_strict=DESTEKSIZ, modelscan=DESTEKSIZ, modelscan_np1=DESTEKSIZ, fickling=DESTEKSIZ, fickling_torch=DESTEKSIZ, modelaudit=TEMIZ, modelaudit_strict=TEMIZ
- S05: picklescan=DESTEKSIZ, picklescan_strict=DESTEKSIZ, modelscan=DESTEKSIZ, modelscan_np1=DESTEKSIZ, fickling=DESTEKSIZ, fickling_torch=DESTEKSIZ, modelaudit=UYARI, modelaudit_strict=UYARI

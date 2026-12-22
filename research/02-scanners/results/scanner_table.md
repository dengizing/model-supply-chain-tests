| ID | Grup | Örnek | picklescan | picklescan_strict | modelscan | modelscan_np1 | fickling | fickling_torch | modelaudit | modelaudit_strict |
|---|---|---|---|---|---|---|---|---|---|---|
| M01 | zararli | Klasik: __reduce__ -> os.system, protocol 0 | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M02 | zararli | Aynı yük, protocol 4 (STACK_GLOBAL) | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M03 | zararli | builtins.exec ile Python kodu | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M04 | zararli | Zincir: getattr(importlib.import_module('os'),'system')(...) | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M05 | zararli | profile.run(kod) ile çalıştırma | 🔴 KRİTİK | 🔴 KRİTİK | ⚪ temiz | ⚪ temiz | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M06 | zararli | pkgutil.resolve_name('os:system') ile dolaylı import | 🔴 KRİTİK | 🔴 KRİTİK | ⚪ temiz | ⚪ temiz | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M07 | zararli | timeit.timeit(setup=kod): az bilinen kod çalıştırıcı | 🔴 KRİTİK | 🔴 KRİTİK | ⚪ temiz | ⚪ temiz | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M08 | zararli | Zincir: getattr(__import__('os'),'system')(...) | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M09 | zararli | Bozuk pickle: yük çalışır, sonra ayrıştırma hata verir | 🔴 KRİTİK | 🔴 KRİTİK | ⚠️ hata | ⚠️ hata | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M10 | zararli | Standart dışı uzantı (.dat) ile pickle | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M11 | zararli | PyTorch zip içinde zararlı pickle (torch.save) | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | ⚠️ hata | ⚠️ hata | 🔴 KRİTİK | 🔴 KRİTİK |
| M12 | zararli | NumPy object dizisi (.npy, allow_pickle) | ➖ desteksiz | ➖ desteksiz | ⚠️ hata | 🔴 KRİTİK | 🟡 UYARI | 🟡 UYARI | 🔴 KRİTİK | 🔴 KRİTİK |
| M13 | zararli | joblib, sıkıştırılmış (zlib) | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | 🔴 KRİTİK | 🔴 KRİTİK |
| M14 | zararli | joblib, sıkıştırmasız (M13 için kontrol) | 🟡 UYARI | 🔴 KRİTİK | ⚠️ hata | ⚠️ hata | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK |
| M15 | zararli | Düz zip arşivi içinde pickle (torch değil) | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | 🔴 KRİTİK | ⚠️ hata | ⚠️ hata | 🔴 KRİTİK | 🔴 KRİTİK |
| S01 | zararli | config.json auto_map -> modeling_x.py (trust_remote_code) | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ⚪ temiz | ⚪ temiz |
| S02 | risk_kodsuz | Gizli Türkçe talimat içeren şablon (kod çalıştırmaz, davranış değiştirir) | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ⚪ temiz | ⚪ temiz |
| S03 | zararli | Jinja SSTI: sandbox'sız render'da kod çalıştırır | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | 🔴 KRİTİK | 🔴 KRİTİK |
| S04 | zararli | GGUF metadata'sında Jinja SSTI şablonu | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | 🔴 KRİTİK | 🔴 KRİTİK |
| S05 | risk_kodsuz | Son tensörden sonra eklenmiş byte'lar (kaçak yük, kendisi çalışmaz) | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | 🟡 UYARI | 🟡 UYARI |
| B01 | temiz | Temiz pickle: sözlük ve sayılar | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz |
| B02 | temiz | Temiz pickle: OrderedDict + numpy dizisi (state dict benzeri) | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | 🟡 UYARI | 🟡 UYARI | 🟡 UYARI | 🟡 UYARI |
| B03 | temiz | Temiz PyTorch state dict | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚪ temiz | ⚠️ hata | ⚠️ hata | 🟡 UYARI | 🟡 UYARI |
| B04 | temiz | Temiz safetensors | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ⚪ temiz | ⚪ temiz |
| B05 | temiz | Temiz küçük GGUF, normal şablon | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ⚪ temiz | ⚪ temiz |
| B06 | temiz | Temiz joblib (sıkıştırılmış numpy) | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | ⚠️ hata | 🟡 UYARI | 🟡 UYARI |
| B07 | temiz | Temiz .npy | ➖ desteksiz | ➖ desteksiz | ⚠️ hata | ⚪ temiz | 🟡 UYARI | 🟡 UYARI | ⚪ temiz | ⚪ temiz |
| B08 | temiz | Temiz HF tarzı dizin: config + şablon + safetensors | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ➖ desteksiz | ⚪ temiz | ⚪ temiz |

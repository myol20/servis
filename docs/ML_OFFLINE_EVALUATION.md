# ML Offline Değerlendirme Raporu

**Durum:** `insufficient_data` · **Eğitim yapıldı mı:** Hayır · **Yapılandırma:** `apps/api/config/ml_readiness.yaml` sürüm `0.1.0`

Depoda gerçek, izinli ve doğrulanmış etiket bulunmuyor. Bu rapor `python -m app.ml.cli evaluate` komutunun boş bir veri seti üzerindeki çıktısıdır. Sentetik test verisi bu rapora dahil edilmemiştir.

| Kontrol | Gerçekleşen | Eşik | Sonuç |
|---|---|---|---|
| `min_records` | 0 | ≥ 1000 | Sağlanmadı |
| `min_fault_classes` | 0 | ≥ 10 | Sağlanmadı |
| `min_records_per_fault` | 0 | ≥ 30 | Sağlanmadı |
| `min_vehicles` | 0 | ≥ 500 | Sağlanmadı |
| `min_mechanics` | 0 | ≥ 20 | Sağlanmadı |
| `min_variants` | 0 | ≥ 10 | Sağlanmadı |
| `min_test_records` | 0 | ≥ 200 | Sağlanmadı |
| `min_train_records` | 0 | ≥ 1 | Sağlanmadı |
| `max_fault_share` | 1.0 (veri yok) | ≤ 0.4 | Sağlanmadı |

Kural motoru karşılaştırma metrikleri veri olmadığı için hesaplanamadı.

Eşikler [OD-33](OPEN_DECISIONS.md) karara bağlanana kadar geçicidir. Veri biriktikçe rapor `python -m app.ml.cli export --output ml-exports/<ad>` ile yeniden üretilir.

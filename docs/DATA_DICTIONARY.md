# Veri Sözlüğü

Bu sözlük Faz 9 geri bildirim tablolarını ve ML dışa aktarım kayıtlarını tanımlar. Diğer tablolar [DATA_MODEL.md](DATA_MODEL.md) içindedir.

## Kaynak tablolar

### `suggestion_feedback`

| Alan | Tür | Açıklama |
|---|---|---|
| `id` | UUID | Birincil anahtar |
| `case_id` | UUID | Vaka |
| `suggestion_id` | UUID | Görüş bildirilen öneri |
| `author_user_id` | UUID | Görüşü veren kullanıcı |
| `author_kind` | metin | `owner`, `mechanic` |
| `verdict` | metin | `accurate`, `inaccurate`, `unsure` |
| `created_at`, `updated_at` | zaman | Oluşturma ve güncelleme |

### `label_records`

| Alan | Tür | Açıklama |
|---|---|---|
| `id` | UUID | Birincil anahtar |
| `case_id` | UUID | Vaka |
| `repair_outcome_id` | UUID | Dayanak onarım sonucu |
| `confirmed_fault_id` | UUID | Doğrulanan arıza (`fault_knowledge`) |
| `knowledge_version_id` | UUID | Etiketleme anındaki yayımlanmış sürüm |
| `labeled_by_user_id` | UUID | Etiketleyen kullanıcı |
| `labeler_kind` | metin | `mechanic`, `expert` |
| `verification_method` | metin | `diagnostic_test`, `visual_inspection`, `part_replacement`, `road_test` |
| `label_status` | metin | `proposed`, `verified`, `disputed`, `rejected` |
| `reviewed_by_user_id` | UUID, boş olabilir | İnceleyen uzman |
| `reviewed_at` | zaman, boş olabilir | İnceleme zamanı |
| `created_at`, `updated_at` | zaman | Oluşturma ve güncelleme |

### `consents` içindeki ML izni

| Alan | Değer |
|---|---|
| `purpose` | `ml_training_data` |
| `policy_version` | `ml-training-v1` |
| `withdrawn_at` | Boşsa izin etkin |

## Dışa aktarım kaydı

`dataset.jsonl`, `train.jsonl` ve `test.jsonl` dosyalarında her satır bir vakadır. Şema dışındaki alanlar reddedilir.

Takma kimlikler `ML_EXPORT_SALT` ile üretilen HMAC-SHA256 özetleridir ve `<tür>_<32 harf>` biçimindedir. Aynı tuzla aynı kaynak aynı takma kimliği alır.

| Alan | Tür | Kaynak | Açıklama |
|---|---|---|---|
| `schema_version` | metin | — | `1` |
| `case_ref` | takma kimlik | `diagnostic_cases.id` | Vaka |
| `vehicle_ref` | takma kimlik | `vehicles.id` | Araç |
| `owner_ref` | takma kimlik | `diagnostic_cases.owner_user_id` | Araç sahibi; yalnızca gruplama için |
| `mechanic_refs` | takma kimlik listesi | `case_assignments.mechanic_id` | Vakaya katılan ustalar |
| `branch_refs` | takma kimlik listesi | `case_assignments.branch_id` | İlgili şubeler; yalnızca gruplama için |
| `labeler_ref` | takma kimlik | `label_records.labeled_by_user_id` | Etiketleyen |
| `labeler_kind` | metin | `label_records.labeler_kind` | `mechanic`, `expert` |
| `consent_policy_version` | metin | `consents.policy_version` | Geçerli izin sürümü |
| `variant.variant_key` | metin | `vehicle_variants` | Katalog varyant anahtarı |
| `variant.make`, `variant.model` | metin | Katalog | Marka ve model |
| `variant.model_year` | tam sayı | Katalog | Model yılı |
| `variant.generation`, `body_type`, `engine_code` | metin, boş olabilir | Katalog | Nesil, kasa, motor kodu |
| `variant.engine_displacement` | tam sayı, boş olabilir | Katalog | Motor hacmi (cm³) |
| `variant.fuel_type`, `transmission`, `market` | metin, boş olabilir | Katalog | Yakıt, şanzıman, pazar |
| `mileage_bucket_km` | tam sayı | `diagnostic_cases.mileage_km` veya `vehicles.mileage_km` | `export.mileage_bucket_km` aralığının alt sınırı |
| `triage_level` | metin | `diagnostic_cases.severity` | `normal`, `caution`, `urgent`, `emergency` |
| `symptoms[].code` | metin | `case_symptoms.symptom_code` | Belirti kodu |
| `symptoms[].severity` | metin | `case_symptoms.severity` | `low`, `medium`, `high` |
| `symptoms[].when`, `onset` | metin, boş olabilir | `case_symptoms.conditions_json` | Koşul ve başlangıç |
| `warning_lights` | metin listesi | `diagnostic_cases.warning_lights` | Uyarı lambası kodları |
| `verification_method` | metin | `label_records.verification_method` | Doğrulama yöntemi |
| `parts_count` | tam sayı | `repair_outcomes.parts_json` | Değişen parça adedi toplamı |
| `confirmed_fault_id` | UUID | `label_records.confirmed_fault_id` | Hedef etiket |
| `fault_revision` | tam sayı | Güncel `knowledge_versions.revision` | Bilgi tabanı sürümü |
| `fault_severity` | metin | `knowledge_versions.content_json` | `low`, `medium`, `high`, `critical` |
| `is_synthetic` | mantıksal | Bilgi tabanı ve servis şirketi | Sentetik kayıt işareti |
| `baseline` | nesne, boş olabilir | Son `diagnostic_suggestions` değerlendirmesi | Kural motoru çıktısı |
| `baseline.engine_version`, `kb_version` | metin | `diagnostic_suggestions` | Motor ve bilgi tabanı sürümü |
| `baseline.suggestions[].fault_id`, `rank`, `confidence_band` | UUID, tam sayı, metin | `diagnostic_suggestions` | Önerilen arıza, sıra, güven bandı |
| `baseline.suggestions[].feedback` | eşleme | `suggestion_feedback` | `owner` / `mechanic` → görüş |

`confirmed_fault_id`, `fault_revision` ve `fault_severity` hedeften türetilir; model girdisi olarak kullanılmamalıdır. Takma kimlikler de girdi özelliği değildir.

## Dışa aktarılmayan veriler

Ad, e-posta, telefon, VIN, plaka, araç takma adı, şube adı, adres, il/ilçe, koordinat, ham veritabanı kimlikleri, zaman damgaları, vaka açıklaması, mesajlar, teşhis ve iş özetleri, parça adları ve ek dosyalar.

Her kayıt desen taramasından ve ilgili kişilerin bilinen tanımlayıcılarıyla karşılaştırmadan geçer. Bilinen bir tanımlayıcıyla eşleşen kayıt `personal_data_match` ile dışlanır. Desen eşleşmesi tüm dışa aktarımı durdurur ve `ml.export_blocked` denetim kaydı yazar.

## Değerlendirme raporu (`report.json`)

| Alan | Açıklama |
|---|---|
| `status` | `insufficient_data` veya `ready` |
| `training_performed` | Eğitim yapılıp yapılmadığı |
| `message` | Sonuç açıklaması |
| `checks`, `failed_checks` | Eşik kontrolleri ve sağlanmayanlar |
| `dataset` | Kayıt sayıları, grup sayısı, dağılımlar ve sızıntı sonucu |
| `baseline.all`, `baseline.test` | Kural motorunun top-1/top-3 isabeti, kapsamı, ağır arızalarda kaçırma sayısı ve usta ret oranı |
| `export` | Aday sayısı, aktarılan sayı ve dışlama nedenleri |

Bir vaka birden fazla dışlama nedenine sahip olabilir; bu nedenle `exclusions` toplamı aday sayısını aşabilir.

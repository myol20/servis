# Önerilen Veri Modeli

Bu şema başlangıç taslağıdır; migration öncesi normalize et ve teknik uzmanla doğrula.

## Ana tablolar

- `users`: id, name, email, phone, password_hash, status, created_at
- `roles`, `user_roles`: rol bazlı erişim
- `vehicles`: id, owner_user_id, variant_id, variant_status, vin_encrypted_nullable, plate_encrypted_nullable, mileage_km, nickname, created_at
- `vehicle_mileage_history`: id, vehicle_id, mileage_km, previous_mileage_km, decrease_confirmed, recorded_by_user_id, created_at
- `maintenance_records`: id, vehicle_id, performed_on, mileage_km, maintenance_type, notes, created_at
- `variant_verification_requests`: id, vehicle_id, requested_by_user_id, reason, selection_json, details, status, variant_id, reviewed_by_user_id, reviewed_at, review_note, created_at
- `vehicle_makes`: id, name, country
- `vehicle_models`: id, make_id, name
- `vehicle_variants`: id, model_id, model_year, generation, body_type, engine_code, engine_displacement, fuel_type, transmission, market, notes, identity_key
- `symptom_categories`: id, code, label, safety_level
- `diagnostic_cases`: id, vehicle_id, owner_user_id, description, mileage_km, status, severity, created_at
- `case_symptoms`: case_id, symptom_id, severity, conditions_json
- `case_attachments`: id, case_id, storage_key, media_type, consent_status
- `diagnostic_suggestions`: id, case_id, fault_id, rank, confidence_band, explanation, engine_version
- `fault_knowledge`: id, variant_scope_id, title, description, severity, verification_steps, safe_user_actions, professional_actions, review_status
- `knowledge_sources`: id, fault_id, source_name, source_url, source_type, published_at, accessed_at, license_notes
- `knowledge_reviews`: id, fault_id, reviewer_user_id, decision, notes, reviewed_at
- `service_companies`: id, legal_name, verification_status
- `service_branches`: id, company_id, name, address, city, district, location_geography, phone, hours_json, active
- `service_specialties`: branch_id, specialty_code
- `mechanics`: id, user_id, verification_status, credentials_summary
- `branch_mechanics`: branch_id, mechanic_id
- `appointments`: id, case_id, branch_id, requested_at, confirmed_at, status
- `case_assignments`: id, case_id, mechanic_id, assigned_at, status
- `case_messages`: id, case_id, sender_user_id, body, created_at
- `repair_outcomes`: id, case_id, mechanic_id, confirmed_fault_id, work_summary, parts_json, resolved, customer_confirmed, created_at
- `consents`: id, user_id, purpose, policy_version, granted_at, withdrawn_at
- `audit_logs`: id, actor_user_id, action, entity_type, entity_id, created_at, metadata_json

## Faz 2 uygulaması

Faz 2 tabloları `apps/api/alembic/versions/0001_faz02_faz_02_initial_schema.py` ile oluşturulur. Tüm birincil anahtarlar UUID `id` alanıdır; `user_roles` ve `branch_mechanics` çiftleri ayrıca benzersizdir.

- `roles`: id, name
- `user_roles`: id, user_id, role_id, granted_by_user_id, granted_at
- `auth_sessions`: id, user_id, token_hash, expires_at, last_seen_at, revoked_at, created_at
- `password_reset_tokens`: id, user_id, token_hash, expires_at, used_at, created_at
- `vehicles.vin_encrypted` ve `vehicles.plate_encrypted` isteğe bağlı ikili alanlardır. `variant_id` bilinmeyen varyant için boş bırakılabilir.
- `vehicle_variants.engine_displacement` cm³ cinsindendir.
- `service_companies.manager_user_id`, servis yöneticisinin hangi şirketi yönettiğini belirler (varsayım: şirket başına bir yönetici).
- `service_branches.location_geography` Faz 7'de PostGIS alanıyla eklenecektir.

## Faz 3 uygulaması

Faz 3 değişiklikleri `apps/api/alembic/versions/0002_faz03_vehicle_catalog_and_profile.py` ile uygulanır.

- `vehicle_variants.body_type` kasa tipini tutar. Seçim sırası marka → model → yıl → kasa (nesil + kasa tipi) → motor (kod + hacim) → yakıt → şanzımandır; aynı seçimde birden fazla pazar kalırsa pazar da sorulur.
- `vehicle_variants.identity_key`, tanımlayıcı alanların normalize edilmiş özetidir ve `model_id` ile birlikte benzersizdir. `notes` kimliğe dahil değildir.
- `fuel_type`: `petrol | diesel | lpg | cng | hybrid | electric`. `transmission`: `manual | automatic | cvt | dct`. İçe aktarmada motor kodu veya motor hacminden en az biri zorunludur.
- `vehicles.variant_status`: `verified | pending | rejected`. `verified` yalnızca `variant_id` doluyken kullanılabilir.
- `vehicles.vin_encrypted` ve `plate_encrypted` AES-256-GCM ile şifrelenir. Anahtar `VEHICLE_DATA_ENCRYPTION_KEY` ortam değişkeninden gelir.
- `vehicle_mileage_history` her kilometre değişikliğini kaydeder. Düşüş yalnızca kullanıcı onayıyla ve `decrease_confirmed=true` olarak yazılır.
- `maintenance_records.maintenance_type`: `periodic | oil_change | brakes | tires | battery | inspection | repair | other`.
- `variant_verification_requests.reason`: `unknown | not_listed | unsure`. `status`: `pending | approved | rejected | cancelled`. `selection_json` kullanıcının seçebildiği katalog alanlarını içerir.
- Araç silindiğinde kilometre, bakım ve doğrulama kayıtları da silinir.

## Faz 4 uygulaması

Faz 4 tabloları `apps/api/alembic/versions/0003_faz04_diagnostic_cases_and_triage.py` ile oluşturulur.

- `diagnostic_cases`: id, vehicle_id, owner_user_id, description, mileage_km, warning_lights, triage_answers, status (`open | closed`), severity, created_at, updated_at. `severity` son triyaj seviyesidir. `triage_answers` ek soru yanıtlarını (soru kimliği → seçenek kimliği) tutar.
- `case_symptoms`: id, case_id, symptom_code, severity (`low | medium | high`), conditions_json (`when`, `onset`), created_at. Belirti kataloğu `apps/api/rules/safety_rules.yaml` içinde tutulduğu için `symptom_categories` tablosu yerine `symptom_code` kullanılır. `(case_id, symptom_code)` benzersizdir.
- `case_attachments`: id, case_id, storage_key, media_type, size_bytes, consent_status (`pending | granted | revoked`), consent_updated_at, created_at. Özgün dosya adı saklanmaz.
- `triage_results`: id, case_id, level (`normal | caution | urgent | emergency`), matched_rule_ids, rules_version, result_json, created_at. Her değerlendirme yeni bir kayıt olarak eklenir; `result_json` kullanıcıya gösterilen mesajları içerir.
- Araç silindiğinde bağlı vakalar, vaka silindiğinde belirti, ek ve triyaj kayıtları ile depodaki dosyalar silinir.

## Veri ilkeleri

- VIN/plaka gibi tanımlayıcılar gerekmiyorsa toplanmaz; gerekiyorsa şifreleme, erişim kısıtı ve saklama süresi uygulanır.
- Araç katalog kaydı ile kullanıcıya ait araç kaydı ayrıdır.
- Arıza bilgisi model yılı ve motor kodu gibi varyant ayrıntılarına bağlanır.
- Kronik arıza kaydının kaynağı ve uzman onayı olmadan kullanıcıya kesin bilgi gibi gösterilmez.
- Kullanıcı/usta geri bildirimi ayrı saklanır; ham metin otomatik olarak eğitim etiketi sayılmaz.
- Konum için mümkün olduğunca arama anında ve izinli kullanım; sürekli takip yok.
- Her kritik öneride kullanılan bilgi tabanı sürümü kaydedilir.

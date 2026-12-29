# Önerilen Veri Modeli

Bu şema başlangıç taslağıdır; migration öncesi normalize et ve teknik uzmanla doğrula.

## Ana tablolar

- `users`: id, name, email, phone, password_hash, status, created_at
- `roles`, `user_roles`: rol bazlı erişim
- `vehicles`: id, owner_user_id, variant_id, vin_encrypted_nullable, plate_encrypted_nullable, mileage_km, nickname, created_at
- `vehicle_makes`: id, name, country
- `vehicle_models`: id, make_id, name
- `vehicle_variants`: id, model_id, model_year, generation, engine_code, engine_displacement, fuel_type, transmission, market, notes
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

## Veri ilkeleri

- VIN/plaka gibi tanımlayıcılar gerekmiyorsa toplanmaz; gerekiyorsa şifreleme, erişim kısıtı ve saklama süresi uygulanır.
- Araç katalog kaydı ile kullanıcıya ait araç kaydı ayrıdır.
- Arıza bilgisi model yılı ve motor kodu gibi varyant ayrıntılarına bağlanır.
- Kronik arıza kaydının kaynağı ve uzman onayı olmadan kullanıcıya kesin bilgi gibi gösterilmez.
- Kullanıcı/usta geri bildirimi ayrı saklanır; ham metin otomatik olarak eğitim etiketi sayılmaz.
- Konum için mümkün olduğunca arama anında ve izinli kullanım; sürekli takip yok.
- Her kritik öneride kullanılan bilgi tabanı sürümü kaydedilir.

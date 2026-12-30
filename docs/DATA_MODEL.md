# Önerilen Veri Modeli

Bu şema başlangıç taslağıdır; migration öncesi normalize et ve teknik uzmanla doğrula.

## Ana tablolar

- `users`: id, name, email, phone, password_hash, status, created_at
- `roles`, `user_roles`: rol bazlı erişim
- `vehicles`: id, owner_user_id, variant_id, variant_status, vin_encrypted_nullable, plate_encrypted_nullable, mileage_km, nickname, created_at
- `vehicle_mileage_history`: id, vehicle_id, mileage_km, previous_mileage_km, decrease_confirmed, recorded_by_user_id, created_at
- `maintenance_records`: id, vehicle_id, performed_on, mileage_km, maintenance_type, notes, fault_id? (`fault_knowledge`, kronik arıza bağı), created_at
- `variant_verification_requests`: id, vehicle_id, requested_by_user_id, reason, selection_json, details, status, variant_id, reviewed_by_user_id, reviewed_at, review_note, created_at
- `vehicle_makes`: id, name, country
- `vehicle_models`: id, make_id, name
- `vehicle_variants`: id, model_id, model_year, generation, body_type, engine_code, engine_displacement, fuel_type, transmission, market, notes, identity_key
- `symptom_categories`: id, code, label, safety_level
- `diagnostic_cases`: id, vehicle_id, owner_user_id, description, mileage_km, status, severity, created_at
- `case_symptoms`: case_id, symptom_id, severity, conditions_json
- `case_attachments`: id, case_id, storage_key, media_type, consent_status
- `diagnostic_suggestions`: id, case_id, evaluation_id, fault_id, knowledge_version_id, rank, confidence_band, explanation, why_matched, engine_version, kb_version, created_at
- `fault_knowledge`: id, title, description, severity, verification_steps, safe_user_actions, professional_actions, review_status, evidence_level, mileage_min_km, mileage_max_km, fault_codes, warning_lights, is_synthetic, revision, active_revision, created_by_user_id, contributor_user_ids, submitted_at, created_at, updated_at
- `fault_variant_scopes`: id, fault_id, make_id, model_id, variant_id, year_from, year_to, generation, body_type, engine_code, engine_displacement, fuel_type, transmission, market, created_at
- `fault_symptom_links`: id, fault_id, symptom_code, is_primary, conditions_json, created_at
- `knowledge_sources`: id, fault_id, source_name, source_url, document_reference, source_type, published_at, accessed_at, license_notes, usage_scope, market_match_verified, created_at
- `knowledge_reviews`: id, fault_id, revision, reviewer_user_id, decision, notes, content_hash, reviewed_at
- `knowledge_versions`: id, fault_id, revision, content_json, content_hash, review_id, approved_by_user_id, approved_at, published_by_user_id, published_at
- `kb_releases`: id, sequence, kb_version, action, knowledge_version_id, released_by_user_id, notes, created_at
- `service_companies`: id, legal_name, verification_status, manager_user_id, is_synthetic
- `service_branches`: id, company_id, name, address, city, district, location_geography, phone, hours_json, active, verification_status, capacity_per_day, service_area_km, is_sponsored
- `service_specialties`: id, branch_id, specialty_code, created_at
- `service_applications`: id, company_id, branch_id, applicant_user_id, status, notes, review_note, reviewed_by_user_id, reviewed_at, created_at, updated_at
- `service_documents`: id, application_id, document_type, storage_key, media_type, size_bytes, uploaded_by_user_id, created_at
- `phone_verifications`: id, branch_id, requested_by_user_id, phone, code_hash, attempts, expires_at, verified_at, created_at
- `mechanics`: id, user_id, verification_status, credentials_summary, specialties, review_note, reviewed_by_user_id, reviewed_at, created_at
- `mechanic_documents`: id, mechanic_id, document_type, storage_key, media_type, size_bytes, created_at
- `branch_mechanics`: branch_id, mechanic_id
- `appointments`: id, case_id, branch_id, user_id, consent_id, requested_at, confirmed_at, status, shared_data_json, created_at
- `case_assignments`: id, case_id, mechanic_id, branch_id, appointment_id, assigned_by_user_id, status, assigned_at, responded_at, updated_at
- `case_shares`: id, assignment_id, case_id, scope, consent_id, created_at
- `case_messages`: id, case_id, assignment_id, sender_user_id, kind, body, created_at
- `repair_outcomes`: id, case_id, assignment_id, mechanic_id, confirmed_fault_id, confirmed_fault_title, diagnosis_summary, work_summary, parts_json, resolved, customer_confirmed, customer_confirmed_at, customer_disputed_at, created_at
- `suggestion_feedback`: id, case_id, suggestion_id, author_user_id, author_kind, verdict, created_at, updated_at
- `label_records`: id, case_id, repair_outcome_id, confirmed_fault_id, knowledge_version_id, labeled_by_user_id, labeler_kind, verification_method, label_status, reviewed_by_user_id, reviewed_at, created_at, updated_at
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
- `service_branches.location_geography` Faz 7'de eklendi.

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

## Faz 5 uygulaması

Faz 5 tabloları `apps/api/alembic/versions/0004_faz05_knowledge_base.py` ile oluşturulur. İşleyiş [KNOWLEDGE_BASE_GUIDE.md](KNOWLEDGE_BASE_GUIDE.md) içinde anlatılır.

- `fault_knowledge` kaydın çalışma kopyasıdır. `review_status`: `draft | in_review | approved | published | deprecated`. `severity`: `low | medium | high | critical`. `evidence_level`: `low | medium | high` (OD-11 kararına kadar geçici ölçek); taslakta boş olabilir, yayında zorunludur.
- `verification_steps`, `safe_user_actions`, `professional_actions`, `fault_codes` ve `warning_lights` metin listeleridir.
- `revision` çalışma kopyasının sürüm numarasıdır. `active_revision` motorun kullanabildiği yayımlanmış sürümdür; yayında sürüm yoksa boştur.
- `fault_variant_scopes` bir kayda birden çok kapsam bağlar. `make_id` ve `model_id` zorunludur; diğer alanlar boşsa kısıt uygulanmaz.
- `fault_symptom_links.symptom_code` triyaj kural setindeki belirti kataloğunu kullanır. `(fault_id, symptom_code)` benzersizdir. `conditions_json` `when` koşulunu tutar.
- `knowledge_sources.source_type`: `manufacturer_bulletin | licensed_provider | service_record | public_foreign | forum_or_social | synthetic`. `license_notes` ve `usage_scope` zorunludur. `source_url` veya `document_reference` alanlarından en az biri dolu olmalıdır.
- `knowledge_reviews.decision`: `approved | changes_requested`. `content_hash` incelenen içeriğin özetidir.
- `knowledge_versions` yayımlanan her sürümün değiştirilemez kopyasıdır. `(fault_id, revision)` benzersizdir.
- `kb_releases` canlı bilgi tabanındaki her değişikliği (`publish | deprecate`) kaydeder. `kb_version` `kb-000001` biçimindedir ve benzersizdir.
- `knowledge_versions` ve `kb_releases` üzerindeki güncelleme ve silme işlemleri veritabanı tetikleyicileriyle reddedilir. Kullanıcı bağlantıları bu nedenle `RESTRICT` olarak tanımlıdır.

## Faz 6 uygulaması

Faz 6 tablosu `apps/api/alembic/versions/0005_faz06_diagnostic_suggestions.py` ile oluşturulur. İşleyiş [DIAGNOSIS_ENGINE.md](DIAGNOSIS_ENGINE.md) içinde anlatılır.

- `diagnostic_suggestions` her değerlendirmenin önerilerini saklar. Aynı değerlendirmenin satırları `evaluation_id` ile gruplanır; `(evaluation_id, rank)` benzersizdir.
- `confidence_band`: `low | medium | high`. Olasılık veya puan alanı yoktur.
- `knowledge_version_id` kullanılan değiştirilemez bilgi tabanı kaydını gösterir. `why_matched` eşleşme gerekçelerini (`rule`, `text`) tutar.
- `engine_version` motor uygulamasının ve `config/engine.yaml` ayarlarının sürümüdür. `kb_version` değerlendirme anındaki canlı bilgi tabanı sürümüdür.
- Öneri üretmeyen değerlendirmeler yalnızca `audit_logs` içinde `case.evaluated` olarak izlenir.
- Vaka silindiğinde öneriler de silinir.

## Faz 7 uygulaması

Faz 7 değişiklikleri `apps/api/alembic/versions/0006_faz07_service_network.py` ile uygulanır. İşleyiş [SERVICE_NETWORK.md](SERVICE_NETWORK.md) içinde anlatılır.

- `service_branches.location_geography` PostGIS `geography(Point,4326)` alanıdır ve GiST indeksi (`ix_service_branches_location_geography`) vardır. Adres çözümlenemezse boş kalır. SQLite testlerinde WKT metni olarak tutulur.
- `service_branches.verification_status` (`pending | verified | suspended`) şube bazında doğrulamayı tutar. Migration öncesi şubeler şirketin durumunu devralır.
- `hours_json` gün (`mon`–`sun`) → `{"open": "HH:MM", "close": "HH:MM"}` eşlemesidir. Listede olmayan gün kapalıdır; alan boşsa çalışma saati bilinmiyor kabul edilir.
- `capacity_per_day` günlük randevu kapasitesidir. Boş veya 0 ise randevu alınamaz. `service_area_km` şubenin bildirdiği hizmet alanıdır.
- `is_sponsored` yalnızca platform yöneticisi tarafından değiştirilir.
- `service_companies.is_synthetic` sentetik kayıtları işaretler.
- `service_specialties.specialty_code`: `general | engine | transmission | brakes | suspension | electrical | climate | tires | body`. `(branch_id, specialty_code)` benzersizdir.
- `service_applications.status`: `submitted | in_review | approved | rejected | suspended`.
- `service_documents.document_type`: `tax_certificate | business_license | other`. Dosya özel depoda rastgele `storage_key` ile tutulur; özgün dosya adı saklanmaz.
- `phone_verifications.code_hash` tek kullanımlık kodun anahtarlı özetidir. Doğrulama yalnızca şubenin güncel telefonu için geçerlidir.
- `appointments.status`: `requested | confirmed | rejected | cancelled`. Her randevu zorunlu ve benzersiz bir `consent_id` ile `consents` kaydına bağlıdır. `shared_data_json` kullanıcının onayladığı alanların kopyasıdır; onay geri alınınca boşaltılır.
- `consents.purpose` değerleri: `location_search` ve `appointment_share`. Kullanıcının arama konumu hiçbir tabloda tutulmaz.
- Vaka silindiğinde bağlı randevular da silinir.

## Faz 8 uygulaması

Faz 8 değişiklikleri `apps/api/alembic/versions/0007_faz08_mechanic_cases.py` ile uygulanır. İşleyiş [MECHANIC_PANEL.md](MECHANIC_PANEL.md) içinde anlatılır.

- `mechanics.verification_status`: `pending | verified | suspended`. Varsayılan `pending`. `specialties` servis uzmanlık kodlarının listesidir.
- `mechanic_documents.document_type`: `identity | qualification | other`. Dosya özel depoda rastgele `storage_key` ile tutulur; özgün dosya adı saklanmaz.
- `case_assignments.status`: `offered | accepted | declined | in_progress | completed | cancelled`. Her atama bir randevuya ve o randevunun şubesine bağlıdır. `responded_at` ustanın kabul veya ret zamanıdır.
- `case_shares.scope`: `symptoms | attachments | vehicle | contact`. Her onay ayrı bir satır ve benzersiz bir `consents` kaydıdır. Onay, bağlı `consents.withdrawn_at` boşken geçerlidir. Yeniden verilen onay yeni satır oluşturur. Onay yalnızca verildiği atama için geçerlidir.
- `consents.purpose` değerlerine `case_share.symptoms`, `case_share.attachments`, `case_share.vehicle` ve `case_share.contact` eklendi.
- `case_messages.kind`: `message | question | offer`. `body` HTML kaçışlaması uygulanmış metindir. Mesajlar atamaya bağlıdır.
- `repair_outcomes` her atama için en fazla bir kayıttır. `confirmed_fault_id` isteğe bağlıdır ve yalnızca yayındaki bilgi tabanı kaydını gösterir; `confirmed_fault_title` o anki yayımlanmış başlıktır. `diagnosis_summary`, `work_summary` ve `parts_json` içindeki adlar HTML kaçışlamalıdır.
- `repair_outcomes.customer_confirmed` varsayılan olarak `false` değerindedir. Yalnızca vaka sahibi değiştirebilir. Veritabanı kısıtı `customer_confirmed` ile `customer_confirmed_at` alanlarının tutarlı olmasını ve teyit ile itirazın birlikte bulunmamasını sağlar.
- Vaka silindiğinde bağlı atama, paylaşım, mesaj ve onarım sonucu kayıtları da silinir.

## Faz 9 uygulaması

Faz 9 değişiklikleri `apps/api/alembic/versions/0008_faz09_feedback_and_labels.py` ile uygulanır. Etiketleme kuralları [ML_LABEL_GUIDE.md](ML_LABEL_GUIDE.md), dışa aktarım alanları [DATA_DICTIONARY.md](DATA_DICTIONARY.md) içinde anlatılır.

- `suggestion_feedback` bir öneriye verilen yapılandırılmış görüştür. `author_kind`: `owner | mechanic`. `verdict`: `accurate | inaccurate | unsure`. `(suggestion_id, author_user_id)` benzersizdir; yeni görüş öncekini günceller. Serbest metin tutulmaz. Bu kayıtlar tek başına eğitim etiketi değildir.
- `label_records` bir onarım sonucuna dayanan arıza etiketidir. `confirmed_fault_id` bilgi tabanı kaydını, `knowledge_version_id` etiketleme anındaki yayımlanmış sürümü gösterir.
- `label_records.labeled_by_user_id` etiketleyen kullanıcıdır. `labeler_kind`: `mechanic | expert`. `verification_method`: `diagnostic_test | visual_inspection | part_replacement | road_test`.
- `label_records.label_status`: `proposed | verified | disputed | rejected`. Varsayılan `proposed`. Veritabanı kısıtı `verified` için etiketleyenden farklı bir `reviewed_by_user_id` ve `reviewed_at` zorunlu kılar.
- `consents.purpose` değerlerine `ml_training_data` eklendi. Migration bu amaçla kayıt oluşturmaz; etkin kayıt yoksa izin kapalıdır. `uq_consents_active_ml_training_data` kısmi benzersiz indeksi kullanıcı başına en fazla bir etkin izin tutar. Geri çekme `withdrawn_at` ile yapılır; yeniden verilen izin yeni satırdır.
- Vaka silindiğinde bağlı geri bildirim ve etiket kayıtları da silinir.

## Veri ilkeleri

- VIN/plaka gibi tanımlayıcılar gerekmiyorsa toplanmaz; gerekiyorsa şifreleme, erişim kısıtı ve saklama süresi uygulanır.
- Araç katalog kaydı ile kullanıcıya ait araç kaydı ayrıdır.
- Arıza bilgisi model yılı ve motor kodu gibi varyant ayrıntılarına bağlanır.
- Kronik arıza kaydının kaynağı ve uzman onayı olmadan kullanıcıya kesin bilgi gibi gösterilmez.
- Kullanıcı/usta geri bildirimi ayrı saklanır; ham metin otomatik olarak eğitim etiketi sayılmaz.
- Konum için mümkün olduğunca arama anında ve izinli kullanım; sürekli takip yok.
- Her kritik öneride kullanılan bilgi tabanı sürümü kaydedilir.

## Faz 10 uygulaması

- `mfa_credentials`: id, user_id, secret_encrypted, confirmed_at, last_used_step, recovery_code_hashes, created_at
- `auth_sessions.mfa_verified_at`: oturumun ikinci faktörü geçtiği zaman.
- `users.deleted_at`: hesap silindiğinde anonimleştirilen kullanıcı satırının zamanı.
- `audit_logs` kayıtları veritabanı tetikleyicisiyle değiştirilemez.

## Faz 11 uygulaması

Faz 11 tabloları `apps/api/alembic/versions/0010_faz11_analytics.py` ile oluşturulur. Olay türleri ve KPI'lar [pilot/KPI_DEFINITIONS.md](pilot/KPI_DEFINITIONS.md) içinde anlatılır.

- `analytics_events`: id, subject_ref, case_ref, event_type, value, created_at. Kullanıcı, vaka veya araç kimliği, serbest metin, VIN, plaka ve koordinat tutulmaz. `value` olay türüne göre sınırlanmış bir tam sayıdır.
- `analytics_subjects`: id, consent_id, subject_ref, pseudonym_key, created_at. Etkin analitik iznini takma kimliğe bağlar. `subject_ref` ve `case_ref`, izne özel rastgele anahtarla HMAC-SHA256 kullanılarak üretilir.
- `consents.purpose` değerlerine `analytics` eklendi. Migration bu amaçla kayıt oluşturmaz; etkin kayıt yoksa izin kapalıdır. `uq_consents_active_analytics` kısmi benzersiz indeksi kullanıcı başına en fazla bir etkin izin tutar.
- İzin geri çekildiğinde veya hesap silindiğinde kullanıcının olayları ve takma kimlik eşlemesi silinir. Vaka ya da araç silindiğinde ilgili olaylar silinir.

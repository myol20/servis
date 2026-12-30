# API Sözleşmesi Taslağı

Tüm endpoint'ler `/api/v1` altında; JSON; Pydantic validasyonu; standart hata formatı.

## Auth
- `POST /auth/register` — `{name, email, password, phone?}` → `202`. Mevcut e-posta için de aynı yanıt döner.
- `POST /auth/login` — `{email, password}` → `200` kullanıcı özeti ve `oto_session` çerezi. Hata `401 invalid_credentials`, sınır aşımı `429`.
- `POST /auth/logout` → `204`.
- `GET /auth/me` → oturumdaki kullanıcı.
- `POST /auth/forgot-password` — `{email}` → `202`.
- `POST /auth/reset-password` — `{token, new_password}` → `204`. Geçersiz, süresi geçmiş veya kullanılmış token `400 invalid_reset_token`.

- `GET /auth/mfa` → `{required, enabled, verified}`
- `POST /auth/mfa/enroll` — `{password}` → `{secret, otpauth_uri}`
- `POST /auth/mfa/confirm` — `{code}` → `{recovery_codes}`
- `POST /auth/mfa/verify` — `{code}` (TOTP veya kurtarma kodu) → `204`
- `POST /auth/mfa/disable` — `{code}` → `204`; zorunlu rollerde `403 mfa_mandatory`

`platform_admin`, `service_manager`, `technical_editor` ve `mechanic` rolleri için MFA zorunludur. Kullanıcı özetindeki `mfa_pending` doğruysa `/auth/me`, `/auth/logout` ve `/auth/mfa*` dışındaki uçlar `403 mfa_required` döner.

Parola 12–128 karakter olmalıdır. Oturum çereziyle yapılan isteklerde istemci `credentials: "include"` kullanır.

## Gizlilik (oturum açmış her kullanıcı)
- `GET /privacy/export` → hesabın verilerini içeren JSON dosyası. Sır içermez; VIN ve plaka maskelidir.
- `POST /privacy/account-deletion` — `{password, confirmation: "HESABIMI SIL"}` → `204`. Hatalı parola `400 invalid_credentials`.

Yükleme uçları zararlı içerikte `422 malware_detected`, tarayıcıya ulaşılamazsa `503 scanner_unavailable` döner.

## Yönetici (`platform_admin`)
- `POST /admin/users/{user_id}/roles` — `{role}`
- `DELETE /admin/users/{user_id}/roles/{role}`
- `PATCH /admin/users/{user_id}/status` — `{status: active | suspended}`

Yetki yanıtları: oturum yoksa `401`, rol yetersizse `403`, kaynak yoksa veya başkasına aitse `404`. Ayrıntılar [ADR-006](decisions/ADR-006-oturum-ve-yetki.md) içindedir.

## Araçlar

Liste yanıtları `{items, total, limit, offset}` biçimindedir; `limit` (1–500) ve `offset` sorgu parametreleriyle sayfalanır.

Katalog (oturum açmış her kullanıcı):
- `GET /vehicle-catalog/makes`
- `GET /vehicle-catalog/models?make_id=`
- `GET /vehicle-catalog/variants?model_id=&year=` — `year` isteğe bağlıdır.

Araç profili (`vehicle_owner`, yalnızca kendi araçları):
- `GET /vehicles`
- `POST /vehicles` → `201`. Ya `variant_id` ya da `verification_reason` (`unknown | not_listed | unsure`) gönderilir. `make_id`, `model_id` ve diğer seçim alanları varyantla uyuşmazsa `422` döner (ör. `model_make_mismatch`). `verification_reason` ile araç `variant_id=null`, `variant_status=pending` olarak oluşur ve doğrulama talebi açılır.
- `GET /vehicles/{vehicle_id}`
- `PATCH /vehicles/{vehicle_id}` — `nickname`, `mileage_km`, `vin`, `plate`, `variant_id` veya `verification_reason`. Kilometre düşüşü `409 mileage_decrease_confirmation_required` döner; `confirm_mileage_decrease: true` ile onaylanır.
- `DELETE /vehicles/{vehicle_id}` → `204`
- `GET /vehicles/{vehicle_id}/mileage-history`
- `GET /vehicles/{vehicle_id}/maintenance-records`
- `POST /vehicles/{vehicle_id}/maintenance-records` — `{performed_on, mileage_km?, maintenance_type, notes?}`
- `DELETE /vehicles/{vehicle_id}/maintenance-records/{record_id}` → `204`
- `GET /vehicles/vin-decode` — `{enabled}`
- `POST /vehicles/vin-decode` — `{vin}` → `{enabled, suggestion, candidates}`. Sonuç yalnızca öneridir; hiçbir kayıt oluşturulmaz.

Bakım kayıtlarında, vaka yanıtlarında ve usta kutusunda `chronic_fault` alanı bulunur: `{fault_id, title, note, is_synthetic}` veya `null`. Kaynağı ustanın doğruladığı onarım sonucu ya da bakım kaydının `fault_id` bağıdır; motorun önerdiği nedenler geçmiş sayılmaz. İtiraz edilen onarım sonucu ve yayında olmayan bilgi kaydı gösterilmez. Usta kutusunda alan yalnızca hem belirtiler hem araç bilgisi paylaşıldıysa dolar.

"Ustaya Sor" (araç sahibi, başka hesapta `404`):
- `POST /vehicles/{vehicle_id}/ask` — `{question, history?, answers?}`. `question` en çok 500 karakterdir; `history` aynı konudaki önceki en çok 9 sorudur. Yanıt `{vehicle, status, answer_source, reply, next_step, safety, matches, questions, disclaimer, engine_version, kb_version}`.

Her soru önce triyajdan geçer. `emergency` ve `urgent` düzeyinde `matches`, `questions` ve güvenli kontroller boş döner; konu geçmişindeki en yüksek düzey korunur. Güven alanı yalnızca `low | medium | high` olur. `answer_source` şu an yalnızca `local` değerini alır; harici AI çağrılmaz. Soru metni saklanmaz ve günlüğe yazılmaz. Sınır kullanıcı başına `QUESTIONS_MAX_PER_USER` ile belirlenir (`429`). Geçersiz ek soru yanıtı `422 invalid_answer` döner.

`vin` ve `plate` yalnızca istekte kabul edilir. Yanıtlarda `vin_masked` ve `plate_masked` (`••••1234`) bulunur. Şifreleme anahtarı yoksa bu alanların kaydı `503 encryption_unavailable` döner.

Katalog yönetimi (`platform_admin`):
- `POST /admin/vehicle-catalog/import` — `{format: csv | json, content, dry_run=true}`. Yanıt `{dry_run, total_rows, valid_rows, created_rows, failed_rows, errors: [{row, field, code, message}]}`. Hata kodları: `invalid_value`, `invalid_row`, `duplicate_in_file`, `duplicate_in_catalog`. Geçerli satırlar hatalı satırlardan bağımsız işlenir. Dry-run veritabanını değiştirmez.
- `GET /admin/variant-requests?status=pending`
- `PATCH /admin/variant-requests/{request_id}` — `{action: approve, variant_id}`, `{action: reject, review_note}` veya `{action: create_variant, new_variant}`. Sonuçlanmış talep `409` döner.

İçe aktarma alanları: `make`, `country?`, `model`, `model_year`, `generation?`, `body_type`, `engine_code?`, `engine_displacement?`, `fuel_type`, `transmission`, `market`, `notes?`. JSON bir liste veya `{"variants": [...]}` nesnesidir.

## Arıza vakası

`vehicle_owner` rolü gerekir; yalnızca kendi vakalarına erişilir. Başkasına ait vaka, araç veya ek `404` döner.

- `GET /diagnostic-cases/symptom-catalog` — belirti kategorileri, uyarı lambaları, kural sürümü ve ek dosya sınırları.
- `GET /diagnostic-cases?vehicle_id=` — sayfalı vaka özeti.
- `POST /diagnostic-cases` → `201`. `{vehicle_id, description?, mileage_km?, symptoms: [{code, severity, when?, onset?}], warning_lights: [code]}`. Triyaj kayıt öncesinde çalışır ve yanıtta `triage` olarak döner.
- `GET /diagnostic-cases/{case_id}`
- `PATCH /diagnostic-cases/{case_id}` — `description`, `mileage_km`, `symptoms`, `warning_lights`, `status`. Belirti girdisi değişirse ek soru yanıtları sıfırlanır ve triyaj yeniden çalışır.
- `DELETE /diagnostic-cases/{case_id}` → `204`
- `POST /diagnostic-cases/{case_id}/symptoms` — `{symptoms: [...]}` ekler veya günceller ve triyajı yeniden çalıştırır.
- `GET /diagnostic-cases/{case_id}/triage` — son triyaj sonucu.
- `POST /diagnostic-cases/{case_id}/triage` — `{answers?: {question_id: option_id}}` ile yeniden değerlendirir.
- `POST /diagnostic-cases/{case_id}/evaluate` — `{fault_codes?: [code], answers?: {question_id: option_id}}`. Gövde isteğe bağlıdır. Yanıt `{case_id, status, message, referral, safety, possible_causes, need_more_information, disclaimer, engine_version, kb_version}`. `status`: `blocked | safety_questions_pending | missing_variant | insufficient_data | no_knowledge | inconclusive | evaluated`. `possible_causes` yalnızca `evaluated` durumunda doludur. Her neden `rank`, `fault_id`, `knowledge_version_id`, `revision`, `title`, `description`, `severity`, `evidence_level`, `is_synthetic`, `confidence_band`, `explanation`, `why_matched`, `caveats`, `source_ids`, `sources`, `next_step`, `safe_user_actions`, `professional_actions`, `published_at` içerir. `need_more_information` en fazla 3 soru (`{id, text, options}`) taşır; yanıtlar sonraki istekte `answers` ile gönderilir. Geçersiz yanıt `422 invalid_diagnosis_answer` döner. Ayrıntılar [DIAGNOSIS_ENGINE.md](DIAGNOSIS_ENGINE.md) içindedir.

Triyaj yanıtı: `level`, `matched_rule_ids`, `rules_version`, `reasons`, `title`, `message`, `drive_advice`, `safe_stop`, `support`, `emergency_call`, `follow_up_questions`, `safe_checks`, `diagnosis_allowed`. `urgent` ve `emergency` seviyelerinde `safe_checks` boş, `diagnosis_allowed` `false` olur.

Ek dosyalar:
- `GET /diagnostic-cases/{case_id}/attachments`
- `POST /diagnostic-cases/{case_id}/attachments?consent=false` → `201`. Gövde ham dosyadır; `Content-Type` medya türünü, `X-File-Extension` uzantıyı bildirir. Desteklenmeyen tür `415 unsupported_media_type`, içerik uyuşmazlığı `415 attachment_content_mismatch`, boyut aşımı `413 attachment_too_large`, boş dosya `422`, dosya sınırı `409` döner. `consent=true` değilse `consent_status=pending` olur.
- `PATCH /diagnostic-cases/{case_id}/attachments/{attachment_id}` — `{consent_status: granted | revoked}`
- `DELETE /diagnostic-cases/{case_id}/attachments/{attachment_id}` → `204`
- `POST /diagnostic-cases/{case_id}/attachments/{attachment_id}/download-url` → `{url, expires_at}`. `url`, `/api/v1` altına eklenir.
- `GET /diagnostic-cases/{case_id}/attachments/{attachment_id}/content?expires=&signature=` — oturum, sahiplik, onay ve imza birlikte doğrulanır. Hatalar: `403 consent_required`, `invalid_signature`, `signature_expired`.

Sonraki fazlar:
- `POST /diagnostic-cases/{case_id}/feedback`

## Bilgi tabanı

`/admin/knowledge-base` altındaki uçlar `technical_editor` ve `platform_admin` rollerine açıktır. `review` yalnızca `technical_editor` tarafından yapılabilir.

- `GET /admin/knowledge-base/faults?review_status=` — sayfalı liste.
- `POST /admin/knowledge-base/faults` → `201`. `{title, description, severity, verification_steps?, safe_user_actions?, professional_actions?, evidence_level?, mileage_min_km?, mileage_max_km?, fault_codes?, warning_lights?, is_synthetic?, scopes?, symptoms?, sources?}`.
- `GET /admin/knowledge-base/faults/{fault_id}`
- `PATCH /admin/knowledge-base/faults/{fault_id}` — yalnızca `draft`. `scopes`, `symptoms` ve `sources` gönderildiğinde liste tümüyle değiştirilir. Yayımlanmış kayıt `409 published_version_immutable` döner.
- `DELETE /admin/knowledge-base/faults/{fault_id}` → `204`. Yalnızca hiç yayımlanmamış taslaklar.
- `GET /admin/knowledge-base/faults/{fault_id}/publish-gate` — `{publishable, issues: [{code, message}]}`.
- `POST /admin/knowledge-base/faults/{fault_id}/submit-review` — `draft → in_review`.
- `POST /admin/knowledge-base/faults/{fault_id}/review` — `{decision: approved | changes_requested, notes?}`. `changes_requested` için `notes` zorunludur. Kendi kaydını inceleme `403 self_approval` döner.
- `POST /admin/knowledge-base/faults/{fault_id}/publish` — `{notes?}`. `approved → published`.
- `POST /admin/knowledge-base/faults/{fault_id}/deprecate` — `{reason}`. Yayındaki sürümü kaldırır.
- `POST /admin/knowledge-base/faults/{fault_id}/new-draft` — yeni sürüm numarasıyla taslak açar.
- `GET /admin/knowledge-base/faults/{fault_id}/reviews`
- `GET /admin/knowledge-base/faults/{fault_id}/versions`
- `GET /admin/knowledge-base/releases`
- `POST /admin/knowledge-base/match` — `{variant_id?, symptoms: [code]}`. Yanıt `{status, message, kb_version, candidates}`. `status`: `matched | missing_input | no_published_knowledge | no_match`. Her aday `why_matched: [{rule, text}]` ve `source_ids` içerir.

Yayın kapısı hataları `422` ile döner: `source_required`, `license_required`, `forum_only_source`, `foreign_source_unverified`, `scope_required`, `scope_matches_no_variant`, `symptom_required`, `evidence_level_required`, `verification_required`, `critical_user_actions`, `synthetic_not_allowed`, `synthetic_marking_required`, `synthetic_source_mismatch`, `approval_required`, `self_approval`, `reviewer_not_authorized`, `approval_stale`. Uygun olmayan durum geçişi `409 invalid_transition` döner.

## Servis arama

`vehicle_owner` rolü gerekir. Yalnızca şirketi ve kendisi doğrulanmış, aktif şubeler döner.

- `GET /services/catalog` — uzmanlıklar, il/ilçe listesi, konum izni durumu ve yarıçap sınırları.
- `GET /services/location-consent` → `{granted, policy_version}`
- `POST /services/location-consent` — `{granted: true, policy_version}`
- `DELETE /services/location-consent` → `204`
- `GET /services/nearby?lat=&lon=&radius_km=10&specialty=` — konum izni yoksa `403 location_consent_required`. `radius_km` 0–100. Geçersiz konum `422 invalid_coordinates`. Koordinatlar saklanmaz ve loglanmaz.
- `GET /services/search?city=&district=&specialty=` — koordinat istemez; `lat` veya `lon` gönderilirse `422 coordinates_not_accepted`.
- `GET /services/map` — doğrulanmış ve aktif tüm şubeler (en çok 500, ada göre) `{items, total}`. Her kayıtta şubenin `coordinates` alanı ve `sponsored_label` (`"Sponsorlu"` veya `null`) bulunur. Konum izni gerekmez; `lat` veya `lon` gönderilirse `422 coordinates_not_accepted`.
- `GET /services/{branch_id}` — şube ayrıntısı ve 14 günlük `availability`.

Arama yanıtı `{mode, organic, sponsored, total, limit, offset}`. `organic` yakın aramada mesafeye, bölge aramasında ada göre sıralanır. `sponsored` en fazla 3 kayıt içerir ve her biri `label: "Sponsorlu"` taşır.

## Randevu

- `POST /appointments/preview` — `{case_id, branch_id, requested_at, share_fields?}` → `{branch_name, company_name, items, policy_version, preview_hash}`. Hiçbir kayıt oluşturmaz. `share_fields`: `vehicle | symptoms | description | phone`.
- `POST /appointments` → `201`. Önizleme gövdesine ek olarak `consent_granted: true`, `policy_version` ve `preview_hash`. Onay yoksa `403 consent_required`, önizleme değiştiyse `409 preview_outdated`.
- `GET /appointments`, `GET /appointments/{appointment_id}`
- `POST /appointments/{appointment_id}/cancel` — talebi iptal eder ve paylaşım onayını geri alır.

Diğer hatalar: `422 invalid_appointment_time`, `422 phone_missing`, `409 case_closed`, `409 branch_closed`, `409 capacity_full`, `409 appointment_exists`, `409 consent_policy_outdated`.

## Servis yönetimi

`/service-management` uçları `service_manager` rolüne açıktır. Başka şirketin kaydı `404` döner.

- `GET /service-management/branches`, `GET /service-management/branches/{branch_id}`
- `PATCH /service-management/branches/{branch_id}` — `name`, `address`, `city`, `district`, `phone`, `hours`, `capacity_per_day`, `service_area_km`, `specialties`, `active`. Doğrulanmamış şube etkinleştirilemez (`409 branch_not_verified`).
- `POST /service-management/branches/{branch_id}/phone-verification` → `201`
- `POST /service-management/branches/{branch_id}/phone-verification/confirm` — `{code}`
- `GET /service-management/branches/{branch_id}/appointments`
- `PATCH /service-management/branches/{branch_id}/appointments/{appointment_id}` — `{decision: confirm | reject}`
- `GET /service-management/applications`
- `POST /service-management/applications` → `201`. `{legal_name | company_id, branch, notes?}` veya mevcut şube için `{branch_id, notes?}`.
- `GET /service-management/applications/{application_id}`
- `POST /service-management/applications/{application_id}/documents?document_type=` → `201`. Gövde ham dosyadır; `X-File-Extension` gerekir. PDF, JPEG ve PNG kabul edilir.
- `GET /service-management/applications/{application_id}/documents/{document_id}/content` — başvuru sahibi veya `platform_admin`.

`platform_admin`:
- `GET /admin/service-applications?status=`
- `PATCH /admin/service-applications/{application_id}` — `{action: start_review | approve | reject | suspend, review_note?}`. Hatalar: `409 invalid_transition`, `422 document_required`, `422 phone_verification_required`, `403 self_approval`.
- `PATCH /admin/service-branches/{branch_id}/sponsorship` — `{is_sponsored}`

## Usta ve vaka devri

Ayrıntılar [MECHANIC_PANEL.md](MECHANIC_PANEL.md) içindedir.

Usta profili (`mechanic`):
- `GET /mechanic/profile` — profil yoksa `404`. `metrics` yanıt süresi ve teyit sayılarını içerir.
- `POST /mechanic/profile` — `{credentials_summary, specialties}`. Profili oluşturur veya günceller. Doğrulanmış profil değişirse `pending` olur; askıdaki profil `403 mechanic_suspended` döner.
- `POST /mechanic/documents?document_type=` → `201`. `identity | qualification | other`. Gövde ham dosyadır; `X-File-Extension` gerekir. Yalnızca `pending` durumunda.
- `GET /mechanics/{mechanic_id}/documents/{document_id}/content` — ustanın kendisi veya `platform_admin`.

`platform_admin`:
- `GET /admin/mechanics?status=`
- `PATCH /admin/mechanics/{mechanic_id}` — `{action: verify | suspend, review_note?}`. Hatalar: `422 document_required`, `422 specialty_required`, `403 self_approval`, `409 invalid_transition`.

`service_manager` (`/service-management/branches/{branch_id}` altında):
- `GET /mechanics`, `POST /mechanics` — `{email}`, `DELETE /mechanics/{mechanic_id}`
- `POST /appointments/{appointment_id}/assignments` → `201`. `{mechanic_id}`. Hatalar: `409 mechanic_not_verified`, `409 assignment_exists`, `409 self_assignment`, `409 case_closed`.
- `GET /assignments`, `POST /assignments/{assignment_id}/cancel`

Vaka sahibi (`/diagnostic-cases/{case_id}/assignments` altında):
- `GET` — atamalar, paylaşım durumu ve onarım sonucu.
- `POST /{assignment_id}/shares` — `{scopes: [symptoms | attachments | vehicle | contact], policy_version}`. Gönderilen liste geçerli izinlerin tamamıdır; boş liste tüm izinleri geri alır.
- `GET /{assignment_id}/messages`, `POST /{assignment_id}/messages` — `{body}`
- `POST /{assignment_id}/repair-outcome/decision` — `{decision: confirm | dispute}`

Usta vakaları (`mechanic`). `case_access` koşulları sağlanmazsa `404` döner:
- `GET /mechanic/cases` — yalnızca erişilebilir vakalar.
- `GET /mechanic/cases/{case_id}` — paylaşılmayan `symptoms`, `attachments`, `vehicle` ve `contact` alanları `null` olur.
- `PATCH /mechanic/cases/{case_id}` — `{action: accept | decline | start}`. Ret sonrası yanıt `null`.
- `PATCH /mechanic/cases/{case_id}/appointment` — `{decision: confirm | reject}`. Ret atamayı iptal eder ve `null` döner.
- `POST /mechanic/cases/{case_id}/attachments/{attachment_id}/download-url`, `GET .../content?expires=&signature=`
- `GET /mechanic/cases/{case_id}/messages`, `POST /mechanic/cases/{case_id}/messages` — `{body, kind?: message | question | offer}`
- `GET /mechanic/cases/{case_id}/fault-options`
- `POST /mechanic/cases/{case_id}/repair-outcome` → `201`. `{confirmed_fault_id?, diagnosis_summary, work_summary, parts?: [{name, quantity}], resolved}`. `customer_confirmed` gönderilirse `422`.

Mesaj gövdesi ve onarım sonucu metinleri HTML kaçışlamalı döner. İstemciler bu metni düz metin olarak göstermelidir. Mesaj sınırı aşılınca `429`, mesajlaşma kapalıyken `409 messaging_closed` döner.

## Geri bildirim ve ML etiketleme

- `GET /consents/ml-training-data` → `{purpose, granted, granted_at, policy_version}`. Varsayılan `granted=false`.
- `POST /consents/ml-training-data` `{granted: true, policy_version}`. `granted=false` için `403 ml_consent_required`, eski sürüm için `409 consent_policy_outdated`.
- `DELETE /consents/ml-training-data` → `204`. İzni geri çeker.
- `GET /diagnostic-cases/{case_id}/suggestions` → son değerlendirmenin önerileri ve çağıranın `my_feedback` değeri.
- `POST /diagnostic-cases/{case_id}/suggestions/{suggestion_id}/feedback` `{verdict: accurate|inaccurate|unsure}`.
- `GET /mechanic/cases/{case_id}/suggestions` ve `POST /mechanic/cases/{case_id}/suggestions/{suggestion_id}/feedback`. Atanmış usta için `symptoms` ve `vehicle` paylaşımı gerekir.
- `GET /mechanic/cases/{case_id}/labels` → ustanın onarım sonucuna bağlı etiketler.
- `POST /mechanic/cases/{case_id}/labels` → `201`. `{repair_outcome_id, confirmed_fault_id, verification_method}`. İzin yoksa `409 ml_consent_required`.
- `GET /labeling/cases` → `technical_editor` için ML izni verilmiş ve onarım sonucu olan vakalar.
- `POST /labeling/cases/{case_id}/labels` → `201`. Uzman etiketi.
- `POST /labeling/labels/{label_id}/review` `{decision: verify|dispute|reject}`. Kendi etiketi için `403 self_approval`; kalite kontrolü geçmezse `409 label_quality_failed`.

Ayrıntılar [ML_LABEL_GUIDE.md](ML_LABEL_GUIDE.md) içindedir.

## Pilot analitiği

- `GET /consents/analytics` → `{purpose, granted, granted_at, policy_version}`. Varsayılan `granted=false`.
- `POST /consents/analytics` `{granted: true, policy_version}`. `granted=false` için `403 analytics_consent_required`, eski sürüm için `409 consent_policy_outdated`.
- `DELETE /consents/analytics` → `204`. İzni geri çeker ve kullanıcının analitik olaylarını siler.
- `POST /diagnostic-cases/{case_id}/satisfaction` `{score: 1..5}` → `204`. İzin kapalıysa `409 analytics_consent_required`, tekrar kayıtta `409 already_recorded`.
- `POST /admin/pilot/cases/{case_id}/reviews` `{kind: "routing" | "triage", failed}` → `204`. `platform_admin` veya `technical_editor`.
- `GET /admin/pilot/kpis?start=&end=` → `{generated_at, start, end, event_count, participant_count, kpis}`. Yalnızca `platform_admin`. Tarihler saat dilimi içermelidir. `target: null` hedefin karar beklediğini gösterir.

## Örnek teşhis isteği

```json
{
  "vehicle_id": "uuid",
  "mileage_km": 142000,
  "symptoms": [
    {"code": "engine_vibration", "severity": "medium", "when": "idle"}
  ],
  "warning_lights": ["check_engine"],
  "description": "Motor rölantide titriyor."
}
```

## Örnek yanıt (kısaltılmış)

```json
{
  "case_id": "uuid",
  "status": "evaluated",
  "safety": {
    "level": "caution",
    "drive_advice": "Aracı zorlamayın ve en kısa sürede kontrol ettirin.",
    "reasons": []
  },
  "possible_causes": [
    {
      "rank": 1,
      "fault_id": "uuid",
      "title": "SENTETİK Örnek Kayıt C",
      "confidence_band": "medium",
      "why_matched": [{"rule": "symptom.engine_vibration", "text": "Birincil belirti eşleşmesi: Motor titriyor"}],
      "source_ids": ["uuid"],
      "next_step": "Bu olası nedenin bir usta veya servis tarafından doğrulanması gerekir."
    }
  ],
  "need_more_information": [
    {
      "id": "condition.engine_vibration",
      "text": "'Motor titriyor' en çok ne zaman oluyor?",
      "options": [{"id": "idle", "label": "Rölantide"}]
    }
  ],
  "disclaimer": "Bu çıktı ön değerlendirmedir; kesin teşhis değildir.",
  "engine_version": "1.0.0+2026.12.1.abcd1234",
  "kb_version": "kb-000006"
}
```

## API kuralları

- `confidence_band`: `low | medium | high`; kalibre edilmemiş yüzde üretme.
- `safety.level`: `normal | caution | urgent | emergency`.
- Kritik güvenlik kuralı teşhis modelinden bağımsız ve öncelikli çalışır.
- Hata cevapları `code`, `message`, `request_id` içerir.
- Yetkilendirme, rate limit, pagination ve audit log uygulanır.
- Yakın servis endpoint'i koordinatları sadece kullanıcı izin verdiyse alır; alternatif il/ilçe araması sunar.

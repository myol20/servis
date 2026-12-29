# API Sözleşmesi Taslağı

Tüm endpoint'ler `/api/v1` altında; JSON; Pydantic validasyonu; standart hata formatı.

## Auth
- `POST /auth/register` — `{name, email, password, phone?}` → `202`. Mevcut e-posta için de aynı yanıt döner.
- `POST /auth/login` — `{email, password}` → `200` kullanıcı özeti ve `oto_session` çerezi. Hata `401 invalid_credentials`, sınır aşımı `429`.
- `POST /auth/logout` → `204`.
- `GET /auth/me` → oturumdaki kullanıcı.
- `POST /auth/forgot-password` — `{email}` → `202`.
- `POST /auth/reset-password` — `{token, new_password}` → `204`. Geçersiz, süresi geçmiş veya kullanılmış token `400 invalid_reset_token`.

Parola 12–128 karakter olmalıdır. Oturum çereziyle yapılan isteklerde istemci `credentials: "include"` kullanır.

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

Triyaj yanıtı: `level`, `matched_rule_ids`, `rules_version`, `reasons`, `title`, `message`, `drive_advice`, `safe_stop`, `support`, `emergency_call`, `follow_up_questions`, `safe_checks`, `diagnosis_allowed`. `urgent` ve `emergency` seviyelerinde `safe_checks` boş, `diagnosis_allowed` `false` olur.

Ek dosyalar:
- `GET /diagnostic-cases/{case_id}/attachments`
- `POST /diagnostic-cases/{case_id}/attachments?consent=false` → `201`. Gövde ham dosyadır; `Content-Type` medya türünü, `X-File-Extension` uzantıyı bildirir. Desteklenmeyen tür `415 unsupported_media_type`, içerik uyuşmazlığı `415 attachment_content_mismatch`, boyut aşımı `413 attachment_too_large`, boş dosya `422`, dosya sınırı `409` döner. `consent=true` değilse `consent_status=pending` olur.
- `PATCH /diagnostic-cases/{case_id}/attachments/{attachment_id}` — `{consent_status: granted | revoked}`
- `DELETE /diagnostic-cases/{case_id}/attachments/{attachment_id}` → `204`
- `POST /diagnostic-cases/{case_id}/attachments/{attachment_id}/download-url` → `{url, expires_at}`. `url`, `/api/v1` altına eklenir.
- `GET /diagnostic-cases/{case_id}/attachments/{attachment_id}/content?expires=&signature=` — oturum, sahiplik, onay ve imza birlikte doğrulanır. Hatalar: `403 consent_required`, `invalid_signature`, `signature_expired`.

Sonraki fazlar:
- `POST /diagnostic-cases/{case_id}/evaluate`
- `POST /diagnostic-cases/{case_id}/feedback`

## Servis ve usta
- `GET /services/nearby?lat=&lon=&radius_km=&specialty=`
- `GET /services/{branch_id}`
- `POST /appointments`
- `GET /mechanic/cases`
- `POST /cases/{case_id}/assignments`
- `POST /cases/{case_id}/messages`
- `POST /cases/{case_id}/repair-outcome`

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

## Örnek yanıt

```json
{
  "case_id": "uuid",
  "safety": {
    "level": "caution",
    "drive_advice": "Kesin karar için kontrol gerekir; kritik belirti varsa aracı kullanmayın.",
    "reasons": []
  },
  "possible_causes": [
    {
      "fault_id": "uuid",
      "title": "Örnek olası neden",
      "confidence_band": "low",
      "why_matched": ["Rölantide titreşim belirtisi"],
      "source_ids": ["uuid"],
      "next_step": "Usta tarafından doğrulama"
    }
  ],
  "need_more_information": ["Soğuk motorda mı, sıcak motorda mı?"],
  "disclaimer": "Bu çıktı ön değerlendirmedir; kesin teşhis değildir."
}
```

## API kuralları

- `confidence_band`: `low | medium | high`; kalibre edilmemiş yüzde üretme.
- `safety.level`: `normal | caution | urgent | emergency`.
- Kritik güvenlik kuralı teşhis modelinden bağımsız ve öncelikli çalışır.
- Hata cevapları `code`, `message`, `request_id` içerir.
- Yetkilendirme, rate limit, pagination ve audit log uygulanır.
- Yakın servis endpoint'i koordinatları sadece kullanıcı izin verdiyse alır; alternatif il/ilçe araması sunar.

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
- `GET /vehicle-catalog/makes`
- `GET /vehicle-catalog/models?make_id=`
- `GET /vehicle-catalog/variants?model_id=&year=`
- `GET /vehicles`
- `POST /vehicles`
- `PATCH /vehicles/{vehicle_id}`
- `DELETE /vehicles/{vehicle_id}`

## Arıza vakası
- `POST /diagnostic-cases`
- `GET /diagnostic-cases/{case_id}`
- `POST /diagnostic-cases/{case_id}/symptoms`
- `POST /diagnostic-cases/{case_id}/attachments`
- `POST /diagnostic-cases/{case_id}/triage`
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

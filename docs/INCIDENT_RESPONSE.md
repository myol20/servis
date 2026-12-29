# Olay Müdahale Planı

Sürüm: 1.0 · Sorumlu kişilerin atanması: **bekliyor** (OD-28) · Bildirim yükümlülüklerinin hukuki incelemesi: **hukuk onayı bekliyor**

## Roller

| Rol | Sorumluluk |
|---|---|
| Olay sorumlusu | Olayı yönetir, kararları ve zaman çizelgesini kaydeder |
| Teknik sorumlu | Tespit, sınırlama, giderme ve kurtarma |
| Hukuk danışmanı | Kişisel veri ihlali değerlendirmesi ve bildirimler |
| Araç mekaniği uzmanı | Güvenlik triyajı veya teşhis hatası içeren olaylar |
| İletişim sorumlusu | Kullanıcı ve servis ortaklarına bilgilendirme |

## Önem dereceleri

| Seviye | Örnek | Hedef ilk müdahale |
|---|---|---|
| SEV-1 | Kişisel veri ihlali, yönetici hesabının ele geçirilmesi, tehlikeli yanlış triyaj, tam kesinti | 15 dakika |
| SEV-2 | Kısmi kesinti, yedekleme hatası, yoğun kaba kuvvet, zararlı dosya yükleme dalgası | 1 saat |
| SEV-3 | Sınırlı hata, düşük etkili güvenlik bulgusu | 1 iş günü |

Hedef süreler öneridir; proje sahibinin onayı bekleniyor.

## Aşamalar

1. **Tespit:** Alarm, log, kullanıcı bildirimi veya güvenlik araştırmacısı bildirimi kayda alınır. `request_id` değerleri toplanır.
2. **Değerlendirme:** Seviye belirlenir; etkilenen veri türleri [KVKK_VERI_ENVANTERI.md](KVKK_VERI_ENVANTERI.md) üzerinden çıkarılır.
3. **Sınırlama:** Aşağıdaki senaryo adımları uygulanır. Kanıtlar silinmez.
4. **Giderme:** Kök neden düzeltilir, sırlar yenilenir, test eklenir.
5. **Kurtarma:** Hizmet kademeli açılır; gerekirse [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) ile yedekten dönülür.
6. **Sonrası inceleme:** 5 iş günü içinde zaman çizelgesi, etki, kök neden ve aksiyonlar yazılır.

## Senaryolar

### Hesap ele geçirme
- `PATCH /api/v1/admin/users/{user_id}/status` ile hesabı `suspended` yapın; oturumlar iptal edilir.
- `audit_logs` içinde kullanıcının işlemlerini inceleyin.
- Parola sıfırlatın ve gerekirse MFA kaydını runbook'taki adımla sıfırlayın.

### Sır sızıntısı
- Sırrı hemen iptal edin ve yenileyin (runbook, anahtar rotasyonu).
- Git geçmişinde başka kopya olup olmadığını gitleaks ile tarayın.
- Sırrın erişebildiği verileri belirleyin.

### Kişisel veri ihlali
- Erişimi kesin ve kanıtları koruyun.
- Hukuk danışmanını derhal bilgilendirin. Kurula ve ilgili kişilere bildirim kararı ve süresi hukuk danışmanı tarafından belirlenir.
- Etkilenen kişi sayısını ve veri kategorilerini belgeleyin.

### Tehlikeli triyaj veya teşhis çıktısı
- İlgili bilgi tabanı kaydını `deprecate` edin.
- Kural seti hatasıysa `rules/safety_rules.yaml` düzeltilir, `version` artırılır ve altın testler çalıştırılır.
- Etkilenen vakalar `triage_results.rules_version` ve `diagnostic_suggestions.kb_version` ile bulunur.

### Zararlı dosya
- `malware_detected` loglarındaki `request_id` ve `threat` incelenir.
- Aynı kaynaktan tekrar varsa hesap askıya alınır.
- ClamAV imzalarının güncel olduğu doğrulanır.

### Veri bozulması veya kaybı
- Yazma işlemlerini durdurun.
- Son sağlam yedeği ayrı bir veritabanına geri yükleyip doğrulayın, ardından geçiş yapın.

## Olay kaydı şablonu

```text
Olay no:
Başlangıç / tespit zamanı:
Seviye:
Olay sorumlusu:
Etkilenen sistem ve veri:
Zaman çizelgesi:
Alınan önlemler:
Bildirim kararı (hukuk):
Kök neden:
Aksiyonlar ve sorumlular:
```

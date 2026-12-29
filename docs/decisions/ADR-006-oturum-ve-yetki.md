# ADR-006 — Oturum Stratejisi ve Yetkilendirme Politikası

## Bağlam

Faz 2 kayıt, giriş, parola sıfırlama, oturum güvenliği ve rol/sahiplik kontrollerini kapsar. MVP'nin tek istemcisi responsive web uygulamasıdır ([ADR-001](ADR-001-mvp-kapsami.md)).

## Karar

### Oturum

Sunucu tarafında tutulan opak oturum kullanılır.

- Token 256 bit rastgele değerdir; `auth_sessions` tablosunda yalnızca SHA-256 özeti saklanır.
- Çerez `HttpOnly`, `Secure` ve `SameSite=Lax` niteliklerini taşır.
- Mutlak süre 12 saat, hareketsizlik süresi 2 saattir (yapılandırılabilir).
- Çıkış, parola sıfırlama ve hesap askıya alma oturumları anında iptal eder.
- Roller her istekte veritabanından okunur.
- Durum değiştiren isteklerde `Origin` başlığı izin verilen kaynaklarla karşılaştırılır.

Gerekçe: Tek bir web istemcisi için anında iptal ve güncel rol bilgisi, durumsuz token'ın sağladığı ölçek avantajından daha önemlidir. Ayrıca yönetilecek bir imza anahtarı yoktur.

### Yetkilendirme

| Durum | Yanıt |
|---|---|
| Geçerli oturum yok | 401 |
| Gerekli rol yok | 403 |
| Kaynak yok veya kullanıcıya ait değil | 404 |

Rol kontrolü kaynak sorgusundan önce yapılır. Olmayan ve başkasına ait kaynak aynı 404 gövdesini döndürür. `platform_admin` rolü sahiplik kontrolünü atlamaz.

Roller: `vehicle_owner`, `mechanic`, `service_manager`, `technical_editor`, `platform_admin`. Kayıt yalnızca `vehicle_owner` atar. Rolü yalnızca `platform_admin` değiştirebilir ve kimse kendi rolünü değiştiremez.

### Hesap sayımı (enumeration)

- Kayıt, yeni ve mevcut e-posta için aynı `202` yanıtını döndürür. Mevcut hesap sahibine bilgilendirme e-postası gönderilir.
- Giriş hatası her durumda aynıdır; bilinmeyen hesapta da hash doğrulaması yapılır.
- Parola sıfırlama isteği her durumda aynı yanıtı döndürür.

### Rate limit

Giriş denemeleri IP+hesap çifti, hesap ve IP bazında sınırlanır. Kayıt ve sıfırlama uçları da sınırlıdır. Sayaçlar süreç belleğinde tutulur.

## Alternatifler

1. **Kısa ömürlü JWT:** Durumsuz doğrulama sağlar. Anında iptal için denylist veya refresh token deposu gerektiğinden tercih edilmedi.
2. **Mükerrer kayıtta hata kodu:** Kullanıcıya daha açık bilgi verir; ancak durum kodu hesabın varlığını açığa çıkarır.

## Sonuçlar

- Her kimlik doğrulamalı istek bir oturum sorgusu yapar.
- Birden fazla API süreci çalıştırılırsa rate limit için paylaşılan bir depo gerekir.
- Ters vekil arkasında istemci IP'sinin doğru aktarılması yapılandırılmalıdır.

## Durum

**Uygulandı** — Faz 2 kapsamında teknik karar olarak hayata geçirildi.

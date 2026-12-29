# Usta Paneli ve Vaka Devri

Faz 8 kapsamında usta doğrulaması, vaka ataması, paylaşım onayı, mesajlaşma ve onarım sonucu uygulanır.

## Usta doğrulaması

1. Platform yöneticisi kullanıcıya `mechanic` rolünü verir.
2. Usta deneyim özetini ve uzmanlık alanlarını girer, belge yükler.
3. Platform yöneticisi ustayı doğrular veya askıya alır. Doğrulama için en az bir belge ve bir uzmanlık alanı gerekir.
4. Doğrulanmış usta profilini değiştirirse yeniden doğrulama bekler.

Belgeler PDF, JPEG veya PNG olabilir ve servis belgeleriyle aynı özel depoda rastgele anahtarla tutulur. Belgeyi yalnızca ustanın kendisi ve platform yöneticisi indirebilir.

## Vaka devri

1. Araç sahibi bir şubeden randevu ister.
2. Servis yöneticisi bu talebi şubesine bağlı doğrulanmış bir ustaya atar ([OD-18](OPEN_DECISIONS.md)).
3. Araç sahibi paylaşmak istediği bilgileri seçer.
4. Usta vakayı kabul eder veya reddeder. Ret durumunda yönetici başka bir usta atayabilir.
5. Usta yazışır, ek soru veya teklif gönderir ve randevuyu onaylar ya da reddeder ([OD-14](OPEN_DECISIONS.md)).
6. Usta teşhis ve onarım sonucunu girer; atama tamamlanır.
7. Araç sahibi sonucu teyit eder veya itiraz eder. Giderilmiş bir arıza teyit edilirse vaka kapanır.

`offered → accepted | declined`, `accepted → in_progress`, `accepted | in_progress → completed`. Açık atamalar servis yöneticisi tarafından, randevu iptali veya reddiyle ya da usta şubeden çıkarıldığında `cancelled` olur.

## `case_access`

Ustanın vaka erişimi `apps/api/app/services/case_access.py` içinde her istekte yeniden değerlendirilir. Şu koşulların tamamı gerekir:

1. Usta `verified` ve hesabı etkindir.
2. Vaka bu ustaya atanmıştır ve atama `offered`, `accepted`, `in_progress` veya `completed` durumundadır.
3. Usta atamanın şubesine bağlıdır; şube ve şirketi doğrulanmış ve etkindir.
4. Araç sahibi bu atama için en az bir paylaşım onayı vermiştir.
5. Bağlı randevu etkindir ve randevu onayı geri alınmamıştır.

Koşullardan biri sağlanmazsa `404` döner. Vaka kutusu aynı kuralı kullanır.

## Paylaşım onayı

| Kapsam | Paylaşılan bilgi |
|---|---|
| `symptoms` | Belirtiler, uyarı lambaları, açıklama, güvenlik seviyesi |
| `attachments` | Onaylı fotoğraf ve ses kayıtları |
| `vehicle` | Varyant bilgisi ve kilometre |
| `contact` | Ad soyad ve telefon |

Her kapsam ayrı açılır ve geri alınır. Onay atamaya özeldir; yeni ustaya yeniden onay gerekir. VIN, plaka ve e-posta paylaşılmaz. Randevu talebinde servis yöneticisiyle paylaşılan kopya ustaya aktarılmaz.

## Mesajlaşma

Mesajlar atamaya bağlıdır ve yalnızca `accepted` ile `in_progress` durumlarında gönderilebilir. Metin HTML kaçışlamasıyla saklanır ve döner; web arayüzü metni düz metin düğümü olarak gösterir. Gönderim kullanıcı ve atama bazında sınırlıdır.

## Onarım sonucu

`customer_confirmed` varsayılan olarak `false` olur ve yalnızca vaka sahibi teyit edebilir. Usta isteğinde bu alan kabul edilmez. Sonuçlar bilgi tabanına otomatik eklenmez.

## Ölçüm

Usta profilinde atanan, yanıtlanan ve tamamlanan vaka sayıları, ortalama yanıt süresi ve teyit edilen sonuç sayısı gösterilir.

## Açık noktalar

- Doğrulama belgeleri listesi ([OD-31](OPEN_DECISIONS.md)) ve onay metinleri ([OD-30](OPEN_DECISIONS.md)).
- Yeni atama ve mesajlar için bildirim yoktur; kullanıcı sayfayı yeniler.
- Rate limit süreç içi bellekte tutulur.
- Yönetici için toplu usta performans panosu.

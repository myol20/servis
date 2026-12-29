# Açık Kararlar

Faz 0'da doğrulanamayan veya onay bekleyen maddeler aşağıdadır. Girdi sahipleri rol olarak yazılmıştır. Karar verildiğinde ilgili ADR güncellenir ve madde kapatılır.

## Onay

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-01 | MVP kapsamı, risk kaydı ve veri kaynağı politikasının onayı | Proje sahibi | Onay veya düzeltme talepleri | ADR-001, ADR-004, RISK_REGISTER | Karar bekliyor |

## Pilot bölge

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-02 | Pilot il ve ilçeler | Proje sahibi | Aday bölgeler, kriter ağırlıkları ve nihai seçim | ADR-002 | Karar bekliyor |
| OD-03 | İlk servis ortakları ve ustalar | Proje sahibi | Doğrulanmış ortak listesi ve işbirliği onayı | ADR-002 | Karar bekliyor |
| OD-04 | Pilot büyüklüğü, süresi ve KPI hedefleri | Proje sahibi | Kullanıcı ve servis sayısı, süre, hedef değerler | ADR-002 | Karar bekliyor |

## Araç kapsamı

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-05 | İlk marka, model ve varyantlar | Proje sahibi ve araç mekaniği uzmanı | Onaylı varyant listesi | ADR-003 | Karar bekliyor |
| OD-06 | Araç kataloğu veri kaynağı | Proje sahibi | Lisanslı veya izinli katalog kaynağı ve koşulları | ADR-003 | Karar bekliyor |
| OD-07 | Elektrikli/hibrit araçların ilk kapsama alınması | Proje sahibi ve araç mekaniği uzmanı | Kapsam kararı ve yüksek voltaj uzmanlığı durumu | ADR-003 | Karar bekliyor |

## Veri ve uzmanlık

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-08 | Somut kronik arıza veri kaynakları | Proje sahibi ve araç mekaniği uzmanı | Kaynak listesi ve erişim yöntemi | ADR-004 | Karar bekliyor |
| OD-09 | Kaynak lisanslarının hukuki incelemesi | Hukuk danışmanı | Her kaynak için kullanım izni değerlendirmesi | ADR-004 | Karar bekliyor |
| OD-10 | Bilgi tabanı uzman onayı ve editör rolü | Proje sahibi | Uzman ataması, rol ayrımı ve onay süreci | ADR-004, PERSONAS_AND_FLOWS | Karar bekliyor |
| OD-11 | Kanıt düzeyi tanımları ve gözden geçirme aralığı | Araç mekaniği uzmanı | Kanıt düzeyi ölçeği ve güncelleme sıklığı | ADR-004 | Karar bekliyor |

## Ürün kapsamı ayrıntıları

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-12 | Ziyaretçinin görebileceği sınırlı bilgi | Proje sahibi | Kayıtsız erişilebilecek içerik listesi | ADR-001, PERSONAS_AND_FLOWS | Karar bekliyor |
| OD-13 | Video eki (PRD'de var, Faz 4 planında yok) | Proje sahibi | MVP'ye dahil edilip edilmeyeceği | ADR-001 | Karar bekliyor |
| OD-14 | Randevu onayı ve takvim davranışı | Proje sahibi | Onaylayan rol, durumlar ve kapasite kuralı | ADR-001 | Karar bekliyor |
| OD-15 | Servis puanı (PRD'de var, faz planında tanımlı değil) | Proje sahibi | MVP'de gösterilip gösterilmeyeceği ve hesaplama yöntemi | ADR-001 | Karar bekliyor |
| OD-16 | Sponsorlu listeleme (Faz 7'de alan var, ödeme MVP dışı) | Proje sahibi | MVP'de etkin olup olmayacağı | ADR-001 | Karar bekliyor |
| OD-17 | Şikâyet, itiraz ve temel raporların kapsamı | Proje sahibi | MVP'de yer alacak akışlar ve raporlar | ADR-001 | Karar bekliyor |
| OD-18 | Vakanın ustaya atanması | Proje sahibi | Atamayı kimin yaptığı ve atama kuralı | ADR-001, PERSONAS_AND_FLOWS | Karar bekliyor |
| OD-19 | Telefonla iletişim yöntemi | Proje sahibi | Numara gösterimi, maskeli arama veya yalnızca mesajlaşma | ADR-001, ADR-005 | Karar bekliyor |

## Sağlayıcılar

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-20 | Sağlayıcı bütçesi ve beklenen kullanım hacmi | Proje sahibi | Aylık bütçe ve tahmini hacim | ADR-005 | Karar bekliyor |
| OD-21 | Harita/geocoding sağlayıcısı | Proje sahibi ve teknik sorumlu | Güncel fiyat, kota ve lisans karşılaştırması ile seçim | ADR-005 | Karar bekliyor |
| OD-22 | SMS sağlayıcısı | Proje sahibi ve teknik sorumlu | Teklif karşılaştırması ve seçim | ADR-005 | Karar bekliyor |
| OD-23 | E-posta sağlayıcısı ve gönderici alan adı | Proje sahibi ve teknik sorumlu | Sağlayıcı seçimi ve alan adı | ADR-005 | Karar bekliyor |
| OD-24 | Harici AI sağlayıcısı ihtiyacı | Proje sahibi ve teknik sorumlu | İhtiyaç olup olmadığı; varsa kullanım alanı ve sağlayıcı | ADR-005 | Karar bekliyor |
| OD-25 | VIN çözümleme sağlayıcısı | Proje sahibi ve teknik sorumlu | Kullanılıp kullanılmayacağı ve sağlayıcı | ADR-003, ADR-005 | Karar bekliyor |
| OD-26 | Bulut barındırma ve dosya depolama | Proje sahibi, teknik sorumlu ve hukuk danışmanı | Sağlayıcı, veri bölgesi ve aktarım değerlendirmesi | ADR-005 | Karar bekliyor |

## Doğrulama, güvenlik ve hukuk

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-27 | Personaların doğrulanması | Proje sahibi | Kullanıcı, usta ve servis görüşmelerinden bulgular | PERSONAS_AND_FLOWS | Karar bekliyor |
| OD-28 | Risk ve onay rollerine kişi ataması | Proje sahibi | Her rol için sorumlu kişi | RISK_REGISTER | Karar bekliyor |
| OD-29 | Güvenlik triyajı kuralları ve mesajlarının uzman onayı | Araç mekaniği uzmanı | Onaylı kural seti ve mesaj metinleri | RISK_REGISTER (R-01) | Karar bekliyor |
| OD-30 | KVKK hukuki dayanakları, saklama süreleri ve metinler | Hukuk danışmanı | Aydınlatma, rıza, saklama-imha ve ilgili kişi başvuru süreci | RISK_REGISTER (R-03) | Karar bekliyor |
| OD-31 | Servis ve usta doğrulama belgeleri ile ortaklık sözleşmesi | Proje sahibi ve hukuk danışmanı | İstenen belgeler ve sözleşme metni | RISK_REGISTER (R-09) | Karar bekliyor |
| OD-32 | Sorumluluk sınırı ve kullanıcı sözleşmesi | Hukuk danışmanı | Ön değerlendirme uyarısı ve kullanım koşulları | RISK_REGISTER (R-14) | Karar bekliyor |
| OD-33 | ML için yeterli veri eşiği | Veri/ML uzmanı ve proje sahibi | Eğitim öncesi asgari veri ve kalite ölçütleri | ADR-001, ADR-005 | Karar bekliyor |

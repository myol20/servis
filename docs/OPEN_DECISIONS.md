# Açık Kararlar

Proje sahibinin verdiği kararlar ilk bölümde, hâlâ bekleyen maddeler sonraki bölümlerde yer alır. Girdi sahipleri rol olarak yazılmıştır.

## Karara bağlananlar

| ID | Madde | Karar | Durum |
|---|---|---|---|
| OD-01 | MVP kapsamı, risk kaydı ve veri kaynağı politikası | Proje sahibi onayladı. | Kabul |
| OD-07 | Elektrikli/hibrit araçlar | İlk kapsama alınmaz; sonraki aşamada değerlendirilir. | Kabul |
| OD-12 | Ziyaretçi içeriği | Ürün tanıtımı, nasıl çalışır ve gizlilik bilgisi. | Kabul |
| OD-13 | Video eki | MVP dışında; yalnızca fotoğraf ve ses. | Kabul |
| OD-14 | Randevu onayı | Servis yöneticisi veya atanan usta onaylar ya da reddeder. | Kabul |
| OD-15 | Servis puanı | MVP'de gösterilmez; pilottan sonra değerlendirilir. | Kabul |
| OD-16 | Sponsorlu listeleme | MVP'de kapalı. | Kabul |
| OD-17 | Şikâyet ve raporlar | Basit şikâyet bildirimi ve yönetici incelemesi; vaka, randevu ve onay bekleyen kayıt sayıları. | Kabul |
| OD-18 | Vaka ataması | Servis yöneticisi atar; usta kabul eder veya reddeder. | Kabul |
| OD-19 | İletişim yöntemi | Uygulama içi mesajlaşma; telefon numarası ayrı onayla paylaşılır. | Kabul |
| OD-24 | Harici AI | MVP'de kullanılmaz; yalnızca kural tabanlı motor. | Kabul |
| OD-25 | VIN çözümleme | MVP'de kullanılmaz; VIN isteğe bağlı saklanır. | Kabul |

## Pilot bölge

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-02 | Pilot il ve ilçeler | Proje sahibi | Aday bölgeler, kriter ağırlıkları ve nihai seçim | ADR-002 | Karar bekliyor |
| OD-03 | İlk servis ortakları ve ustalar | Proje sahibi | Doğrulanmış ortak listesi ve işbirliği onayı | ADR-002 | Karar bekliyor |
| OD-04 | Pilot büyüklüğü, süresi ve KPI hedefleri | Proje sahibi | Kullanıcı ve servis sayısı, süre, hedef değerler | ADR-002 | Karar bekliyor |
| OD-35 | Analitik izni metni ve analitik verisinin saklama süresi | Hukuk danışmanı | Onaylı rıza metni ve saklama-imha süresi | pilot/PILOT_PLAN | Karar bekliyor |
| OD-36 | Triyaj ve yönlendirme inceleme süreci | Proje sahibi ve araç mekaniği uzmanı | İncelenecek vakaların seçimi, erişim yetkisi ve inceleme sıklığı | pilot/KPI_DEFINITIONS | Karar bekliyor |
| OD-37 | Ölçekleme kapılarının eşikleri ve büyüme takvimi | Proje sahibi | Kapı eşikleri, asgari örneklem ve aşama tarihleri | pilot/SCALING_PLAN | Karar bekliyor |

## Araç kapsamı

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-05 | İlk marka, model ve varyantlar | Proje sahibi ve araç mekaniği uzmanı | Onaylı varyant listesi | ADR-003 | Karar bekliyor |
| OD-06 | Gerçek araç kataloğu veri kaynağı (geliştirmede sentetik veri) | Proje sahibi | Lisanslı veya izinli katalog kaynağı ve koşulları | ADR-003 | Karar bekliyor |

## Veri ve uzmanlık

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-08 | Somut kronik arıza veri kaynakları (geliştirmede sentetik veri) | Proje sahibi ve araç mekaniği uzmanı | Kaynak listesi ve erişim yöntemi | ADR-004 | Karar bekliyor |
| OD-09 | Kaynak lisanslarının hukuki incelemesi | Hukuk danışmanı | Her kaynak için kullanım izni değerlendirmesi | ADR-004 | Karar bekliyor |
| OD-10 | Teknik editör rolüne uzman ataması (ayrı rol kabul edildi) | Proje sahibi | Rolü üstlenecek uzman | ADR-004, PERSONAS_AND_FLOWS | Karar bekliyor |
| OD-11 | Kanıt düzeyi tanımları ve gözden geçirme aralığı | Araç mekaniği uzmanı | Kanıt düzeyi ölçeği ve güncelleme sıklığı | ADR-004 | Karar bekliyor |

## Sağlayıcılar

Sağlayıcılar pilot öncesinde seçilecektir. Geliştirmede sahte adapter kullanılır.

| ID | Madde | Kimden | Beklenen girdi | İlgili belge | Durum |
|---|---|---|---|---|---|
| OD-20 | Sağlayıcı bütçesi ve beklenen kullanım hacmi | Proje sahibi | Aylık bütçe ve tahmini hacim | ADR-005 | Karar bekliyor |
| OD-21 | Harita/geocoding sağlayıcısı | Proje sahibi ve teknik sorumlu | Güncel fiyat, kota ve lisans karşılaştırması ile seçim | ADR-005 | Karar bekliyor |
| OD-22 | SMS sağlayıcısı | Proje sahibi ve teknik sorumlu | Teklif karşılaştırması ve seçim | ADR-005 | Karar bekliyor |
| OD-23 | E-posta sağlayıcısı ve gönderici alan adı | Proje sahibi ve teknik sorumlu | Sağlayıcı seçimi ve alan adı | ADR-005 | Karar bekliyor |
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
| OD-34 | Teşhis motoru ağırlıkları ve güven bandı eşikleri | Araç mekaniği uzmanı | Onaylı `config/engine.yaml` değerleri | DIAGNOSIS_ENGINE | Karar bekliyor |

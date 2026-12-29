# KVKK Veri Envanteri (Taslak)

Bu taslak, Faz 2'de oluşturulan veri modelinin teknik bir dökümüdür. Hukuki görüş değildir. Hukuki dayanaklar ve saklama süreleri [OD-30](OPEN_DECISIONS.md) kapsamında hukuk danışmanı tarafından belirlenecektir; netleşmemiş her alan "Karar bekliyor" olarak bırakılmıştır.

## Envanter

| Veri türü | Alanlar / konum | Amaç | Hukuki dayanak adayı | Saklama süresi |
|---|---|---|---|---|
| Kimlik | `users.name` | Hesap sahibini tanımlama | Karar bekliyor | Karar bekliyor |
| İletişim (e-posta) | `users.email` | Giriş, parola sıfırlama ve hesap bildirimleri | Karar bekliyor | Karar bekliyor |
| İletişim (telefon, isteğe bağlı) | `users.phone` | Kullanıcıyla iletişim | Karar bekliyor | Karar bekliyor |
| Kimlik doğrulama sırrı | `users.password_hash` (Argon2id) | Kullanıcının kimliğini doğrulama | Karar bekliyor | Karar bekliyor |
| Hesap durumu ve yetki | `users.status`, `users.created_at`, `user_roles` | Erişim kontrolü ve hesap yönetimi | Karar bekliyor | Karar bekliyor |
| Oturum kaydı | `auth_sessions` (token hash'i, zaman damgaları), oturum çerezi | Oturumun sürdürülmesi ve iptali | Karar bekliyor | Karar bekliyor |
| İki adımlı doğrulama | `mfa_credentials` (şifreli TOTP sırrı, kurtarma kodu özetleri), `auth_sessions.mfa_verified_at` | Personel hesaplarının korunması | Karar bekliyor | Karar bekliyor |
| Hesap silme izi | `users.deleted_at` ve anonimleştirilmiş kullanıcı satırı | Denetim kayıtlarının bütünlüğü | Karar bekliyor | Karar bekliyor |
| Veritabanı yedekleri | Şifreli `.otobkp` dosyaları | Felaket kurtarma | Karar bekliyor | Karar bekliyor |
| Parola sıfırlama kaydı | `password_reset_tokens` (token hash'i, zaman damgaları) | Hesap kurtarma | Karar bekliyor | Karar bekliyor |
| İşlem güvenliği (IP ve hesap sayaçları) | Uygulama belleğindeki rate limit sayaçları (özet değer) | Kaba kuvvet ve kötüye kullanım önleme | Karar bekliyor | Karar bekliyor |
| Araç bilgisi | `vehicles.variant_id`, `variant_status`, `mileage_km`, `nickname`, `owner_user_id` | Araca bağlı ön değerlendirme | Karar bekliyor | Karar bekliyor |
| Kilometre ve bakım geçmişi | `vehicle_mileage_history`, `maintenance_records` | Araç profilinin geçmişini tutma | Karar bekliyor | Karar bekliyor |
| Varyant doğrulama talebi | `variant_verification_requests` (seçilen katalog alanları, kullanıcı açıklaması, inceleme notu) | Belirsiz araç varyantının doğrulanması | Karar bekliyor | Karar bekliyor |
| Araç tanımlayıcıları (isteğe bağlı) | `vehicles.vin_encrypted`, `vehicles.plate_encrypted` | Aracın tanımlanması | Karar bekliyor | Karar bekliyor |
| Arıza vakası | `diagnostic_cases` (açıklama, kilometre, uyarı lambaları, ek soru yanıtları), `case_symptoms` | Arıza bildirimi ve güvenlik triyajı | Karar bekliyor | Karar bekliyor |
| Triyaj sonucu | `triage_results` (seviye, eşleşen kurallar, kural sürümü, gösterilen mesajlar) | Güvenlik değerlendirmesinin izlenmesi | Karar bekliyor | Karar bekliyor |
| Ön değerlendirme önerisi | `diagnostic_suggestions` (olası neden, güven bandı, eşleşme gerekçeleri, motor ve bilgi tabanı sürümü) | Kullanıcıya gösterilen önerilerin izlenmesi | Karar bekliyor | Karar bekliyor |
| Vaka ekleri (isteğe bağlı) | `case_attachments` ve özel depodaki fotoğraf/ses dosyaları, `consent_status` | Arızanın belgelenmesi | Karar bekliyor | Karar bekliyor |
| Servis şirketi ve yöneticisi | `service_companies.legal_name`, `manager_user_id`, `verification_status` | Servis ağı yönetimi ve doğrulama | Karar bekliyor | Karar bekliyor |
| Şube bilgisi | `service_branches` adres, il/ilçe, şube konumu, telefon, çalışma saatleri, kapasite, `service_specialties` | Servis arama ve iletişim | Karar bekliyor | Karar bekliyor |
| Servis başvurusu ve belgeleri | `service_applications`, `service_documents` ve özel depodaki belgeler | Servis doğrulama | Karar bekliyor | Karar bekliyor |
| Telefon doğrulama | `phone_verifications` (telefon, kod özeti, deneme sayısı) | Şube telefonunun doğrulanması | Karar bekliyor | Karar bekliyor |
| Randevu | `appointments` (zaman, durum, onaylanan paylaşım alanlarının kopyası) | Randevu talebinin servise iletilmesi | Karar bekliyor | Karar bekliyor |
| Arama konumu | Yalnızca istek sırasında bellekte; saklanmaz | Yakın servis araması | Karar bekliyor | Saklanmaz |
| Usta bilgisi | `mechanics.verification_status`, `credentials_summary`, `specialties`, `review_note`, `branch_mechanics`, `mechanic_documents` ve özel depodaki belgeler | Usta doğrulama ve şube yetkilendirmesi | Karar bekliyor | Karar bekliyor |
| Vaka devri | `case_assignments`, `case_shares` | Vakanın ustaya atanması ve paylaşım izinleri | Karar bekliyor | Karar bekliyor |
| Mesajlar | `case_messages` (gönderen, tür, metin, zaman) | Araç sahibi ile usta arasındaki yazışma | Karar bekliyor | Karar bekliyor |
| Onarım sonucu | `repair_outcomes` (teşhis, iş özeti, parçalar, kullanıcı teyidi) | Vaka geçmişi ve hizmet kalitesi | Karar bekliyor | Karar bekliyor |
| Öneri geri bildirimi | `suggestion_feedback` (görüş, görüşü veren kullanıcı ve türü) | Öneri kalitesinin ölçülmesi | Karar bekliyor | Karar bekliyor |
| ML etiketi | `label_records` (arıza, doğrulama yöntemi, etiketleyen ve inceleyen kullanıcı) | İzinli ML veri hazırlığı | Karar bekliyor | Karar bekliyor |
| ML dışa aktarımı | `ml-exports/` altındaki takma kimlikli veri setleri | Offline veri hazırlık değerlendirmesi | Karar bekliyor | Karar bekliyor |
| Pilot analitiği | `analytics_events` (takma kimlik, olay türü, sayısal değer, zaman), `analytics_subjects` (izin ile takma kimlik eşlemesi) | Pilot KPI'larının ölçülmesi | Karar bekliyor | Karar bekliyor |
| Onay kayıtları | `consents` (amaç, politika sürümü, verilme ve geri çekilme zamanı) | Kullanıcı onaylarının izlenmesi | Karar bekliyor | Karar bekliyor |
| Bilgi tabanı editör izleri | `fault_knowledge`, `knowledge_reviews`, `knowledge_versions`, `kb_releases` (oluşturan, inceleyen ve yayımlayan kullanıcı kimlikleri, inceleme notları) | Bilgi tabanı onaylarının izlenmesi | Karar bekliyor | Karar bekliyor |
| Denetim kayıtları | `audit_logs` (işlemi yapan, işlem, hedef kayıt, zaman, `request_id`) | Güvenlik denetimi ve hesap verebilirlik | Karar bekliyor | Karar bekliyor |
| Uygulama logları | JSON loglar (`user_id`, `request_id`, istek yolu, durum kodu) | İşletim ve hata ayıklama | Karar bekliyor | Karar bekliyor |

`vehicle_makes`, `vehicle_models` ve `vehicle_variants` katalog tablolarıdır ve tek başlarına kişiye bağlı veri içermez.

## Teknik notlar

- Parolalar Argon2id ile, oturum ve sıfırlama token'ları SHA-256 özetiyle saklanır.
- Oturumun teknik geçerlilik süresi varsayılan 12 saat (2 saat hareketsizlik), sıfırlama token'ının geçerlilik süresi 30 dakikadır. Bu değerler yalnızca kullanım süresini sınırlar; kayıtların saklama veya imha süresi değildir. Süresi dolan kayıtları silen bir iş henüz yoktur.
- VIN ve plaka isteğe bağlıdır, AES-256-GCM ile şifreli saklanır ve yalnızca araç sahibine maskeli gösterilir. Doğrulama kuyruğunu inceleyen yönetici bu alanları görmez. Araç silindiğinde bu veriler ve bağlı geçmiş kayıtları silinir.
- VIN çözümleme varsayılan olarak kapalıdır. Harici bir sağlayıcı açılmadan önce alıcı grubu ve aktarım değerlendirmesi bu envantere eklenmelidir.
- Vaka açıklaması loglara ve denetim kayıtlarına yazılmaz; triyaj logu yalnızca vaka kimliği, seviye, kural kimlikleri ve kural sürümünü içerir. Vaka için konum toplanmaz.
- Ek dosyalar özel depoda rastgele anahtarla saklanır, özgün dosya adı tutulmaz ve yalnızca onay verilmişse süreli imzalı bağlantıyla indirilebilir. Fotoğraflardaki üst veri (EXIF) henüz temizlenmez.
- Arama konumu yalnızca `location_search` onayıyla işlenir; veritabanına ve loglara yazılmaz.
- Randevu verisi yalnızca `appointment_share` onayıyla seçilen servise iletilir. Onay geri alınınca paylaşılan kopya silinir.
- Vaka bilgileri ustaya yalnızca `case_share.*` onaylarıyla, seçilen kapsamlarla sınırlı olarak gösterilir. Onay geri alınınca erişim kapanır. Mesaj ve onarım metinleri loglara ve denetim kayıtlarına yazılmaz.
- ML etiketleme ve dışa aktarım yalnızca etkin `ml_training_data` izniyle yapılır. Dışa aktarım kimlik, iletişim, VIN, plaka, konum ve serbest metin içermez; kayıtlar tuzlu HMAC takma kimliği taşır. İzin geri çekilince sonraki dışa aktarımlar o kullanıcıyı dışlar. Daha önce üretilmiş dosyalar kendiliğinden silinmez.
- Pilot analitiği yalnızca etkin `analytics` izniyle toplanır. Olaylar takma kimliklidir; eşleme ayrı tabloda tutulduğu için bu veri anonim kabul edilmemelidir. İzin geri çekildiğinde veya hesap silindiğinde olaylar silinir.
- Loglarda parola, token ve tam e-posta maskelenir. Denetim kaydı üst verisi de aynı maskelemeden geçer.
- E-posta gönderimi geliştirme ortamında sahte adapter ile yapılır. Sağlayıcı seçildiğinde ([OD-23](OPEN_DECISIONS.md)) alıcı grubu ve aktarım bilgisi bu envantere eklenmelidir.

## Açık noktalar

- Her veri türü için hukuki dayanak ve saklama süresi (OD-30).
- Alıcı grupları, veri işleyenler ve yurt dışına aktarım değerlendirmesi (OD-23, OD-26).
- [Aydınlatma metni](kvkk/AYDINLATMA_METNI.md), [gizlilik politikası](kvkk/GIZLILIK_POLITIKASI.md) ve [açık rıza metinleri](kvkk/ACIK_RIZA_METINLERI.md) taslaklarının hukuk onayı.
- Veri indirme ve hesap silme `/hesap` sayfasında çalışır; diğer ilgili kişi başvurularının süreci bekliyor.
- Hesap silindiğinde onay kayıtları da silinir. Onay kanıtının saklanması gerekip gerekmediği hukuk danışmanınca değerlendirilmelidir.
- `ml_training_data` izin metninin hukuk incelemesi ve dışa aktarılmış veri setlerinin saklama/imha süresi.

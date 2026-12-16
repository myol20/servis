# Ürün Gereksinimleri

## Roller

- Ziyaretçi: ürün tanıtımını görür; kayıt olmadan sınırlı bilgi alır.
- Araç sahibi: araçlarını ekler, belirti/arıza kaydı açar, önerileri görür, servis arar, randevu ister, ustayla iletişim kurar.
- Usta: yetkili olduğu servis/şube üzerinden kendisine atanan vakaları görür, ek soru sorar, not ve çözüm girer.
- Servis yöneticisi: şube, hizmet alanı, çalışma saatleri, kapasite, uzmanlık ve personel yönetir.
- Platform yöneticisi: kullanıcı/servis doğrulama, içerik ve kronik arıza veri onayı, şikâyet ve denetim yönetir.

## Kullanıcı akışı

1. Hesap oluştur / giriş yap.
2. Araç ekle: marka, model, model yılı, kasa/nesil, motor kodu veya hacmi, yakıt, şanzıman, kilometre. VIN isteğe bağlı; plaka ilk MVP'de zorunlu değil.
3. Şikâyet oluştur: belirti kategorisi, açıklama, ne zaman başladığı, hangi koşulda olduğu, gösterge lambası, ses/fotoğraf/video (isteğe bağlı).
4. Güvenlik triyajı: kritik belirtiler varsa diğer önerilerden önce güvenli duruş ve acil profesyonel yardım mesajı.
5. Arıza ön değerlendirmesi: olası nedenler, dayanaklar, belirsizlik, güven seviyesi, önerilen doğrulama kontrolleri.
6. Çözüm seçenekleri: güvenli basit kontrol / servis / gerçek usta.
7. Servis arama: konum izni açıkça alınır; alternatif olarak il/ilçe girilebilir. Mesafe yanında uzmanlık, doğrulanma, puan, açık saat ve randevu uygunluğu gösterilir.
8. Randevu/iletişim: kullanıcının açık onayıyla telefon veya mesajlaşma başlatılır.
9. Sonuç: usta teşhisi ve onarım sonucu, kullanıcının izniyle vaka kaydına işlenir.

## MVP kapsamı

- Responsive web uygulaması
- Kayıt/giriş ve rol bazlı yetki
- Araç profili CRUD
- Belirti/arıza vakası oluşturma
- Güvenlik triyajı
- Kaynaklı kural tabanlı öneri motoru
- Servis/şube dizini ve filtreleme
- Servis detay sayfası ve randevu talebi
- Usta paneli ve vaka devri
- Yönetici paneli: servis/usta onayı ve bilgi tabanı yönetimi
- Denetim kayıtları, temel raporlar

## MVP dışı (sonraki sürümler)

- Canlı görüntülü görüşme
- Gerçek zamanlı OBD-II Bluetooth bağlantısı
- Otomatik plaka tanıma
- Sigorta/ekspertiz entegrasyonu
- Ödeme ve parça pazaryeri
- Native iOS/Android
- Her marka/model için eksiksiz kronik arıza kataloğu

## Fonksiyonel gereksinimler

- Araç varyantları birbirine karıştırılmamalı; aynı modelin motor/şanzıman/kasa farkı ayrı kaydedilmelidir.
- Kullanıcı, araç verisini ve servis/usta paylaşımını kontrol edebilmelidir.
- AI çıktısında en az: olası neden, neden eşleştiği, güven seviyesi, veri kaynağı, güvenli sonraki adım bulunmalıdır.
- Her öneri geri bildirimle güncellenebilir; kullanıcı/usta sonucu AI eğitim verisine otomatik ve izinsiz eklenmez.
- Servis sonuçları yalnızca doğrulanmış ve aktif şubelerden gelir.
- Servis sıralamasında ücretli reklam varsa açıkça reklam olarak etiketlenir; organik sıralamayı gizlice etkilemez.
- Telefon numarası ve kişisel iletişim bilgileri kötüye kullanıma karşı korunmalıdır.

## Kalite gereksinimleri

- Türkçe arayüz, erişilebilir form etiketleri ve mobil kullanım.
- API validasyonu, rate limit, log ve hata yönetimi.
- Yedekleme, migration ve geri dönüş planı.
- Kritik işlemlerde audit log.
- Testlerde kişisel veri yerine sentetik veri.

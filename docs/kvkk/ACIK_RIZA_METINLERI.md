# Açık Rıza Metinleri (Taslak)

**Durum: hukuk onayı bekliyor.** Bu metinler teknik ekip tarafından hazırlanmış taslaklardır. Hangi işlemlerin gerçekten açık rıza gerektirdiğine hukuk danışmanı karar verecektir. Onaylanmadan yayımlanamaz.

Sürüm: taslak-0.1

Her metin ayrı bir onay olarak sunulur, önceden işaretlenmez ve geri alınabilir. Onaylar `consents` tablosunda amaç ve politika sürümüyle kaydedilir.

## 1. Konum ile servis arama (`location_search`)

Yakınımdaki servisleri bulabilmek için cihaz konumumun arama sırasında işlenmesine izin veriyorum. Konumumun saklanmadığını ve bu izni istediğim zaman geri alabileceğimi biliyorum.

## 2. Randevu için veri paylaşımı (`appointment_share`)

Randevu talebimin değerlendirilmesi için seçtiğim araç ve vaka bilgilerinin seçtiğim servisle paylaşılmasına izin veriyorum.

## 3. Usta ile vaka paylaşımı (`case_share.*`)

Her kapsam ayrı onaylanır:

- `case_share.symptoms`: Belirtilerimin ve arıza açıklamamın atanan ustayla paylaşılmasına izin veriyorum.
- `case_share.attachments`: Yüklediğim fotoğraf ve ses dosyalarının atanan ustayla paylaşılmasına izin veriyorum.
- `case_share.vehicle`: Araç bilgilerimin atanan ustayla paylaşılmasına izin veriyorum.
- `case_share.contact`: İletişim bilgilerimin atanan ustayla paylaşılmasına izin veriyorum.

## 4. Hizmet geliştirme için veri kullanımı (`ml_training_data`)

Vaka ve onarım sonuçlarımın kimliğimden ayrıştırılarak ön değerlendirme sisteminin geliştirilmesinde kullanılmasına izin veriyorum. Bu izin isteğe bağlıdır; vermemem hizmeti kullanmamı engellemez.

## 5. Pilot ölçümleri (`analytics`)

Vaka, randevu ve onarım adımlarımın takma kimlikle pilot ölçümlerinde kullanılmasına izin veriyorum. Bu izin isteğe bağlıdır; vermemem hizmeti kullanmamı engellemez.

## 6. Geri alma

İzinler ilgili ekranlardan geri alınabilir. [Geri almanın önceki işlemlere etkisi ve saklama sonuçları hukuk danışmanınca netleştirilecek.]

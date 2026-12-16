# Akıllı Oto Servis & Gerçek Usta Destek Platformu — Antigravity Projesi

Bu proje; **Türkiye geneli çok şubeli oto servis ağı + marka/model/motor bazlı kronik arıza ön teşhis motoru + evde güvenli kontrol / en yakın servis yönlendirme + canlı gerçek usta & direkt iletişim hattı** sunan platformun **Antigravity IDE** üzerinde **Faz 1'den Faz 7'ye kadar ayrı faz klasörleri/dosyaları** halinde geliştirilmesi için hazırlanmıştır.

## Klasör ve Faz Dosyası Yapısı

Her faz kendi ayrı dosyasında (`fazlar/` klasörü altında) detaylı teknik görevleri, dosya listesi, kabul kriterleri ve doğrudan Antigravity Agent'a vereceğin hazır çalıştırma promptu ile yer alır:

```text
akilli-oto-servis-antigravity/
├── README.md                                          # Proje özeti ve Antigravity kullanım adımları
├── .antigravity/
│   ├── SYSTEM_RULES.md                                # Antigravity Agent için katı mimari ve güvenlik kuralları
│   └── ARCHITECTURE_CONTEXT.md                        # Monorepo dizin yapısı ve teknoloji standartları
├── docs/
│   ├── VERI_MODELI.md                                 # PostgreSQL + PostGIS veritabanı tabloları
│   └── GUVENLIK_VE_KVKK.md                            # Sürüş güvenliği kırmızı çizgileri ve KVKK çerçevesi
├── schemas/
│   └── kronik_ariza_ornek.json                        # Marka/model/motor bazlı kronik arıza JSON şablonu
└── fazlar/
    ├── FAZ_01_ALTYAPI_VE_ARAC_KATALOGU.md             # Faz 1: Docker, DB, Türkiye araç kataloğu ve araç seçici
    ├── FAZ_02_GUVENLIK_VE_KRONIK_ARIZA_MOTORU.md      # Faz 2: Güvenlik kural motoru ve kronik arıza eşleştirme
    ├── FAZ_03_KENDIN_YAP_VE_ISTASYON_BULUCU.md        # Faz 3: Evde güvenli çözüm rehberi + PostGIS istasyon bulucu
    ├── FAZ_04_GERCEK_USTA_VE_DIREKT_ILETISIM.md       # Faz 4: Canlı usta eskalasyonu, sohbet ve direkt numara
    ├── FAZ_05_ISTASYON_VE_USTA_PANELLERI.md           # Faz 5: Şube yöneticisi ve gerçek usta operasyon panelleri
    ├── FAZ_06_DIJITAL_SERVIS_DEFTERI_VE_AI_OZET.md    # Faz 6: Araç servis geçmişi, bakım uyarısı ve AI usta özeti
    └── FAZ_07_GUVENLIK_TEST_VE_CANLIYA_GECIS.md       # Faz 7: KVKK sertleştirme, E2E testler ve Production
```

## Antigravity IDE Üzerinde Nasıl Kullanılır?

1. ZIP dosyasını dışarı çıkart ve `akilli-oto-servis-antigravity` klasörünü **Antigravity IDE** içinde aç.
2. İlk olarak `fazlar/FAZ_01_ALTYAPI_VE_ARAC_KATALOGU.md` dosyasını aç, içindeki **Antigravity Çalıştırma Promptu**nu kopyala ve Antigravity Agent'a ver.
3. Faz 1 tamamlanıp içindeki kabul testleri geçtiğinde `fazlar/FAZ_02_GUVENLIK_VE_KRONIK_ARIZA_MOTORU.md` dosyasına geç.
4. Sırayla Faz 7'ye kadar ilerle.

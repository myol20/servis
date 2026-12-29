# Faz 8 — Usta Paneli ve Vaka Devri
**Takvim:** Hafta 3 · Gün 5 (+Hafta 4 Gün 1 sabah tampon) · **Bağımlılık:** Faz 4, 6, 7

## Teslimatlar
- `mechanics.verification_status (pending|verified|suspended)`, belge özel depoda; usta doğrulanmadan vaka göremez.
- `case_assignments (offered|accepted|declined|in_progress|completed|cancelled)`; `case_shares` ile **ayrı paylaşım onayı** (belirti/ek/araç/iletişim ayrı işaretlenebilir, geri alınabilir) — onay yoksa usta içerik göremez.
- Tek merkezli yetki politikası `case_access`: usta yalnızca (a) atanmışsa, (b) onay varsa, (c) yetkili şubedeyse görür; aksi halde 404.
- `case_messages` (rate limit, XSS kaçışlama), `repair_outcomes` (confirmed_fault_id, iş özeti, `customer_confirmed` kullanıcıdan gelir).
- Usta paneli: vaka kutusu, mesajlaşma, teşhis/onarım sonucu formu; kullanıcı tarafında paylaşım yönetimi.

## Test planı
Usta B atanmamış vakayı açamaz (404) · paylaşım onayı yoksa içerik/telefon görünmez; geri çekilince erişim anında kapanır · doğrulanmamış/askıdaki usta vaka alamaz · başka şube vakasına erişim 404 · onarım sonucu kullanıcı teyidi olmadan `customer_confirmed=false`.

## Kabul kriterleri
- [ ] Usta yalnızca yetkili olduğu vakaları görüyor; onay olmadan veri aktarılmıyor; sonuç vaka geçmişine yazılıyor.

**Çıkış kriteri:** Çözülemeyen vaka gerçek ve doğrulanmış ustaya aktarılır.

## Cursor talimatı
ROADMAP Faz 8'i uygula. Usta doğrulama durumu, vaka atama, mesajlaşma, randevu ve onarım sonucu akışını kur. Usta sadece yetkili olduğu vakaları görebilsin. Kullanıcı onayı olmadan kişisel veri paylaşılmasın.

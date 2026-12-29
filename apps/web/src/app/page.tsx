import Link from "next/link";
import { ApiStatus } from "@/components/ApiStatus";
import { ComponentShowcase } from "@/components/ComponentShowcase";
import { Alert, Card } from "@/components/ui";

const steps = [
  {
    title: "Aracınızı tanımlayın",
    text: "Marka, model, yıl, motor ve kilometre bilgilerini girin.",
  },
  {
    title: "Belirtileri anlatın",
    text: "Güvenlik açısından kritik belirtiler önce değerlendirilir.",
  },
  {
    title: "Uygun servise ulaşın",
    text: "Onayınızla doğrulanmış servisleri ve usta desteğini görün.",
  },
];

export default function HomePage() {
  return (
    <>
      <header className="border-b border-surface-border bg-surface">
        <nav
          aria-label="Ana menü"
          className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-space-sm px-space-md py-space-md"
        >
          <span className="text-title text-brand-800">Akıllı Oto Servis</span>
          <ul className="flex flex-wrap gap-space-md text-ink-muted">
            <li>
              <Link href="/araclar" className="hover:text-brand-700">
                Araçlarım
              </Link>
            </li>
            <li>
              <Link href="/vakalar/yeni" className="hover:text-brand-700">
                Arıza bildir
              </Link>
            </li>
            <li>
              <a href="#nasil-calisir" className="hover:text-brand-700">
                Nasıl çalışır
              </a>
            </li>
            <li>
              <a href="#gizlilik" className="hover:text-brand-700">
                Gizlilik
              </a>
            </li>
          </ul>
        </nav>
      </header>

      <main
        id="icerik"
        className="mx-auto flex max-w-5xl flex-col gap-space-2xl px-space-md py-space-xl"
      >
        <section className="grid items-start gap-space-lg md:grid-cols-[2fr_1fr]">
          <div className="flex flex-col gap-space-md">
            <h1 className="text-heading md:text-display">
              Aracınızdaki sorunu anlayın, doğru servise ulaşın
            </h1>
            <p className="text-ink-muted">
              Akıllı Oto Servis; araç bazlı arıza ön değerlendirmesini, doğrulanmış servis ağını ve
              gerçek usta desteğini tek platformda birleştirir.
            </p>
            <Alert title="Önemli" tone="warning">
              Ön değerlendirme kesin teşhis değildir. Fren, direksiyon, duman veya hararet gibi
              kritik belirtilerde aracı kullanmayın ve profesyonel destek alın.
            </Alert>
          </div>
          <ApiStatus />
        </section>

        <section
          id="nasil-calisir"
          aria-labelledby="nasil-calisir-title"
          className="flex flex-col gap-space-md"
        >
          <h2 id="nasil-calisir-title" className="text-heading">
            Nasıl çalışır?
          </h2>
          <ol className="grid gap-space-md md:grid-cols-3">
            {steps.map((step, index) => (
              <li
                key={step.title}
                className="rounded-card border border-surface-border bg-surface p-space-lg"
              >
                <span aria-hidden="true" className="font-bold text-brand-700">
                  {index + 1}
                </span>
                <h3 className="text-title">{step.title}</h3>
                <p className="text-ink-muted">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <Card id="gizlilik" title="Gizlilik">
          <p className="text-ink-muted">
            Konum, VIN, plaka ve telefon bilgileri yalnızca gerektiğinde istenir. Vaka ve iletişim
            bilgileriniz açık onayınız olmadan servis veya ustayla paylaşılmaz.
          </p>
        </Card>

        <ComponentShowcase />
      </main>
    </>
  );
}

import Link from "next/link";
import { ApiStatus } from "@/components/ApiStatus";
import { Brand } from "@/components/shell/Navigation";
import { Alert, Card, Icon, type IconName } from "@/components/ui";
import { LinkButton } from "@/components/vehicles/shared";

const steps: { title: string; text: string; icon: IconName }[] = [
  {
    title: "Aracınızı tanımlayın",
    text: "Marka, model, yıl, motor ve kilometre bilgilerini girin.",
    icon: "car",
  },
  {
    title: "Belirtileri anlatın",
    text: "Güvenlik açısından kritik belirtiler önce değerlendirilir.",
    icon: "shield",
  },
  {
    title: "Uygun servise ulaşın",
    text: "Onayınızla doğrulanmış servisleri ve usta desteğini görün.",
    icon: "pin",
  },
];

const linkStyle = "inline-flex min-h-11 items-center hover:text-ink";

export default function HomePage() {
  return (
    <>
      <header className="border-b border-surface-border bg-surface-muted">
        <nav
          aria-label="Ana menü"
          className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-space-lg px-space-md py-space-xs"
        >
          <Brand />
          <ul className="flex flex-wrap gap-x-space-md text-ink-muted">
            <li>
              <Link href="/araclar" className={linkStyle}>
                Araçlarım
              </Link>
            </li>
            <li>
              <Link href="/servisler" className={linkStyle}>
                Servisler
              </Link>
            </li>
            <li>
              <a href="#nasil-calisir" className={linkStyle}>
                Nasıl çalışır
              </a>
            </li>
            <li>
              <a href="#gizlilik" className={linkStyle}>
                Gizlilik
              </a>
            </li>
          </ul>
        </nav>
      </header>

      <main
        id="icerik"
        className="mx-auto flex max-w-6xl flex-col gap-space-2xl px-space-md py-space-xl md:py-space-3xl"
      >
        <section className="grid items-start gap-space-xl lg:grid-cols-[2fr_1fr]">
          <div className="flex flex-col gap-space-lg">
            <h1 className="text-heading md:text-display">
              Aracınızdaki sorunu anlayın, doğru servise ulaşın
            </h1>
            <p className="max-w-2xl text-ink-muted">
              Akıllı Oto Servis; araç bazlı arıza ön değerlendirmesini, doğrulanmış servis ağını ve
              gerçek usta desteğini tek platformda birleştirir.
            </p>
            <div className="flex flex-wrap gap-space-sm">
              <LinkButton href="/vakalar/yeni">Arıza bildir</LinkButton>
              <LinkButton href="/araclar" variant="secondary">
                Araçlarıma git
              </LinkButton>
            </div>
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
            {steps.map((step) => (
              <li
                key={step.title}
                className="flex flex-col gap-space-xs rounded-card border border-surface-border bg-surface p-space-lg"
              >
                <Icon name={step.icon} className="size-6 text-brand-300" />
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
      </main>
    </>
  );
}

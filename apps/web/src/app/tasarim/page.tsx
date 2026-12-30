import type { Metadata } from "next";
import { ComponentShowcase } from "@/components/ComponentShowcase";
import { Brand } from "@/components/shell/Navigation";

export const metadata: Metadata = {
  title: "Tasarım sistemi · Akıllı Oto Servis",
  robots: { index: false, follow: false },
};

export default function DesignSystemPage() {
  return (
    <>
      <header className="border-b border-surface-border bg-surface-muted px-space-md py-space-xs">
        <Brand />
      </header>
      <main
        id="icerik"
        className="mx-auto flex max-w-6xl flex-col gap-space-xl px-space-md py-space-xl"
      >
        <h1 className="text-heading">Tasarım sistemi</h1>
        <ComponentShowcase />
      </main>
    </>
  );
}

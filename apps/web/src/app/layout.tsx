import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Akıllı Oto Servis",
  description: "Aracınız için arıza ön değerlendirmesi ve doğrulanmış servis ağı.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="tr">
      <body>
        <a
          href="#icerik"
          className="sr-only focus:not-sr-only focus:absolute focus:top-space-xs focus:left-space-xs focus:z-50 focus:rounded-control focus:bg-surface focus:p-space-sm"
        >
          İçeriğe geç
        </a>
        {children}
      </body>
    </html>
  );
}

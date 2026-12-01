import type { Metadata, Viewport } from "next";
import { PreviewBanner } from "@/components/disclaimer";
import { Providers } from "@/components/providers";
import { IS_PREVIEW } from "@/lib/api/client";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "PEREKUP.RF", template: "%s — PEREKUP.RF" },
  description: "Аналитическая платформа поиска автомобилей для выгодной перепродажи",
  applicationName: "PEREKUP.RF",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#eef1fb" },
    { media: "(prefers-color-scheme: dark)", color: "#151824" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <body className="min-h-dvh font-sans antialiased">
        <div className="app-bg" aria-hidden />
        {IS_PREVIEW && <PreviewBanner />}
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

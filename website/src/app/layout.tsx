import type { Metadata } from "next";
import { Inter, Space_Grotesk, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { SiteHeader } from "@/components/SiteHeader";
import { SiteFooter } from "@/components/SiteFooter";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://openrift.vercel.app"),
  title: {
    default: "OpenRift — One Vision. Every Discipline.",
    template: "%s | OpenRift",
  },
  description:
    "Open-source Universal Project Build Intelligence (UPBI), Engineering Intelligence, MCP Server, Official SDKs, and Production Operations & Recovery Intelligence (PORI).",
  openGraph: {
    title: "OpenRift — One Vision. Every Discipline.",
    description:
      "Open-source Universal Project Build Intelligence, Engineering Intelligence, MCP Server, and Production Operations & Recovery Intelligence.",
    url: "https://openrift.vercel.app",
    siteName: "OpenRift",
    type: "website",
    images: [
      {
        url: "/og-image.png",
        width: 1280,
        height: 640,
        alt: "OpenRift — One Vision. Every Discipline.",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "OpenRift — One Vision. Every Discipline.",
    description:
      "Open-source Universal Project Build Intelligence, Engineering Intelligence, MCP Server, and PORI.",
    images: ["/og-image.png"],
  },
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/favicon-16x16.png", sizes: "16x16", type: "image/png" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
    ],
    apple: [{ url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
    other: [
      { rel: "icon", url: "/android-chrome-192x192.png", sizes: "192x192", type: "image/png" },
      { rel: "icon", url: "/android-chrome-512x512.png", sizes: "512x512", type: "image/png" },
    ],
  },
  manifest: "/site.webmanifest",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${spaceGrotesk.variable} ${jetbrainsMono.variable}`}
    >
      <body className="flex min-h-screen flex-col bg-[#050608] font-[family-name:var(--font-inter)] text-[#E5EDF7] antialiased selection:bg-[#286FE8]/30 selection:text-white">
        <SiteHeader />
        <main className="flex-1">{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}

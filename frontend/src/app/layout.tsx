import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "sBLOOM Sales Central | Clinical Advisor Co-Pilot",
  description: "Dual-track clinical guidance, 6-stage care loops & single-stop diagnostic routing.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#F8FAFC] text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}

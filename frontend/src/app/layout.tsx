import type { Metadata } from "next";
import { Poppins } from "next/font/google";
import "./globals.css";

const poppins = Poppins({
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"],
  variable: "--font-poppins",
  display: "swap",
});

export const metadata: Metadata = {
  title: "KnowCode - Repository Intelligence & Provenance Engine",
  description:
    "Know the code. Know its history. Contribute with confidence. Evidence-first engineering knowledge platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={poppins.variable}>
      <body className="font-sans antialiased bg-[#F5EFE4] text-[#111111] min-h-screen selection:bg-[#E8DECF]">
        {children}
      </body>
    </html>
  );
}

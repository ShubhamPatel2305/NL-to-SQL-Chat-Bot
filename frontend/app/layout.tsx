import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Chinook NL-to-SQL Agent",
  description: "Ask the Chinook music store database in plain English.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-slate-50 text-slate-900 antialiased font-sans">
        {children}
      </body>
    </html>
  );
}

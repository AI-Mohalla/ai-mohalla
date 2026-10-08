import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Mohalla",
  description: "Ask for an outcome. Mohalla chooses the capability.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

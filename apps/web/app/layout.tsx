import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Mohalla",
  description: "Ask for an outcome. Mohalla chooses the capability.",
  icons: {
    icon: [
      { url: "/brand/ai-mohalla-05f/favicon.ico" },
      { url: "/brand/ai-mohalla-05f/icon-32.svg", type: "image/svg+xml" },
      { url: "/brand/ai-mohalla-05f/icon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/brand/ai-mohalla-05f/icon-16.png", sizes: "16x16", type: "image/png" },
    ],
    apple: [{ url: "/brand/ai-mohalla-05f/icon-180.png", sizes: "180x180", type: "image/png" }],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

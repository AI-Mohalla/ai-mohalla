import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { ToastProvider } from "./components/ui";
import { ThemeProvider } from "./components/theme-context";

const inter = localFont({
  src: "../node_modules/@fontsource-variable/inter/files/inter-latin-standard-normal.woff2",
  variable: "--font-inter",
  weight: "100 900",
  style: "normal",
  display: "swap",
  fallback: ["Arial", "Helvetica", "sans-serif"],
});

export const metadata: Metadata = {
  title: "AI Mohalla — Adaptive Multi-Model AI Orchestration",
  description: "Describe what you want to accomplish. AI Mohalla routes across specialized models or orchestrates multi-agent workflows.",
  icons: {
    icon: [
      { url: "/brand/ai-mohalla-43-option-05-logo-kit/favicons/favicon.ico" },
      { url: "/brand/ai-mohalla-43-option-05-logo-kit/favicons/icon-32.svg", type: "image/svg+xml" },
      { url: "/brand/ai-mohalla-43-option-05-logo-kit/favicons/icon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/brand/ai-mohalla-43-option-05-logo-kit/favicons/icon-16.png", sizes: "16x16", type: "image/png" },
    ],
    apple: [{ url: "/brand/ai-mohalla-43-option-05-logo-kit/favicons/icon-180.png", sizes: "180x180", type: "image/png" }],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: `(function(){try{var t=localStorage.getItem("mohalla-theme");if(t==="system"||t==="light"||t==="dark")document.documentElement.dataset.theme=t;}catch(e){}})();` }} /></head>
      <body className={inter.variable}>
        <ThemeProvider>
          <ToastProvider>{children}</ToastProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}

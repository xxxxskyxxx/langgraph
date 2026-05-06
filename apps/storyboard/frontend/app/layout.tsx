import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Storyboard Generator",
  description: "Cinematic storyboard auto-generation with LangGraph + Higgsfield",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}

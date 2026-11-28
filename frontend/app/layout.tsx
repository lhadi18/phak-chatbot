import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "PHAK Study Desk", description: "A source-grounded FAA Pilot's Handbook study assistant" };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}

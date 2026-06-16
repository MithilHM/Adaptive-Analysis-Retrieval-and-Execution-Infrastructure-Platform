import type { Metadata } from 'next';
import { Inter, JetBrains_Mono } from 'next/font/google';
import LayoutClient from './layout-client';
import './globals.css';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-jetbrains-mono',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'AARE-X v2 Workbench',
  description: 'Dark Industrial RAG Execution & Verification Panel',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <head>
        <link rel="icon" href="/favicon.ico" sizes="any" />
      </head>
      <body className="antialiased overflow-hidden">
        <LayoutClient>{children}</LayoutClient>
      </body>
    </html>
  );
}

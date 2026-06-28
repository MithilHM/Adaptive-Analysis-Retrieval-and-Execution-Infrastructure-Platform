import type { Metadata } from 'next';
import { Roboto, JetBrains_Mono } from 'next/font/google';
import LayoutClient from './layout-client';
import './globals.css';

const roboto = Roboto({
  subsets: ['latin'],
  weight: ['300', '400', '500', '700'],
  variable: '--font-roboto',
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
    <html lang="en" className={`${roboto.variable} ${jetbrainsMono.variable}`}>
      <head>
        <link rel="icon" href="/favicon.ico" sizes="any" />
      </head>
      <body className="antialiased overflow-hidden">
        <LayoutClient>{children}</LayoutClient>
      </body>
    </html>
  );
}

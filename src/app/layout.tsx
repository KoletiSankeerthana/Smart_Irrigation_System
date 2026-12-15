import type { Metadata, Viewport } from 'next';
import './globals.css';
import { AuthProvider } from '@/lib/authContext';
import { LanguageProvider } from '@/lib/languageContext';
import { PwaProvider } from '@/components/pwa/PwaProvider';

export const metadata: Metadata = {
  title: 'KrishiJal - Smart Irrigation & Predictive Water Management',
  applicationName: 'KrishiJal',
  description:
    'AI-powered smart irrigation, live soil moisture telemetry, weather forecasting, and ML irrigation scheduling for farmers.',
  manifest: '/manifest.json',
  appleWebApp: {
    capable: true,
    statusBarStyle: 'black-translucent',
    title: 'KrishiJal',
  },
  formatDetection: {
    telephone: false,
  },
  icons: {
    icon: [
      { url: '/icons/favicon-64x64.png', sizes: '64x64', type: 'image/png' },
      { url: '/icons/icon-192x192.png', sizes: '192x192', type: 'image/png' },
      { url: '/icons/icon-512x512.png', sizes: '512x512', type: 'image/png' },
    ],
    apple: [{ url: '/icons/apple-touch-icon.png', sizes: '180x180', type: 'image/png' }],
  },
};

export const viewport: Viewport = {
  themeColor: '#163826',
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
  viewportFit: 'cover',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-[#f8faf8] text-slate-800 antialiased min-h-screen overflow-x-hidden">
        <LanguageProvider>
          <PwaProvider>
            <AuthProvider>{children}</AuthProvider>
          </PwaProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}


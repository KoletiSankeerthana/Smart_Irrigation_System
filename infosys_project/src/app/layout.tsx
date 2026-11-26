import type { Metadata } from 'next';
import './globals.css';
import { AuthProvider } from '@/lib/authContext';

export const metadata: Metadata = {
  title: 'KrishiJal AI - Smart Irrigation & Predictive Water Management',
  description: 'AI-powered smart irrigation and crop optimization platform for modern Indian farmers. Infosys Springboard Virtual Internship Project.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="bg-[#f8faf8] text-slate-800 antialiased min-h-screen">
        <AuthProvider>
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}


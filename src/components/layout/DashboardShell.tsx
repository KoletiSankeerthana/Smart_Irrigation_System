'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { Sparkles, Loader2 } from 'lucide-react';
import { MobileBottomNav } from '@/components/pwa/MobileBottomNav';

interface DashboardShellProps {
  children: React.ReactNode;
}

export const DashboardShell: React.FC<DashboardShellProps> = ({ children }) => {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const { isAuthenticated, isLoading } = useAuth();
  const { t } = useTranslation();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isLoading, isAuthenticated, router]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#f7faf8] flex flex-col items-center justify-center p-4">
        <div className="h-14 w-14 rounded-2xl bg-emerald-800 flex items-center justify-center shadow-elevated mb-4 animate-bounce">
          <Sparkles className="h-7 w-7 text-emerald-300" />
        </div>
        <p className="text-sm font-semibold text-emerald-950 flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-emerald-700" />
          {t.common.loading}
        </p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen bg-[#f8faf8] flex overflow-x-hidden">
      {/* Sidebar Navigation */}
      <Sidebar isOpen={isSidebarOpen} onClose={() => setIsSidebarOpen(false)} />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-72">
        {/* Top Header */}
        <Header onMenuToggle={() => setIsSidebarOpen(true)} />

        {/* Main Page Body */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 pb-24 lg:pb-8 max-w-7xl mx-auto w-full space-y-6">
          {children}
        </main>
      </div>

      {/* App-like Mobile Bottom Navigation */}
      <MobileBottomNav />
    </div>
  );
};


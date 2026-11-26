'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { 
  Sprout, 
  Droplets, 
  Activity, 
  CloudSun, 
  Cpu, 
  Bot, 
  Sparkles, 
  ArrowRight, 
  CheckCircle2, 
  ShieldCheck, 
  Layers, 
  Compass, 
  BarChart3, 
  CalendarClock, 
  Mic, 
  Volume2, 
  ChevronDown, 
  Menu, 
  X, 
  Radio, 
  TrendingUp, 
  Gauge, 
  Check, 
  ExternalLink,
  ChevronRight,
  Database
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';

export default function LandingPage() {
  const { user } = useAuth();
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [activeVoiceTab, setActiveVoiceTab] = useState<'te' | 'hi' | 'en'>('te');
  const [isScrolled, setIsScrolled] = useState(false);

  useEffect(() => {
    const handleScroll = () => {
      if (window.scrollY > 20) {
        setIsScrolled(true);
      } else {
        setIsScrolled(false);
      }
    };
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  return (
    <div className="min-h-screen bg-[#faf8f5] text-slate-800 font-sans selection:bg-emerald-600 selection:text-white">

      {/* =================================================================== */}
      {/* 1. NAVIGATION BAR                                                   */}
      {/* =================================================================== */}
      <header 
        className={`sticky top-0 z-50 transition-all duration-300 ${
          isScrolled 
            ? 'bg-white/95 backdrop-blur-md shadow-sm border-b border-slate-200/80 py-3.5' 
            : 'bg-white/80 backdrop-blur-xs border-b border-emerald-950/5 py-4'
        }`}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between">
          
          {/* Logo with Leaf / Water Emblem */}
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-[#0f2d1e] to-emerald-700 flex items-center justify-center text-emerald-300 shadow-md shadow-emerald-950/15 group-hover:scale-105 transition-transform duration-200 border border-emerald-500/20">
              <Droplets className="h-5 w-5 text-emerald-200" />
            </div>
            <div className="flex flex-col">
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-lg sm:text-xl tracking-tight text-[#0f2d1e]">
                  KRISHIJAL
                </span>
                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 tracking-wider">
                  AI
                </span>
              </div>
              <span className="text-[10px] text-slate-500 font-medium tracking-wide">
                Smart Irrigation Platform
              </span>
            </div>
          </Link>

          {/* Desktop Nav Links */}
          <nav className="hidden md:flex items-center gap-7 text-xs font-semibold text-slate-600">
            <a href="#hero" className="hover:text-emerald-800 transition-colors">
              Home
            </a>
            <a href="#features" className="hover:text-emerald-800 transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-emerald-800 transition-colors">
              How It Works
            </a>
            <a href="#ai-tech" className="hover:text-emerald-800 transition-colors">
              AI Technology
            </a>
            <a href="#about" className="hover:text-emerald-800 transition-colors">
              About
            </a>
          </nav>

          {/* Desktop Action Buttons */}
          <div className="hidden md:flex items-center gap-3">
            {user ? (
              <Link 
                href="/dashboard"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-700 text-white text-xs font-semibold shadow-sm hover:shadow transition-all"
              >
                <span>Go to Dashboard</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <>
                <Link 
                  href="/login"
                  className="px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 hover:text-emerald-800 hover:bg-emerald-50/60 transition-colors"
                >
                  Sign In
                </Link>
                <Link 
                  href="/register"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-700 text-white text-xs font-semibold shadow-sm hover:shadow transition-all"
                >
                  <span>Get Started</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
          </div>

          {/* Mobile Menu Button */}
          <div className="md:hidden flex items-center">
            <button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="p-2 rounded-lg text-slate-700 hover:bg-slate-100 focus:outline-hidden"
              aria-label="Toggle Navigation Menu"
            >
              {isMobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {isMobileMenuOpen && (
          <div className="md:hidden bg-white border-b border-slate-200 px-4 pt-3 pb-6 space-y-3 animate-in slide-in-from-top duration-200 shadow-lg">
            <nav className="flex flex-col space-y-2.5 text-sm font-medium text-slate-700 pt-2">
              <a 
                href="#hero" 
                onClick={() => setIsMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg hover:bg-emerald-50 text-slate-800 font-semibold"
              >
                Home
              </a>
              <a 
                href="#features" 
                onClick={() => setIsMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg hover:bg-emerald-50 text-slate-800 font-semibold"
              >
                Features
              </a>
              <a 
                href="#how-it-works" 
                onClick={() => setIsMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg hover:bg-emerald-50 text-slate-800 font-semibold"
              >
                How It Works
              </a>
              <a 
                href="#ai-tech" 
                onClick={() => setIsMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg hover:bg-emerald-50 text-slate-800 font-semibold"
              >
                AI Technology
              </a>
              <a 
                href="#about" 
                onClick={() => setIsMobileMenuOpen(false)}
                className="px-3 py-2 rounded-lg hover:bg-emerald-50 text-slate-800 font-semibold"
              >
                About
              </a>
            </nav>

            <div className="pt-3 border-t border-slate-100 flex flex-col gap-2.5">
              {user ? (
                <Link 
                  href="/dashboard"
                  className="w-full text-center py-2.5 rounded-xl bg-emerald-800 text-white font-semibold text-xs shadow-sm"
                >
                  Go to Dashboard
                </Link>
              ) : (
                <>
                  <Link 
                    href="/login"
                    className="w-full text-center py-2 rounded-xl text-xs font-semibold text-slate-700 border border-slate-200"
                  >
                    Sign In
                  </Link>
                  <Link 
                    href="/register"
                    className="w-full text-center py-2.5 rounded-xl bg-emerald-800 text-white font-semibold text-xs shadow-sm"
                  >
                    Get Started
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      {/* =================================================================== */}
      {/* 2. HERO SECTION                                                     */}
      {/* =================================================================== */}
      <section id="hero" className="relative min-h-[92vh] flex items-center justify-center overflow-hidden py-16 lg:py-24">
        
        {/* Realistic Agricultural Aerial Photography Background */}
        <div className="absolute inset-0 z-0">
          <img 
            src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=2000&q=85" 
            alt="Lush green agricultural rice fields and natural farming landscape with sunrise irrigation" 
            className="w-full h-full object-cover object-center scale-105"
          />
          {/* Deep Forest Green Gradient Overlay for readability */}
          <div className="absolute inset-0 bg-gradient-to-b from-[#091f14]/90 via-[#0d2a1b]/80 to-[#091f14]/95" />
          <div className="absolute inset-0 bg-radial-gradient from-transparent via-[#08180f]/40 to-[#08180f]/90" />
        </div>

        <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
            
            {/* Left Column: Headlines & CTA */}
            <div className="lg:col-span-7 text-left space-y-6">
              
              {/* Category Pill */}
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 backdrop-blur-md text-emerald-200 text-xs font-semibold tracking-wide">
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                <span>AI-Powered Smart Irrigation Platform</span>
              </div>

              {/* Exact Headline Required */}
              <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight leading-[1.12]">
                Smarter Irrigation.<br />
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-300 via-teal-200 to-leaf-300">
                  Healthier Crops.
                </span><br />
                A Better Tomorrow.
              </h1>

              {/* Exact Supporting Description Required */}
              <p className="text-base sm:text-lg text-emerald-100/90 max-w-xl font-normal leading-relaxed">
                Empowering farmers with AI-driven irrigation intelligence, real-time soil monitoring and predictive water management.
              </p>

              {/* Buttons */}
              <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center gap-4">
                <a 
                  href="#features"
                  className="px-6 py-3.5 rounded-xl bg-white text-emerald-950 hover:bg-emerald-50 font-bold text-xs sm:text-sm shadow-xl shadow-black/20 transition-all text-center flex items-center justify-center gap-2 transform hover:-translate-y-0.5"
                >
                  <span>Explore KrishiJal</span>
                  <ChevronDown className="h-4 w-4 text-emerald-800" />
                </a>

                <Link 
                  href="/register"
                  className="px-6 py-3.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs sm:text-sm shadow-xl shadow-emerald-900/30 transition-all text-center flex items-center justify-center gap-2 border border-emerald-400/30 transform hover:-translate-y-0.5"
                >
                  <span>Get Started</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>

              {/* Subtle Platform Credibility Points */}
              <div className="pt-4 flex items-center gap-6 text-[11px] font-medium text-emerald-200/80">
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span>Real IoT Telemetry</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span>FAO-56 Crop Science</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span>3 Indian Languages</span>
                </div>
              </div>
            </div>

            {/* Right Column: Floating Illustrative Monitoring Card */}
            <div className="lg:col-span-5 flex justify-center">
              <div className="w-full max-w-md rounded-2xl bg-white/95 backdrop-blur-md p-6 shadow-2xl border border-white/40 relative transform hover:scale-[1.01] transition-all duration-300">
                
                {/* Clear Illustration Notice */}
                <div className="flex items-center justify-between pb-3.5 border-b border-slate-100 text-[11px]">
                  <div className="flex items-center gap-1.5 font-bold text-emerald-900">
                    <Radio className="h-3.5 w-3.5 text-emerald-600 animate-pulse" />
                    <span>Plot Telemetry Monitor</span>
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 font-semibold text-[10px] tracking-wide">
                    Illustrative Example Data
                  </span>
                </div>

                {/* Field Header */}
                <div className="py-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-extrabold text-slate-900 text-sm">Field 1 - Rice (Paddy)</h4>
                      <p className="text-[11px] text-slate-500">Basmati 1121 • Vegetative Stage • Clay Soil</p>
                    </div>
                    <span className="px-2.5 py-1 rounded-lg bg-emerald-100/90 text-emerald-800 text-[11px] font-bold">
                      Optimal
                    </span>
                  </div>
                </div>

                {/* Soil Moisture Dial / Bar */}
                <div className="my-2 p-3.5 rounded-xl bg-slate-50 border border-slate-100">
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <span className="font-semibold text-slate-600 flex items-center gap-1">
                      <Droplets className="h-3.5 w-3.5 text-emerald-600" />
                      Volumetric Soil Moisture
                    </span>
                    <span className="font-black text-slate-900 text-sm">72.0%</span>
                  </div>
                  
                  {/* Visual Range Indicator */}
                  <div className="h-2 w-full bg-slate-200 rounded-full overflow-hidden relative">
                    <div className="h-full bg-gradient-to-r from-emerald-500 to-teal-600 rounded-full w-[72%]" />
                  </div>
                  <div className="flex justify-between text-[10px] text-slate-400 mt-1">
                    <span>Min Target: 65%</span>
                    <span>Max Ceiling: 80%</span>
                  </div>
                </div>

                {/* Micro-Climate & Soil Conditions */}
                <div className="grid grid-cols-3 gap-2 text-center text-xs my-3">
                  <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                    <span className="text-[10px] text-slate-400 block font-medium">Soil Temp</span>
                    <span className="font-bold text-slate-800 text-xs">26.5°C</span>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                    <span className="text-[10px] text-slate-400 block font-medium">Soil pH</span>
                    <span className="font-bold text-slate-800 text-xs">6.8 pH</span>
                  </div>
                  <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                    <span className="text-[10px] text-slate-400 block font-medium">Rain Prob</span>
                    <span className="font-bold text-slate-800 text-xs">20%</span>
                  </div>
                </div>

                {/* AI Irrigation Recommendation */}
                <div className="p-3.5 rounded-xl bg-gradient-to-br from-emerald-900 to-[#0e2c1d] text-white space-y-1.5 shadow-md">
                  <div className="flex items-center gap-1.5 text-emerald-300 text-[11px] font-bold">
                    <Sparkles className="h-3 w-3" />
                    <span>AI Decision Support Recommendation</span>
                  </div>
                  <p className="text-xs font-semibold text-white leading-snug">
                    Recommendation: No Irrigation Needed Today
                  </p>
                  <p className="text-[11px] text-emerald-100/80 leading-relaxed">
                    Root zone moisture is at 72.0% within the target capacity for Rice. Hold off watering and re-evaluate in 24 hours.
                  </p>
                </div>

                <div className="mt-3 text-center text-[10px] text-slate-400 italic">
                  Note: Illustrative example for presentation. Real data streams from registered farmer IoT nodes.
                </div>
              </div>
            </div>

          </div>
        </div>

        {/* Animated Scroll Indicator */}
        <div className="absolute bottom-4 left-1/2 transform -translate-x-1/2 z-10 flex flex-col items-center text-emerald-200/80 text-[10px] tracking-widest font-semibold uppercase animate-bounce">
          <span>Scroll to explore</span>
          <ChevronDown className="h-3.5 w-3.5 text-emerald-300 mt-0.5" />
        </div>
      </section>

      {/* =================================================================== */}
      {/* 3. TRUST / PLATFORM HIGHLIGHTS                                      */}
      {/* =================================================================== */}
      <section className="bg-white py-14 border-y border-slate-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="text-center max-w-2xl mx-auto mb-10">
            <span className="text-xs font-bold text-emerald-800 uppercase tracking-widest block mb-1">
              Engineered for Precision Agriculture
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Core Pillars of the KrishiJal Platform
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            
            {/* 1. Intelligent Irrigation */}
            <div className="p-5 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-md transition-all group">
              <div className="h-11 w-11 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
                <Droplets className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-1.5">
                Intelligent Irrigation
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Calculates precise water requirements using crop evapotranspiration ($ET_c$) models and soil depletion physics.
              </p>
            </div>

            {/* 2. Real-Time Soil Monitoring */}
            <div className="p-5 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-md transition-all group">
              <div className="h-11 w-11 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
                <Activity className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-1.5">
                Real-Time Soil Monitoring
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Tracks volumetric water content, soil temperature, and pH levels to keep root zones in the optimum target band.
              </p>
            </div>

            {/* 3. Weather-Based Insights */}
            <div className="p-5 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-md transition-all group">
              <div className="h-11 w-11 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
                <CloudSun className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-1.5">
                Weather-Based Insights
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Synchronizes micro-weather forecasts and rain probabilities to automatically prevent waterlogging and wasted pumping.
              </p>
            </div>

            {/* 4. AI Agriculture Assistant */}
            <div className="p-5 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-md transition-all group">
              <div className="h-11 w-11 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
                <Bot className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-1.5">
                AI Agriculture Assistant
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Empowers farmers with multilingual voice-driven agronomic decision support in Telugu, Hindi, and English.
              </p>
            </div>

          </div>
        </div>
      </section>

      {/* =================================================================== */}
      {/* 4. ABOUT KRISHIJAL                                                  */}
      {/* =================================================================== */}
      <section id="about" className="py-20 lg:py-28 bg-[#faf8f5]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-14 items-center">
            
            {/* Left: Realistic Agricultural Photography Layout */}
            <div className="lg:col-span-6 relative">
              <div className="relative rounded-3xl overflow-hidden shadow-2xl border border-slate-200/90 aspect-4/3">
                <img 
                  src="https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=1200&q=80" 
                  alt="Modern farmer inspecting precision irrigated fields with smart sensor technology" 
                  className="w-full h-full object-cover"
                  loading="lazy"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                <div className="absolute bottom-5 left-5 right-5 text-white">
                  <span className="px-2.5 py-1 rounded-md bg-emerald-800/90 backdrop-blur-md text-[11px] font-bold text-emerald-200 uppercase tracking-wider mb-2 inline-block">
                    Precision Field Telemetry
                  </span>
                  <p className="text-xs sm:text-sm font-semibold text-white/95">
                    Field-level intelligence designed specifically for Indian agro-climatic conditions.
                  </p>
                </div>
              </div>

              {/* Decorative Floating Metric Card */}
              <div className="absolute -bottom-6 -right-6 hidden sm:block bg-white rounded-2xl p-4 shadow-xl border border-slate-200/80 max-w-[220px]">
                <div className="flex items-center gap-2 mb-1.5">
                  <div className="h-7 w-7 rounded-lg bg-emerald-100 flex items-center justify-center text-emerald-800">
                    <ShieldCheck className="h-4 w-4" />
                  </div>
                  <span className="text-xs font-bold text-slate-800">Zero Hallucination</span>
                </div>
                <p className="text-[11px] text-slate-500 leading-tight">
                  All recommendations strictly grounded in verified sensor telemetry and soil physics.
                </p>
              </div>
            </div>

            {/* Right: Narrative Description */}
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-100 text-emerald-900 text-xs font-bold uppercase tracking-wider">
                <Sprout className="h-3.5 w-3.5 text-emerald-700" />
                <span>About KrishiJal</span>
              </div>

              {/* Exact Heading Required */}
              <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight leading-tight">
                Bringing Intelligence to Every Field.
              </h2>

              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Agriculture in India faces acute challenges: erratic monsoons, rapidly depleting groundwater tables, and high pumping power costs. KrishiJal bridges the gap between field soil science and modern technology by fusing IoT sensor hardware, cloud telemetry, meteorological APIs, and edge artificial intelligence.
              </p>

              <div className="space-y-3.5 pt-2">
                <div className="flex items-start gap-3">
                  <div className="h-6 w-6 rounded-full bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                    ✓
                  </div>
                  <div>
                    <h4 className="text-xs sm:text-sm font-bold text-slate-900">Grounded in Crop Agronomy</h4>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Tailors water application to individual crop varieties (Rice, Cotton, Wheat, Maize) and phenological growth stages.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3">
                  <div className="h-6 w-6 rounded-full bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                    ✓
                  </div>
                  <div>
                    <h4 className="text-xs sm:text-sm font-bold text-slate-900">Hardware-Agnostic Sensor Telemetry</h4>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Accepts standard capacitive, TDR, and multi-depth probe telemetry via secure IoT endpoints with real-time signal validation.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3">
                  <div className="h-6 w-6 rounded-full bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                    ✓
                  </div>
                  <div>
                    <h4 className="text-xs sm:text-sm font-bold text-slate-900">Voice-Accessible for Real Farmers</h4>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Overcomes language and literacy barriers with bidirectional voice interactions in Telugu, Hindi, and English.
                    </p>
                  </div>
                </div>
              </div>

              <div className="pt-2">
                <Link 
                  href="/register"
                  className="inline-flex items-center gap-2 text-xs sm:text-sm font-bold text-emerald-800 hover:text-emerald-700 hover:underline"
                >
                  <span>Experience KrishiJal for your farm</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* =================================================================== */}
      {/* 5. CORE FEATURES                                                    */}
      {/* =================================================================== */}
      <section id="features" className="py-20 bg-white border-t border-slate-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="text-center max-w-2xl mx-auto mb-14">
            <span className="text-xs font-bold text-emerald-800 uppercase tracking-widest block mb-2">
              Comprehensive Farm Irrigation Suite
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              Engineered Capabilities for Crop Optimization
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 mt-2">
              Every feature is implemented and functional within the KrishiJal platform.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            
            {/* 1. Smart Irrigation Scheduling */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <CalendarClock className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Smart Irrigation Scheduling
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Automated watering windows and volume calculations tailored for drip, sprinkler, and furrow systems to prevent under/over-watering.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>View Daily Schedule</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 2. Soil Moisture Monitoring */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Activity className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Soil Moisture Monitoring
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Multi-plot soil moisture tracking mapped against soil texture (Clay, Loam, Sandy) and crop root depth to avoid root hypoxia.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Check Live Depletion</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 3. Weather Forecasting */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <CloudSun className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Weather Forecasting
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Hyperlocal temperature, relative humidity, wind velocity, and precipitation probability to anticipate evapotranspiration spikes.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Micro-Climate Forecast</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 4. ML-Based Irrigation Prediction */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Cpu className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-teal-100 text-teal-900">
                    ML Powered
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  ML-Based Irrigation Prediction
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Machine learning model estimating soil moisture decline curves and classifying water deficit severity before crop stress.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>View ML Predictions</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 5. Water Consumption Analysis */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Droplets className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Water Consumption Analysis
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Liters-delivered tracking across plots with distribution uniformity metrics, highlighting savings versus conventional flood irrigation.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Water Usage Reports</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 6. Crop Health Intelligence */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Sprout className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Crop Health Intelligence
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Phenological stage protection safeguarding critical periods such as flowering and anthesis against moisture stress.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Growth Stage Tracking</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 7. Irrigation History and Analytics */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <BarChart3 className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                    Implemented
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Irrigation History and Analytics
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Auditable chronological logs of every sensor reading, system recommendation, manual override, and weather event.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Audit Historical Logs</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

            {/* 8. Multilingual AI Voice Assistant */}
            <div className="p-6 rounded-2xl bg-[#faf8f5] border border-slate-200/80 hover:border-emerald-300 hover:shadow-lg transition-all group flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Bot className="h-5 w-5" />
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-700 text-white">
                    Voice & LLM
                  </span>
                </div>
                <h3 className="font-bold text-slate-900 text-base mb-1.5">
                  Multilingual AI Voice Assistant
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Natural conversation in Telugu, Hindi, and English grounded in live field telemetry powered by Ollama Llama 3.2.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-slate-200/60 text-[11px] font-semibold text-emerald-800 flex items-center gap-1">
                <span>Ask Agronomic AI</span>
                <ChevronRight className="h-3 w-3" />
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* =================================================================== */}
      {/* 6. HOW IT WORKS                                                     */}
      {/* =================================================================== */}
      <section id="how-it-works" className="py-20 lg:py-28 bg-[#faf8f5] border-t border-slate-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="text-center max-w-2xl mx-auto mb-16">
            <span className="text-xs font-bold text-emerald-800 uppercase tracking-widest block mb-2">
              From Sensor to Soil
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight">
              How KrishiJal Powers Your Farm
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 mt-2">
              A seamless four-step process turning raw soil readings into optimized crop yields.
            </p>
          </div>

          {/* Desktop Horizontal Process / Mobile Vertical Timeline */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-8 relative">
            
            {/* Step 1 */}
            <div className="flex flex-col items-start relative bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="h-10 w-10 rounded-xl bg-emerald-800 text-white flex items-center justify-center font-bold text-sm mb-4 shadow-sm">
                01
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-2">
                Register Your Farm
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Add your field plots, soil classification (Clay, Loam, Sandy), crop variety, sowing date, and irrigation hardware.
              </p>
            </div>

            {/* Step 2 */}
            <div className="flex flex-col items-start relative bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="h-10 w-10 rounded-xl bg-emerald-800 text-white flex items-center justify-center font-bold text-sm mb-4 shadow-sm">
                02
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-2">
                Connect & Monitor Fields
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Capture live telemetry from soil moisture probes, root zone temperature nodes, and regional weather stations.
              </p>
            </div>

            {/* Step 3 */}
            <div className="flex flex-col items-start relative bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="h-10 w-10 rounded-xl bg-emerald-800 text-white flex items-center justify-center font-bold text-sm mb-4 shadow-sm">
                03
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-2">
                Analyze Soil & Weather
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                KrishiJal computes current root-zone depletion against optimal thresholds and cross-references upcoming rain.
              </p>
            </div>

            {/* Step 4 */}
            <div className="flex flex-col items-start relative bg-white p-6 rounded-2xl border border-slate-200/80 shadow-xs">
              <div className="h-10 w-10 rounded-xl bg-emerald-800 text-white flex items-center justify-center font-bold text-sm mb-4 shadow-sm">
                04
              </div>
              <h3 className="font-bold text-slate-900 text-base mb-2">
                Receive Smart Recommendations
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Get explicit decisions: water now with exact liter volume, hold off due to rain, or speak to the AI Assistant for advice.
              </p>
            </div>

          </div>

          <div className="mt-12 text-center">
            <Link 
              href="/register"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-emerald-800 hover:bg-emerald-700 text-white font-bold text-xs sm:text-sm shadow-md hover:shadow-lg transition-all"
            >
              <span>Set Up Your Farm in Minutes</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

        </div>
      </section>

      {/* =================================================================== */}
      {/* 7. AI TECHNOLOGY SECTION                                            */}
      {/* =================================================================== */}
      <section id="ai-tech" className="py-20 lg:py-28 bg-[#0b2417] text-white relative overflow-hidden">
        
        {/* Subtle geometric grid backdrop */}
        <div className="absolute inset-0 bg-[radial-gradient(#1e4c34_1px,transparent_1px)] [background-size:24px_24px] opacity-25" />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="max-w-3xl mb-14">
            <span className="text-xs font-bold text-emerald-400 uppercase tracking-widest block mb-2">
              Advanced Agronomic Intelligence
            </span>
            <h2 className="text-3xl sm:text-4xl font-black text-white tracking-tight">
              Science-Backed Machine Learning & Retrieval-Augmented AI
            </h2>
            <p className="text-xs sm:text-sm text-emerald-100/80 mt-3 leading-relaxed">
              No generic chatbot. KrishiJal integrates a high-performance Python FastAPI intelligence pipeline with pre-trained open-weight language models and agronomic rule engines.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            
            {/* 1. Machine Learning */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <Cpu className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">Machine Learning Pipeline</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Trained regression and classification models estimating evapotranspiration and soil moisture depletion trends across growth cycles.
              </p>
            </div>

            {/* 2. IoT Sensor Integration */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <Radio className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">IoT Sensor Ingestion</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Robust REST endpoints receiving telemetry from soil probes with automated boundary checking and anomaly diagnostics.
              </p>
            </div>

            {/* 3. Predictive Water Management */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <TrendingUp className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">Predictive Water Balance</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Synchronizes multi-day rainfall probability with root-zone hydration to suppress redundant pumping cycles.
              </p>
            </div>

            {/* 4. Retrieval-Augmented AI Assistant */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <Database className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">RAG Telemetry Grounding</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Queries extract authenticated farmer records from PostgreSQL before prompting the Ollama Llama 3.2 model, eliminating hallucinations.
              </p>
            </div>

            {/* 5. Multilingual Voice Interaction */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <Mic className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">Indic Speech Recognition</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Dual-mode speech recognition combining Web Speech API and PCM 16kHz WAV backend transcription for Telugu, Hindi, and English.
              </p>
            </div>

            {/* 6. Agronomic Speech Localization */}
            <div className="p-6 rounded-2xl bg-emerald-900/40 border border-emerald-500/20 backdrop-blur-sm space-y-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/20 text-emerald-300 flex items-center justify-center">
                <Volume2 className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-base text-white">Multilingual Speech Synthesis</h3>
              <p className="text-xs text-emerald-100/70 leading-relaxed">
                Native text-to-speech engine generating authentic Telugu (`te-IN`), Hindi (`hi-IN`), and Indian English (`en-IN`) spoken audio.
              </p>
            </div>

          </div>

        </div>
      </section>

      {/* =================================================================== */}
      {/* 8. AI ASSISTANT SHOWCASE                                            */}
      {/* =================================================================== */}
      <section className="py-20 lg:py-28 bg-white border-t border-slate-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            
            {/* Left: Explanation */}
            <div className="lg:col-span-5 space-y-5">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold uppercase tracking-wider">
                <Bot className="h-3.5 w-3.5" />
                <span>Multilingual AI Voice Assistant</span>
              </div>

              <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 tracking-tight leading-tight">
                Ask Questions in Your Native Language.
              </h2>

              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                Indian farmers can speak or type directly to KrishiJal in <strong>Telugu</strong>, <strong>Hindi</strong>, or <strong>English</strong>. The assistant retrieves actual soil moisture and weather conditions from their registered fields to provide immediate, actionable agronomic advice.
              </p>

              {/* Language Switcher Tabs for Mock Showcase */}
              <div className="pt-2">
                <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block mb-2">
                  Select Demo Language Showcase:
                </span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setActiveVoiceTab('te')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
                      activeVoiceTab === 'te'
                        ? 'bg-emerald-800 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    🌾 తెలుగు (Telugu)
                  </button>

                  <button
                    onClick={() => setActiveVoiceTab('hi')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
                      activeVoiceTab === 'hi'
                        ? 'bg-emerald-800 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    🇮🇳 हिन्दी (Hindi)
                  </button>

                  <button
                    onClick={() => setActiveVoiceTab('en')}
                    className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
                      activeVoiceTab === 'en'
                        ? 'bg-emerald-800 text-white shadow-sm'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    🔊 English
                  </button>
                </div>
              </div>

              <div className="pt-3">
                <Link 
                  href="/ai-assistant"
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-800 hover:bg-emerald-700 text-white text-xs font-bold shadow-md hover:shadow-lg transition-all"
                >
                  <Bot className="h-4 w-4" />
                  <span>Launch Live AI Assistant</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>

            {/* Right: Mock Conversation Card */}
            <div className="lg:col-span-7">
              <div className="rounded-2xl bg-[#faf8f5] border border-slate-200/90 shadow-xl p-5 sm:p-6 relative">
                
                {/* Header */}
                <div className="flex items-center justify-between pb-3.5 border-b border-slate-200 text-xs">
                  <div className="flex items-center gap-2 font-bold text-slate-800">
                    <div className="h-7 w-7 rounded-lg bg-emerald-800 text-emerald-200 flex items-center justify-center">
                      <Bot className="h-4 w-4" />
                    </div>
                    <span>KrishiJal Agronomic Assistant</span>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-700 text-[10px] font-semibold">
                    Demonstration Mock Interaction
                  </span>
                </div>

                {/* Conversation Stream */}
                <div className="py-4 space-y-4">
                  
                  {/* Telugu Mock */}
                  {activeVoiceTab === 'te' && (
                    <>
                      {/* User message */}
                      <div className="flex items-start justify-end gap-2.5">
                        <div className="bg-emerald-900 text-white text-xs sm:text-sm px-4 py-2.5 rounded-2xl rounded-tr-xs max-w-[85%] shadow-xs">
                          <p className="font-medium">ఈ రోజు నా వరి పొలానికి నీరు పెట్టాలా?</p>
                          <span className="text-[10px] text-emerald-200/70 mt-1 block text-right">Voice Input • 09:15 AM</span>
                        </div>
                      </div>

                      {/* AI response */}
                      <div className="flex items-start gap-2.5">
                        <div className="h-7 w-7 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5">
                          <Bot className="h-4 w-4" />
                        </div>
                        <div className="bg-white border border-slate-200/90 text-xs sm:text-sm px-4 py-3.5 rounded-2xl rounded-tl-xs max-w-[90%] shadow-xs space-y-2">
                          <div className="flex items-center justify-between text-[11px] text-slate-500 pb-1.5 border-b border-slate-100">
                            <span className="font-bold text-emerald-800">క్రిషిజాల్ వ్యవసాయ సహాయకుడు</span>
                            <span className="bg-emerald-50 text-emerald-700 px-1.5 py-0.5 rounded text-[10px] font-semibold">తెలుగు</span>
                          </div>
                          
                          <p className="font-bold text-slate-900">
                            సిఫార్సు: ఈ రోజు నీరు పెట్టవలసిన అవసరం లేదు (తేమ అనుకూలంగా ఉంది)
                          </p>
                          <p className="text-slate-600 text-xs leading-relaxed">
                            <strong>పొలం:</strong> ఫీల్డ్ 1 - వరి (శాఖాభివృద్ధి దశ)<br />
                            <strong>ప్రస్తుత పరిస్థితి:</strong> నేల తేమ <strong>72.0%</strong> వద్ద ఉంది (లక్ష్య పరిధి: 65%–80%). వాతావరణం: 29.5°C, వర్ష సూచన 20%.<br />
                            <strong>కారణం:</strong> నేలలో వేర్లకు అవసరమైన తేమ సరిపడా ఉంది. అదనపు నీరు అవసరం లేదు.
                          </p>

                          <div className="pt-2 flex items-center gap-2 text-xs">
                            <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold text-[11px] flex items-center gap-1">
                              <Volume2 className="h-3 w-3 text-emerald-700" />
                              <span>వినండి (Google Speech • te-IN)</span>
                            </span>
                          </div>
                        </div>
                      </div>
                    </>
                  )}

                  {/* Hindi Mock */}
                  {activeVoiceTab === 'hi' && (
                    <>
                      {/* User message */}
                      <div className="flex items-start justify-end gap-2.5">
                        <div className="bg-emerald-900 text-white text-xs sm:text-sm px-4 py-2.5 rounded-2xl rounded-tr-xs max-w-[85%] shadow-xs">
                          <p className="font-medium">क्या आज मेरे धान के खेत को पानी देने की जरूरत है?</p>
                          <span className="text-[10px] text-emerald-200/70 mt-1 block text-right">Voice Input • 09:15 AM</span>
                        </div>
                      </div>

                      {/* AI response */}
                      <div className="flex items-start gap-2.5">
                        <div className="h-7 w-7 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5">
                          <Bot className="h-4 w-4" />
                        </div>
                        <div className="bg-white border border-slate-200/90 text-xs sm:text-sm px-4 py-3.5 rounded-2xl rounded-tl-xs max-w-[90%] shadow-xs space-y-2">
                          <div className="flex items-center justify-between text-[11px] text-slate-500 pb-1.5 border-b border-slate-100">
                            <span className="font-bold text-emerald-800">कृषि-जल सहायक</span>
                            <span className="bg-emerald-50 text-emerald-700 px-1.5 py-0.5 rounded text-[10px] font-semibold">हिन्दी</span>
                          </div>
                          
                          <p className="font-bold text-slate-900">
                            सिफ़ारिश: आज सिंचाई की आवश्यकता नहीं है (नमी पर्याप्त है)
                          </p>
                          <p className="text-slate-600 text-xs leading-relaxed">
                            <strong>खेत:</strong> फील्ड 1 - धान (वानस्पतिक वृद्धि अवस्था)<br />
                            <strong>वर्तमान स्थिति:</strong> मिट्टी की नमी <strong>72.0%</strong> पर अनुकूल है (लक्ष्य: 65%–80%)। मौसम: 29.5°C, बारिश की संभावना 20%।<br />
                            <strong>कारण:</strong> जड़ क्षेत्र में पर्याप्त पानी उपलब्ध है। 24 घंटे बाद पुनः जांच करें।
                          </p>

                          <div className="pt-2 flex items-center gap-2 text-xs">
                            <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold text-[11px] flex items-center gap-1">
                              <Volume2 className="h-3 w-3 text-emerald-700" />
                              <span>सुनें (Google Speech • hi-IN)</span>
                            </span>
                          </div>
                        </div>
                      </div>
                    </>
                  )}

                  {/* English Mock */}
                  {activeVoiceTab === 'en' && (
                    <>
                      {/* User message */}
                      <div className="flex items-start justify-end gap-2.5">
                        <div className="bg-emerald-900 text-white text-xs sm:text-sm px-4 py-2.5 rounded-2xl rounded-tr-xs max-w-[85%] shadow-xs">
                          <p className="font-medium">Does my field need irrigation today?</p>
                          <span className="text-[10px] text-emerald-200/70 mt-1 block text-right">Voice Input • 09:15 AM</span>
                        </div>
                      </div>

                      {/* AI response */}
                      <div className="flex items-start gap-2.5">
                        <div className="h-7 w-7 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center shrink-0 mt-0.5">
                          <Bot className="h-4 w-4" />
                        </div>
                        <div className="bg-white border border-slate-200/90 text-xs sm:text-sm px-4 py-3.5 rounded-2xl rounded-tl-xs max-w-[90%] shadow-xs space-y-2">
                          <div className="flex items-center justify-between text-[11px] text-slate-500 pb-1.5 border-b border-slate-100">
                            <span className="font-bold text-emerald-800">KrishiJal Agronomic Assistant</span>
                            <span className="bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded text-[10px] font-semibold">English</span>
                          </div>
                          
                          <p className="font-bold text-slate-900">
                            Recommendation: No Irrigation Needed Today
                          </p>
                          <p className="text-slate-600 text-xs leading-relaxed">
                            <strong>Field:</strong> Field 1 - Rice (Vegetative Stage)<br />
                            <strong>Current condition:</strong> Soil moisture is optimal at <strong>72.0%</strong> (target: 65%–80%). Weather: 29.5°C, 20% rain probability.<br />
                            <strong>Reason:</strong> Root zone hydration is adequate. Re-evaluate sensor readings in 24 hours.
                          </p>

                          <div className="pt-2 flex items-center gap-2 text-xs">
                            <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold text-[11px] flex items-center gap-1">
                              <Volume2 className="h-3 w-3 text-emerald-700" />
                              <span>Listen (Google Speech • en-IN)</span>
                            </span>
                          </div>
                        </div>
                      </div>
                    </>
                  )}

                </div>

                <div className="pt-2 text-[11px] text-slate-400 border-t border-slate-100 flex items-center justify-between">
                  <span>Grounding: Field 1 Telemetry (IoT Node #SNS-001)</span>
                  <span className="text-emerald-700 font-semibold">Live Interactive Chat in Dashboard →</span>
                </div>
              </div>
            </div>

          </div>

        </div>
      </section>

      {/* =================================================================== */}
      {/* 9. FINAL CALL TO ACTION                                             */}
      {/* =================================================================== */}
      <section className="py-20 lg:py-24 bg-gradient-to-br from-[#091f14] via-[#0d2a1b] to-[#091f14] text-white relative overflow-hidden">
        
        {/* Subtle glow accents */}
        <div className="absolute top-0 right-1/4 w-96 h-96 bg-emerald-600/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-1/4 w-96 h-96 bg-teal-600/10 rounded-full blur-3xl pointer-events-none" />

        <div className="relative max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
          
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 text-emerald-300 text-xs font-semibold border border-emerald-400/30">
            <Sprout className="h-3.5 w-3.5" />
            <span>Ready for Smarter Water Management</span>
          </div>

          {/* Exact Headline Required */}
          <h2 className="text-3xl sm:text-4xl lg:text-5xl font-black text-white tracking-tight leading-tight max-w-2xl mx-auto">
            Your Fields Deserve Smarter Decisions.
          </h2>

          {/* Exact Description Required */}
          <p className="text-sm sm:text-base text-emerald-100/90 max-w-xl mx-auto font-normal leading-relaxed">
            Start managing your farm with intelligent monitoring, predictive insights and smarter irrigation.
          </p>

          {/* Exact Button Required */}
          <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4">
            <Link 
              href="/register"
              className="w-full sm:w-auto px-8 py-4 rounded-xl bg-white hover:bg-emerald-50 text-emerald-950 font-black text-xs sm:text-sm shadow-xl hover:shadow-2xl transition-all transform hover:-translate-y-0.5"
            >
              Get Started with KrishiJal
            </Link>

            <Link 
              href="/login"
              className="w-full sm:w-auto px-7 py-3.5 rounded-xl bg-transparent hover:bg-emerald-800/40 text-emerald-200 border border-emerald-400/30 font-bold text-xs sm:text-sm transition-all"
            >
              Sign In to Your Dashboard
            </Link>
          </div>

          <p className="text-[11px] text-emerald-300/70 pt-2">
            No proprietary hardware lock-in • Works with open standard soil sensors • Instant free registration
          </p>
        </div>
      </section>

      {/* =================================================================== */}
      {/* 10. FOOTER                                                          */}
      {/* =================================================================== */}
      <footer className="bg-[#06150e] text-slate-400 text-xs border-t border-emerald-950/40 py-14">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="grid grid-cols-1 md:grid-cols-12 gap-10 pb-12 border-b border-emerald-950/60">
            
            {/* Column 1: Logo & Mission */}
            <div className="md:col-span-5 space-y-4">
              <div className="flex items-center gap-2.5">
                <div className="h-9 w-9 rounded-xl bg-emerald-800 text-emerald-200 flex items-center justify-center font-bold">
                  <Droplets className="h-5 w-5" />
                </div>
                <span className="font-extrabold text-white text-lg tracking-tight">
                  KRISHIJAL
                </span>
              </div>
              <p className="text-slate-400 text-xs leading-relaxed max-w-sm">
                AI-Powered Smart Irrigation System for Predictive Water Management and Crop Optimization. Uniting soil science, IoT telemetry, and edge LLMs to conserve water and protect Indian farm yields.
              </p>
              <div className="text-[11px] text-emerald-400/80 font-medium">
                Built for Infosys Springboard Virtual Internship Program
              </div>
            </div>

            {/* Column 2: Navigation Links */}
            <div className="md:col-span-3 space-y-3">
              <h4 className="font-bold text-white text-xs uppercase tracking-wider">Platform Links</h4>
              <ul className="space-y-2">
                <li><a href="#hero" className="hover:text-emerald-400 transition-colors">Home</a></li>
                <li><a href="#features" className="hover:text-emerald-400 transition-colors">Core Features</a></li>
                <li><a href="#how-it-works" className="hover:text-emerald-400 transition-colors">How It Works</a></li>
                <li><a href="#ai-tech" className="hover:text-emerald-400 transition-colors">AI Technology</a></li>
                <li><a href="#about" className="hover:text-emerald-400 transition-colors">About KrishiJal</a></li>
              </ul>
            </div>

            {/* Column 3: In-App Direct Features */}
            <div className="md:col-span-4 space-y-3">
              <h4 className="font-bold text-white text-xs uppercase tracking-wider">Farmer Application</h4>
              <ul className="space-y-2">
                <li><Link href="/login" className="hover:text-emerald-400 transition-colors">Farmer Sign In</Link></li>
                <li><Link href="/register" className="hover:text-emerald-400 transition-colors">Create Farmer Account</Link></li>
                <li><Link href="/dashboard" className="hover:text-emerald-400 transition-colors">Telemetry Dashboard</Link></li>
                <li><Link href="/ai-assistant" className="hover:text-emerald-400 transition-colors">Multilingual AI Voice Assistant</Link></li>
                <li><Link href="/irrigation-schedule" className="hover:text-emerald-400 transition-colors">Irrigation Schedule Planner</Link></li>
              </ul>
            </div>

          </div>

          {/* Bottom Copyright Bar */}
          <div className="pt-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-[11px] text-slate-500">
            <div>
              © 2026 KrishiJal. AI-Powered Smart Irrigation System for Predictive Water Management and Crop Optimization. All rights reserved.
            </div>
            <div className="flex items-center gap-4 text-slate-500">
              <span>Next.js • FastAPI • PostgreSQL • Ollama Llama 3.2</span>
            </div>
          </div>

        </div>
      </footer>

    </div>
  );
}

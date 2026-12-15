'use client';

import React, { useState, useEffect } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { SUPPORTED_LANGUAGES } from '@/lib/i18n';
import {
  Settings,
  User,
  Languages,
  Bell,
  BellRing,
  BellOff,
  Check,
  ShieldCheck,
  Send,
  AlertTriangle,
  Loader2,
  MessageSquare,
  Smartphone,
  Mail,
} from 'lucide-react';
import { LanguageCode } from '@/types';
import {
  inspectWebPushStatus,
  enableWebPushNotifications,
  disableWebPushNotifications,
  WebPushStatus,
  WebPushStepError,
} from '@/lib/webPush';
import { apiService } from '@/lib/apiService';

export default function SettingsPage() {
  const { user, updateLanguage, updateUserProfile } = useAuth();
  const { lang, t, setLanguage } = useTranslation();

  const [fullName, setFullName] = useState(user?.fullName || '');
  const [email, setEmail] = useState(user?.email || '');
  const [mobile, setMobile] = useState(user?.mobile || '');
  const [state, setState] = useState(user?.state || 'Karnataka');
  const [district, setDistrict] = useState(user?.district || 'Dharwad');

  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [langToast, setLangToast] = useState(false);
  const [pushStatus, setPushStatus] = useState<WebPushStatus | null>(null);
  const [pushBusy, setPushBusy] = useState(false);
  const [pushFeedback, setPushFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const [smsPrefs, setSmsPrefs] = useState<{
    sms_notifications_enabled: boolean;
    mobile_verified: boolean;
    mobile_verified_at: string | null;
    has_mobile_number: boolean;
    masked_mobile_number: string | null;
    twilio_sms_configured: boolean;
    twilio_verify_configured: boolean;
  } | null>(null);
  const [smsDeliveries, setSmsDeliveries] = useState<Array<{
    id: string;
    title: string;
    status: string;
    provider_error_code: string | null;
    error_message: string | null;
    created_at: string | null;
  }>>([]);
  const [smsBusy, setSmsBusy] = useState(false);
  const [smsFeedback, setSmsFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [otpPending, setOtpPending] = useState(false);
  const [otpCode, setOtpCode] = useState('');

  const [emailPrefs, setEmailPrefs] = useState<{
    email_notifications_enabled: boolean;
    has_email: boolean;
    email_address: string | null;
    masked_email: string | null;
    resend_configured: boolean;
    sender_verified: boolean;
    sender_email_display: string | null;
    configuration_issue: string | null;
  } | null>(null);
  const [emailDeliveries, setEmailDeliveries] = useState<Array<{
    id: string;
    title: string;
    status: string;
    attempt_count: number;
    error_message: string | null;
    created_at: string | null;
  }>>([]);
  const [emailBusy, setEmailBusy] = useState(false);
  const [emailFeedback, setEmailFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const [tgPrefs, setTgPrefs] = useState<{
    bot_configured: boolean;
    bot_username: string | null;
    linked: boolean;
    telegram_notifications_enabled: boolean;
    linked_username: string | null;
    masked_chat_id: string | null;
    linked_at: string | null;
    has_expired_pending_link: boolean;
    category_preferences: Record<string, boolean>;
    last_delivery_status: string | null;
    last_delivery_error: string | null;
    last_delivery_at: string | null;
    configuration_issue: string | null;
  } | null>(null);
  const [tgCatDraft, setTgCatDraft] = useState<Record<string, boolean>>({});
  const [tgDeliveries, setTgDeliveries] = useState<Array<{
    id: string;
    title: string;
    status: string;
    attempt_count: number;
    error_message: string | null;
    created_at: string | null;
  }>>([]);
  const [tgConnectLink, setTgConnectLink] = useState<string | null>(null);
  const [tgBusy, setTgBusy] = useState(false);
  const [tgFeedback, setTgFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadEmailState = async () => {
    try {
      const [prefs, hist] = await Promise.all([
        apiService.notifications.getEmailPreferences(),
        apiService.notifications.getEmailDeliveries().catch(() => ({ total: 0, deliveries: [] })),
      ]);
      setEmailPrefs(prefs);
      setEmailDeliveries(hist.deliveries || []);
    } catch {
      // Ignore if offline or unauthenticated
    }
  };

  const loadSmsState = async () => {
    try {
      const [prefs, hist] = await Promise.all([
        apiService.notifications.getSmsPreferences(),
        apiService.notifications.getSmsDeliveries().catch(() => ({ total: 0, deliveries: [] })),
      ]);
      setSmsPrefs(prefs);
      setSmsDeliveries(hist.deliveries || []);
    } catch {
      // Ignore if offline or unauthenticated
    }
  };

  const loadTelegramState = async () => {
    try {
      const [prefs, hist] = await Promise.all([
        apiService.notifications.getTelegramPreferences(),
        apiService.notifications.getTelegramDeliveries().catch(() => ({ total: 0, deliveries: [] })),
      ]);
      setTgPrefs(prefs);
      setTgCatDraft(prefs.category_preferences || {});
      setTgDeliveries(hist.deliveries || []);
    } catch {
      // Ignore if offline or unauthenticated
    }
  };

  useEffect(() => {
    if (user) {
      setFullName(user.fullName || '');
      setEmail(user.email || '');
      setMobile(user.mobile || '');
      setState(user.state || 'Karnataka');
      setDistrict(user.district || 'Dharwad');
      inspectWebPushStatus()
        .then(setPushStatus)
        .catch(() => null);
      loadSmsState();
      loadEmailState();
      loadTelegramState();
    }
  }, [user]);

  const handleEnablePush = async () => {
    setPushBusy(true);
    setPushFeedback(null);
    try {
      const next = await enableWebPushNotifications();
      setPushStatus(next);
      setPushFeedback({ type: 'success', text: t.settingsPage.pushEnabledToast });
    } catch (err: any) {
      const refreshed = await inspectWebPushStatus().catch(() => null);
      if (refreshed) setPushStatus(refreshed);
      let errorText = err?.message || t.settingsPage.pushPermissionDeniedHelp;
      if (err instanceof WebPushStepError) {
        if (err.code === 'BRAVE_PUSH_DISABLED') {
          errorText = t.settingsPage.pushBraveHelp;
        } else if (err.code === 'PUSH_SERVICE_ERROR') {
          errorText = `${t.settingsPage.pushServiceErrorHelp}${err.rawDetail ? ` (${err.rawDetail})` : ''}`;
        }
      } else if (/push service error/i.test(String(err?.message || ''))) {
        errorText = refreshed?.isBrave ? t.settingsPage.pushBraveHelp : t.settingsPage.pushServiceErrorHelp;
      }
      setPushFeedback({
        type: 'error',
        text: errorText,
      });
    } finally {
      setPushBusy(false);
    }
  };

  const handleDisablePush = async () => {
    setPushBusy(true);
    setPushFeedback(null);
    try {
      const next = await disableWebPushNotifications();
      setPushStatus(next);
      setPushFeedback({ type: 'success', text: t.settingsPage.pushDisabledToast });
    } catch (err: any) {
      setPushFeedback({
        type: 'error',
        text: err?.message || 'Failed to disable Web Push notifications.',
      });
    } finally {
      setPushBusy(false);
    }
  };

  const handleSendTestPush = async () => {
    setPushBusy(true);
    setPushFeedback(null);
    try {
      const res = await apiService.notifications.sendTestPush();
      setPushFeedback({
        type: res.sent > 0 ? 'success' : 'error',
        text: res.sent > 0 ? t.settingsPage.pushTestSentToast : res.message,
      });
      const refreshed = await inspectWebPushStatus().catch(() => null);
      if (refreshed) setPushStatus(refreshed);
    } catch (err: any) {
      setPushFeedback({
        type: 'error',
        text: err?.message || 'Failed to dispatch test push notification.',
      });
    } finally {
      setPushBusy(false);
    }
  };

  const handleToggleEmailAlerts = async (enabled: boolean) => {
    setEmailBusy(true);
    setEmailFeedback(null);
    try {
      const updated = await apiService.notifications.updateEmailPreferences(enabled);
      setEmailPrefs(updated);
      setEmailFeedback({
        type: 'success',
        text: enabled ? t.settingsPage.emailEnabledToast : t.settingsPage.emailDisabledToast,
      });
    } catch (err: any) {
      setEmailFeedback({
        type: 'error',
        text: err?.message || 'Failed to update email preferences.',
      });
    } finally {
      setEmailBusy(false);
    }
  };

  const handleSendTestEmail = async () => {
    setEmailBusy(true);
    setEmailFeedback(null);
    try {
      const res = await apiService.notifications.sendTestEmail();
      await loadEmailState();
      setEmailFeedback({
        type: res.sent > 0 ? 'success' : 'error',
        text: res.sent > 0 ? t.settingsPage.emailTestSentToast : res.message,
      });
    } catch (err: any) {
      setEmailFeedback({
        type: 'error',
        text: err?.message || 'Failed to dispatch test email.',
      });
    } finally {
      setEmailBusy(false);
    }
  };

  const handleConnectTelegram = async () => {
    setTgBusy(true);
    setTgFeedback(null);
    try {
      const res = await apiService.notifications.connectTelegram();
      setTgConnectLink(res.deep_link_url || null);
      setTgFeedback({ type: 'success', text: res.deep_link_url ? t.settingsPage.tgConnectCreatedMsg : res.message });
      await loadTelegramState();
    } catch (err: any) {
      setTgFeedback({ type: 'error', text: err?.message || 'Unable to generate Telegram link.' });
    } finally {
      setTgBusy(false);
    }
  };

  const handleDisconnectTelegram = async () => {
    setTgBusy(true);
    setTgFeedback(null);
    setTgConnectLink(null);
    try {
      const updated = await apiService.notifications.disconnectTelegram();
      setTgPrefs(updated);
      setTgFeedback({ type: 'success', text: t.settingsPage.tgDisconnectedMsg });
    } catch (err: any) {
      setTgFeedback({ type: 'error', text: err?.message || 'Unable to disconnect Telegram.' });
    } finally {
      setTgBusy(false);
    }
  };

  const handleToggleTelegram = async (enabled: boolean) => {
    setTgBusy(true);
    setTgFeedback(null);
    try {
      const updated = await apiService.notifications.updateTelegramPreferences({
        telegram_notifications_enabled: enabled,
      });
      setTgPrefs(updated);
      setTgFeedback({ type: 'success', text: t.settingsPage.tgPrefsSavedMsg });
    } catch (err: any) {
      setTgFeedback({ type: 'error', text: err?.message || 'Unable to update Telegram preference.' });
    } finally {
      setTgBusy(false);
    }
  };

  const handleSaveTelegramCategories = async () => {
    setTgBusy(true);
    setTgFeedback(null);
    try {
      const updated = await apiService.notifications.updateTelegramPreferences({
        category_preferences: tgCatDraft,
      });
      setTgPrefs(updated);
      setTgFeedback({ type: 'success', text: t.settingsPage.tgPrefsSavedMsg });
    } catch (err: any) {
      setTgFeedback({ type: 'error', text: err?.message || 'Unable to save Telegram categories.' });
    } finally {
      setTgBusy(false);
    }
  };

  const handleSendTestTelegram = async () => {
    setTgBusy(true);
    setTgFeedback(null);
    try {
      const res = await apiService.notifications.sendTestTelegram();
      await loadTelegramState();
      setTgFeedback({
        type: res.sent > 0 ? 'success' : 'error',
        text: res.sent > 0 ? t.settingsPage.tgTestSentMsg : res.message,
      });
    } catch (err: any) {
      setTgFeedback({ type: 'error', text: err?.message || 'Telegram delivery failed.' });
    } finally {
      setTgBusy(false);
    }
  };

  const handleLanguagePick = (code: LanguageCode) => {
    setLanguage(code);
    updateLanguage(code);
    setLangToast(true);
    setTimeout(() => setLangToast(false), 2500);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    setSaveSuccess(false);
    const res = await updateUserProfile({ fullName, email, mobile, state, district });
    if (res.success) {
      setSaveSuccess(true);
      setOtpPending(false);
      await Promise.all([loadSmsState(), loadEmailState()]);
      setTimeout(() => setSaveSuccess(false), 3000);
    } else {
      setSaveError(res.error || 'Failed to update profile.');
    }
  };

  const handleSendOtp = async () => {
    setSmsBusy(true);
    setSmsFeedback(null);
    try {
      const res = await apiService.notifications.sendMobileOtp();
      setOtpPending(true);
      setSmsFeedback({ type: 'success', text: res.message || t.settingsPage.smsOtpSentMsg });
    } catch (err: any) {
      setSmsFeedback({
        type: 'error',
        text: err?.message || 'Failed to send verification OTP.',
      });
    } finally {
      setSmsBusy(false);
    }
  };

  const handleConfirmOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setSmsBusy(true);
    setSmsFeedback(null);
    try {
      await apiService.notifications.confirmMobileOtp(otpCode.trim());
      setOtpPending(false);
      setOtpCode('');
      await loadSmsState();
      setSmsFeedback({ type: 'success', text: t.settingsPage.smsVerifySuccessMsg });
    } catch (err: any) {
      setSmsFeedback({
        type: 'error',
        text: err?.message || 'Invalid verification code.',
      });
    } finally {
      setSmsBusy(false);
    }
  };

  const handleToggleSmsAlerts = async (enabled: boolean) => {
    setSmsBusy(true);
    setSmsFeedback(null);
    try {
      const updated = await apiService.notifications.updateSmsPreferences(enabled);
      setSmsPrefs(updated);
      setSmsFeedback({
        type: 'success',
        text: enabled ? t.settingsPage.smsEnabledToast : t.settingsPage.smsDisabledToast,
      });
    } catch (err: any) {
      setSmsFeedback({
        type: 'error',
        text: err?.message || 'Failed to update SMS preferences.',
      });
    } finally {
      setSmsBusy(false);
    }
  };

  const handleSendTestSms = async () => {
    setSmsBusy(true);
    setSmsFeedback(null);
    try {
      const res = await apiService.notifications.sendTestSms();
      await loadSmsState();
      setSmsFeedback({
        type: res.accepted > 0 ? 'success' : 'error',
        text: res.accepted > 0 ? `${t.settingsPage.smsTestAcceptedMsg} (${res.message})` : res.message,
      });
    } catch (err: any) {
      setSmsFeedback({
        type: 'error',
        text: err?.message || 'Failed to dispatch test SMS.',
      });
    } finally {
      setSmsBusy(false);
    }
  };

  return (
    <DashboardShell>
      <div className="space-y-6 max-w-4xl">
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800 shrink-0">
              <Settings className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                {t.settingsPage.pageTitle}
              </h1>
              <p className="text-xs text-slate-500 mt-0.5">{t.settingsPage.pageSubtitle}</p>
            </div>
          </div>
        </div>

        {/* Language Selection Card */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Languages className="h-5 w-5 text-emerald-800 shrink-0" />
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  {t.settingsPage.regionalLanguageTitle}
                </h2>
                <p className="text-xs text-slate-500">{t.settingsPage.regionalLanguageSubtitle}</p>
              </div>
            </div>

            <span className="text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
              {t.settingsPage.languageEngineBadge}
            </span>
          </div>

          {langToast && (
            <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 font-semibold flex items-center gap-2">
              <Check className="h-4 w-4 text-emerald-700" />
              <span>{t.settingsPage.languageSavedToast}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-4">
            {SUPPORTED_LANGUAGES.map((l) => (
              <button
                key={l.code}
                type="button"
                data-testid={`settings-lang-${l.code}`}
                onClick={() => handleLanguagePick(l.code)}
                className={`min-h-[68px] p-4 rounded-xl border text-left transition-all ${
                  lang === l.code
                    ? 'border-emerald-700 bg-emerald-50 text-emerald-950 ring-2 ring-emerald-600 shadow-xs'
                    : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm">
                    {l.nativeLabel} ({l.label})
                  </span>
                  {lang === l.code && <Check className="h-4 w-4 text-emerald-700 shrink-0" />}
                </div>
                <p className="text-[11px] text-slate-600 mt-1">{l.description}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Profile Details Form */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="pb-4 border-b border-slate-100">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <User className="h-5 w-5 text-emerald-800" />
              {t.settingsPage.profileTitle}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">{t.settingsPage.profileSubtitle}</p>
          </div>

          {saveSuccess && (
            <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2">
              <Check className="h-4 w-4 text-emerald-600" />
              <span>{t.settingsPage.profileUpdatedMsg}</span>
            </div>
          )}

          {saveError && (
            <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 font-semibold flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
              <span>{saveError}</span>
            </div>
          )}

          <form onSubmit={handleSaveProfile} className="space-y-4 mt-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  {t.settingsPage.fullNameLabel}
                </label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  {t.settingsPage.emailLabel}
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  {t.settingsPage.mobileLabel}
                </label>
                <input
                  type="text"
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  {t.settingsPage.stateLabel}
                </label>
                <input
                  type="text"
                  value={state}
                  onChange={(e) => setState(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                  {t.settingsPage.districtLabel}
                </label>
                <input
                  type="text"
                  value={district}
                  onChange={(e) => setDistrict(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                className="min-h-[44px] px-6 py-2.5 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white transition-all shadow-md shadow-emerald-950/20"
              >
                {t.settingsPage.saveProfileBtn}
              </button>
            </div>
          </form>
        </div>

        {/* Notifications and Alert Toggles */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="pb-4 border-b border-slate-100 flex items-center gap-2">
            <Bell className="h-5 w-5 text-emerald-800" />
            <div>
              <h2 className="text-base font-bold text-slate-900">{t.settingsPage.notificationsTitle}</h2>
              <p className="text-xs text-slate-500">{t.settingsPage.notificationsSubtitle}</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 mt-2">
            <div className="py-4 space-y-3" data-testid="web-push-settings-section">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-xs font-bold text-slate-800">{t.settingsPage.pushAlertsTitle}</p>
                    {pushStatus && (
                      <span
                        data-testid="web-push-status-badge"
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                          !pushStatus.supported
                            ? 'bg-slate-100 text-slate-700 border-slate-300'
                            : pushStatus.permission === 'denied'
                            ? 'bg-rose-50 text-rose-800 border-rose-200'
                            : pushStatus.backendSubscribed
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : pushStatus.totalSubscriptions > 0
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : 'bg-slate-100 text-slate-700 border-slate-200'
                        }`}
                      >
                        {!pushStatus.supported
                          ? t.settingsPage.pushStatusUnsupported
                          : pushStatus.permission === 'denied'
                          ? t.settingsPage.pushStatusBlocked
                          : pushStatus.backendSubscribed
                          ? t.settingsPage.pushStatusEnabled
                          : pushStatus.totalSubscriptions > 0
                          ? t.settingsPage.pushStatusOtherDevice
                          : t.settingsPage.pushStatusDisabled}
                      </span>
                    )}
                    {pushStatus && pushStatus.totalSubscriptions > 0 && (
                      <span
                        data-testid="web-push-device-count"
                        className="text-[11px] font-semibold text-slate-600 bg-slate-50 px-2 py-0.5 rounded-full border border-slate-200"
                      >
                        {t.settingsPage.pushDevicesCount}: {pushStatus.totalSubscriptions}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500">{t.settingsPage.pushAlertsDesc}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {pushStatus?.backendSubscribed ? (
                    <>
                      <button
                        type="button"
                        data-testid="web-push-test-btn"
                        disabled={pushBusy}
                        onClick={handleSendTestPush}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        {pushBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        <span>{t.settingsPage.pushTestBtn}</span>
                      </button>
                      <button
                        type="button"
                        data-testid="web-push-disable-btn"
                        disabled={pushBusy}
                        onClick={handleDisablePush}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        <BellOff className="h-3.5 w-3.5" />
                        <span>{t.settingsPage.pushDisableBtn}</span>
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      data-testid="web-push-enable-btn"
                      disabled={pushBusy || (pushStatus ? !pushStatus.supported : false)}
                      onClick={handleEnablePush}
                      className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white shadow-sm flex items-center gap-1.5 transition-all disabled:opacity-50"
                    >
                      {pushBusy ? (
                        <>
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          <span>{t.settingsPage.pushSubscribing}</span>
                        </>
                      ) : (
                        <>
                          <BellRing className="h-3.5 w-3.5" />
                          <span>{t.settingsPage.pushEnableBtn}</span>
                        </>
                      )}
                    </button>
                  )}
                </div>
              </div>

              {pushStatus && !pushStatus.supported && (
                <div
                  data-testid="web-push-unsupported-notice"
                  className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2"
                >
                  <AlertTriangle className="h-4 w-4 text-slate-500 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.pushUnsupportedHelp}</span>
                </div>
              )}

              {pushStatus && pushStatus.supported && pushStatus.permission === 'denied' && (
                <div
                  data-testid="web-push-denied-notice"
                  className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 flex items-start gap-2"
                >
                  <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.pushPermissionDeniedHelp}</span>
                </div>
              )}

              {pushStatus && pushStatus.isBrave && !pushStatus.backendSubscribed && !pushFeedback && (
                <div
                  data-testid="web-push-brave-notice"
                  className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-950 flex items-start gap-2"
                >
                  <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.pushBraveHelp}</span>
                </div>
              )}

              {pushFeedback && (
                <div
                  data-testid="web-push-feedback"
                  className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    pushFeedback.type === 'success'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  {pushFeedback.type === 'success' ? (
                    <Check className="h-4 w-4 text-emerald-700 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
                  )}
                  <span>{pushFeedback.text}</span>
                </div>
              )}
            </div>

            <div className="py-4 space-y-3" data-testid="sms-settings-section">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      <MessageSquare className="h-3.5 w-3.5 text-emerald-700" />
                      <span>{t.settingsPage.smsAlertsTitle}</span>
                    </p>
                    {smsPrefs && (
                      <span
                        data-testid="sms-status-badge"
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                          !smsPrefs.has_mobile_number
                            ? 'bg-slate-100 text-slate-700 border-slate-300'
                            : !smsPrefs.mobile_verified
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : smsPrefs.sms_notifications_enabled
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : 'bg-slate-100 text-slate-700 border-slate-200'
                        }`}
                      >
                        {!smsPrefs.has_mobile_number
                          ? t.settingsPage.smsStatusMissingNumber
                          : !smsPrefs.mobile_verified
                          ? t.settingsPage.smsStatusUnverified
                          : smsPrefs.sms_notifications_enabled
                          ? t.settingsPage.smsStatusEnabled
                          : t.settingsPage.smsStatusDisabled}
                      </span>
                    )}
                    {smsPrefs?.masked_mobile_number && (
                      <span
                        data-testid="sms-masked-number"
                        className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-slate-700 bg-slate-50 px-2 py-0.5 rounded-full border border-slate-200"
                      >
                        <Smartphone className="h-3 w-3 text-slate-500" />
                        {t.settingsPage.smsRegisteredNumberLabel}: {smsPrefs.masked_mobile_number}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500">{t.settingsPage.smsAlertsDesc}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {smsPrefs?.has_mobile_number && !smsPrefs.mobile_verified && (
                    <button
                      type="button"
                      data-testid="sms-send-otp-btn"
                      disabled={smsBusy}
                      onClick={handleSendOtp}
                      className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-amber-600 hover:bg-amber-700 text-white shadow-sm flex items-center gap-1.5 transition-all disabled:opacity-50"
                    >
                      {smsBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <MessageSquare className="h-3.5 w-3.5" />}
                      <span>{otpPending ? t.settingsPage.smsResendOtpBtn : t.settingsPage.smsVerifyNumberBtn}</span>
                    </button>
                  )}

                  {smsPrefs?.mobile_verified && !smsPrefs.sms_notifications_enabled && (
                    <button
                      type="button"
                      data-testid="sms-enable-btn"
                      disabled={smsBusy}
                      onClick={() => handleToggleSmsAlerts(true)}
                      className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white shadow-sm flex items-center gap-1.5 transition-all disabled:opacity-50"
                    >
                      {smsBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                      <span>{t.settingsPage.smsEnableBtn}</span>
                    </button>
                  )}

                  {smsPrefs?.mobile_verified && smsPrefs.sms_notifications_enabled && (
                    <>
                      <button
                        type="button"
                        data-testid="sms-test-btn"
                        disabled={smsBusy}
                        onClick={handleSendTestSms}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        {smsBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        <span>{t.settingsPage.smsTestBtn}</span>
                      </button>
                      <button
                        type="button"
                        data-testid="sms-disable-btn"
                        disabled={smsBusy}
                        onClick={() => handleToggleSmsAlerts(false)}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        <span>{t.settingsPage.smsDisableBtn}</span>
                      </button>
                    </>
                  )}
                </div>
              </div>

              {smsPrefs && !smsPrefs.has_mobile_number && (
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 text-slate-500 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.smsMissingNumberNotice}</span>
                </div>
              )}

              {smsPrefs && smsPrefs.has_mobile_number && !smsPrefs.mobile_verified && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-950 flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.smsUnverifiedNotice}</span>
                </div>
              )}

              {smsPrefs && (!smsPrefs.twilio_sms_configured || !smsPrefs.twilio_verify_configured) && (
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 text-slate-500 shrink-0 mt-0.5" />
                  <span>{t.settingsPage.smsConfigMissingNotice}</span>
                </div>
              )}

              {otpPending && smsPrefs && !smsPrefs.mobile_verified && (
                <form
                  onSubmit={handleConfirmOtp}
                  data-testid="sms-otp-form"
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row sm:items-end gap-3"
                >
                  <div className="flex-1">
                    <label className="block text-[11px] font-bold text-slate-700 uppercase mb-1">
                      {t.settingsPage.smsOtpLabel}
                    </label>
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]{4,10}"
                      required
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                      placeholder={t.settingsPage.smsOtpPlaceholder}
                      className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm font-mono focus:outline-hidden focus:border-emerald-600"
                    />
                  </div>
                  <button
                    type="submit"
                    data-testid="sms-confirm-otp-btn"
                    disabled={smsBusy || otpCode.trim().length < 4}
                    className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white disabled:opacity-50"
                  >
                    {smsBusy ? t.settingsPage.smsVerifyingOtp : t.settingsPage.smsConfirmOtpBtn}
                  </button>
                </form>
              )}

              {smsFeedback && (
                <div
                  data-testid="sms-feedback"
                  className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    smsFeedback.type === 'success'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  {smsFeedback.type === 'success' ? (
                    <Check className="h-4 w-4 text-emerald-700 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
                  )}
                  <span>{smsFeedback.text}</span>
                </div>
              )}

              {smsDeliveries.length > 0 && (
                <div className="pt-2 space-y-1.5" data-testid="sms-deliveries-list">
                  <p className="text-[11px] font-bold text-slate-600 uppercase">
                    {t.settingsPage.smsDeliveriesTitle}
                  </p>
                  <div className="space-y-1">
                    {smsDeliveries.slice(0, 3).map((d) => (
                      <div
                        key={d.id}
                        className="flex flex-wrap items-center justify-between gap-2 text-[11px] bg-slate-50 border border-slate-200/80 rounded-lg px-2.5 py-1.5"
                      >
                        <span className="font-medium text-slate-800 truncate">{d.title}</span>
                        <span
                          className={`font-bold uppercase px-2 py-0.5 rounded-full border ${
                            d.status === 'delivered'
                              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              : d.status === 'accepted'
                              ? 'bg-blue-50 text-blue-800 border-blue-200'
                              : d.status === 'failed' || d.status === 'undelivered'
                              ? 'bg-rose-50 text-rose-800 border-rose-200'
                              : 'bg-slate-100 text-slate-700 border-slate-200'
                          }`}
                        >
                          {d.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Resend Email Notification Section */}
            <div className="py-4 space-y-3" data-testid="email-settings-section">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      <Mail className="h-3.5 w-3.5 text-emerald-700" />
                      <span>{t.settingsPage.emailAlertsTitle}</span>
                    </p>
                    {emailPrefs && (
                      <span
                        data-testid="email-status-badge"
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                          !emailPrefs.resend_configured
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : emailPrefs.email_notifications_enabled
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : 'bg-slate-100 text-slate-700 border-slate-200'
                        }`}
                      >
                        {!emailPrefs.resend_configured
                          ? t.settingsPage.emailStatusNotConfigured
                          : emailPrefs.email_notifications_enabled
                          ? t.settingsPage.emailStatusEnabled
                          : t.settingsPage.emailStatusDisabled}
                      </span>
                    )}
                    {emailPrefs?.email_address && (
                      <span
                        data-testid="email-registered-address"
                        className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-slate-700 bg-slate-50 px-2 py-0.5 rounded-full border border-slate-200"
                      >
                        {t.settingsPage.emailRegisteredLabel}: {emailPrefs.email_address}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500">{t.settingsPage.emailAlertsDesc}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {emailPrefs?.email_notifications_enabled ? (
                    <>
                      <button
                        type="button"
                        data-testid="email-test-btn"
                        disabled={emailBusy || !emailPrefs.resend_configured}
                        onClick={handleSendTestEmail}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        {emailBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        <span>{t.settingsPage.emailTestBtn}</span>
                      </button>
                      <button
                        type="button"
                        data-testid="email-disable-btn"
                        disabled={emailBusy}
                        onClick={() => handleToggleEmailAlerts(false)}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        <span>{t.settingsPage.emailDisableBtn}</span>
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      data-testid="email-enable-btn"
                      disabled={emailBusy || (emailPrefs ? !emailPrefs.has_email : false)}
                      onClick={() => handleToggleEmailAlerts(true)}
                      className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white shadow-sm flex items-center gap-1.5 transition-all disabled:opacity-50"
                    >
                      {emailBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                      <span>{t.settingsPage.emailEnableBtn}</span>
                    </button>
                  )}
                </div>
              </div>

              {emailPrefs && !emailPrefs.resend_configured && (
                <div
                  data-testid="email-unconfigured-notice"
                  className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-950 flex items-start gap-2"
                >
                  <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                  <span>{emailPrefs.configuration_issue || t.settingsPage.emailConfigMissingNotice}</span>
                </div>
              )}

              {emailFeedback && (
                <div
                  data-testid="email-feedback"
                  className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    emailFeedback.type === 'success'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  {emailFeedback.type === 'success' ? (
                    <Check className="h-4 w-4 text-emerald-700 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
                  )}
                  <span>{emailFeedback.text}</span>
                </div>
              )}

              {emailDeliveries.length > 0 && (
                <div className="pt-2 space-y-1.5" data-testid="email-deliveries-list">
                  <p className="text-[11px] font-bold text-slate-600 uppercase">
                    {t.settingsPage.emailDeliveriesTitle}
                  </p>
                  <div className="space-y-1">
                    {emailDeliveries.slice(0, 3).map((d) => (
                      <div
                        key={d.id}
                        className="flex flex-wrap items-center justify-between gap-2 text-[11px] bg-slate-50 border border-slate-200/80 rounded-lg px-2.5 py-1.5"
                      >
                        <span className="font-medium text-slate-800 truncate">
                          {d.title} ({t.settingsPage.emailAttemptsLabel}: {d.attempt_count})
                        </span>
                        <span
                          className={`font-bold uppercase px-2 py-0.5 rounded-full border ${
                            d.status === 'sent' || d.status === 'delivered'
                              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              : d.status === 'failed'
                              ? 'bg-rose-50 text-rose-800 border-rose-200'
                              : 'bg-slate-100 text-slate-700 border-slate-200'
                          }`}
                        >
                          {d.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Stage 16: Telegram Bot Notification Settings */}
            <div className="py-4 space-y-3" data-testid="telegram-settings-section">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      <Send className="h-3.5 w-3.5 text-sky-700" />
                      <span>{t.settingsPage.tgTitle}</span>
                    </p>
                    {tgPrefs && (
                      <span
                        data-testid="telegram-status-badge"
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                          !tgPrefs.bot_configured
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : tgPrefs.linked && tgPrefs.last_delivery_status === 'failed'
                            ? 'bg-rose-50 text-rose-800 border-rose-200'
                            : tgPrefs.linked
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : tgPrefs.has_expired_pending_link
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : 'bg-slate-100 text-slate-700 border-slate-200'
                        }`}
                      >
                        {!tgPrefs.bot_configured
                          ? t.settingsPage.tgStatusBotUnavailable
                          : tgPrefs.linked && tgPrefs.last_delivery_status === 'failed'
                          ? t.settingsPage.tgStatusDeliveryFailed
                          : tgPrefs.linked
                          ? t.settingsPage.tgStatusConnected
                          : tgPrefs.has_expired_pending_link
                          ? t.settingsPage.tgStatusExpired
                          : t.settingsPage.tgStatusDisconnected}
                      </span>
                    )}
                    {tgPrefs?.linked && tgPrefs.masked_chat_id && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-slate-700 bg-slate-50 px-2 py-0.5 rounded-full border border-slate-200">
                        {tgPrefs.linked_username ? `@${tgPrefs.linked_username} • ` : ''}
                        {tgPrefs.masked_chat_id}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500">{t.settingsPage.tgDesc}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {tgPrefs?.linked ? (
                    <>
                      <button
                        type="button"
                        data-testid="telegram-test-btn"
                        disabled={tgBusy || !tgPrefs.bot_configured}
                        onClick={handleSendTestTelegram}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-sky-50 hover:bg-sky-100 text-sky-900 border border-sky-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        {tgBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                        <span>{t.settingsPage.tgTestBtn}</span>
                      </button>
                      <button
                        type="button"
                        data-testid="telegram-disconnect-btn"
                        disabled={tgBusy}
                        onClick={handleDisconnectTelegram}
                        className="min-h-[40px] px-3.5 py-2 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
                      >
                        <span>{t.settingsPage.tgDisconnectBtn}</span>
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      data-testid="telegram-connect-btn"
                      disabled={tgBusy}
                      onClick={handleConnectTelegram}
                      className="min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 text-white shadow-sm flex items-center gap-1.5 transition-all disabled:opacity-50"
                    >
                      {tgBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                      <span>{t.settingsPage.tgConnectBtn}</span>
                    </button>
                  )}
                </div>
              </div>

              {tgPrefs && !tgPrefs.bot_configured && (
                <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-950 flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                  <span>{tgPrefs.configuration_issue || t.settingsPage.tgBotUnconfiguredNotice}</span>
                </div>
              )}

              {tgConnectLink && !tgPrefs?.linked && (
                <div className="p-3 rounded-xl bg-sky-50 border border-sky-200 text-xs text-sky-950 flex flex-wrap items-center justify-between gap-2">
                  <span>{t.settingsPage.tgConnectCreatedMsg}</span>
                  <a
                    href={tgConnectLink}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-3 py-1.5 rounded-lg bg-sky-700 hover:bg-sky-800 text-white font-bold text-xs"
                  >
                    {t.settingsPage.tgOpenBotLinkBtn}
                  </a>
                </div>
              )}

              {tgPrefs?.linked && (
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                  <label className="inline-flex items-center gap-2 text-xs font-bold text-slate-800 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={tgPrefs.telegram_notifications_enabled}
                      disabled={tgBusy}
                      onChange={(e) => handleToggleTelegram(e.target.checked)}
                      className="h-4 w-4 accent-sky-700 rounded"
                    />
                    <span>{t.settingsPage.tgEnableLabel}</span>
                  </label>

                  <div className="space-y-2">
                    <p className="text-[11px] font-bold text-slate-600 uppercase">
                      {t.settingsPage.tgCategoriesTitle}
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
                      {[
                        ['critical_moisture', t.settingsPage.tgCatCriticalMoisture],
                        ['drought_warning', t.settingsPage.tgCatDroughtWarning],
                        ['irrigation_recommendations', t.settingsPage.tgCatIrrigationRecs],
                        ['upcoming_schedules', t.settingsPage.tgCatUpcomingSchedules],
                        ['rain_postponements', t.settingsPage.tgCatRainPostponements],
                        ['valve_execution', t.settingsPage.tgCatValveExecution],
                        ['valve_failures_estop', t.settingsPage.tgCatValveFailures],
                        ['sensor_offline', t.settingsPage.tgCatSensorOffline],
                        ['system_alerts', t.settingsPage.tgCatSystemAlerts],
                      ].map(([key, label]) => (
                        <label key={key} className="inline-flex items-center gap-2 text-slate-700 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={tgCatDraft[key] !== false}
                            onChange={(e) =>
                              setTgCatDraft((prev) => ({ ...prev, [key]: e.target.checked }))
                            }
                            className="h-3.5 w-3.5 accent-sky-700 rounded"
                          />
                          <span>{label}</span>
                        </label>
                      ))}
                    </div>
                    <button
                      type="button"
                      disabled={tgBusy}
                      onClick={handleSaveTelegramCategories}
                      className="px-3 py-1.5 rounded-lg bg-sky-100 hover:bg-sky-200 text-sky-900 border border-sky-300 text-xs font-bold"
                    >
                      {t.settingsPage.tgSaveCategoriesBtn}
                    </button>
                  </div>
                </div>
              )}

              {tgFeedback && (
                <div
                  data-testid="telegram-feedback"
                  className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    tgFeedback.type === 'success'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  {tgFeedback.type === 'success' ? (
                    <Check className="h-4 w-4 text-emerald-700 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
                  )}
                  <span>{tgFeedback.text}</span>
                </div>
              )}

              {tgDeliveries.length > 0 && (
                <div className="pt-1 space-y-1.5" data-testid="telegram-deliveries-list">
                  <p className="text-[11px] font-bold text-slate-600 uppercase">
                    {t.settingsPage.tgDeliveriesTitle}
                  </p>
                  <div className="space-y-1">
                    {tgDeliveries.slice(0, 4).map((d) => (
                      <div
                        key={d.id}
                        className="flex flex-wrap items-center justify-between gap-2 text-[11px] bg-slate-50 border border-slate-200/80 rounded-lg px-2.5 py-1.5"
                      >
                        <span className="font-medium text-slate-800 truncate">
                          {d.title} ({t.settingsPage.emailAttemptsLabel}: {d.attempt_count})
                        </span>
                        <span
                          className={`font-bold uppercase px-2 py-0.5 rounded-full border ${
                            d.status === 'sent'
                              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              : 'bg-rose-50 text-rose-800 border-rose-200'
                          }`}
                        >
                          {d.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="bg-emerald-50/70 rounded-2xl p-4 border border-emerald-200 flex items-start gap-3 text-xs text-emerald-950">
          <ShieldCheck className="h-5 w-5 text-emerald-700 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">{t.settingsPage.securityTitle}</p>
            <p className="text-[11px] text-emerald-900/90 mt-0.5">{t.settingsPage.securityDesc}</p>
          </div>
        </div>
      </div>
    </DashboardShell>
  );
}

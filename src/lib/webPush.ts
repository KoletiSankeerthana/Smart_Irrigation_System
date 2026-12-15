import { apiService } from '@/lib/apiService';

export type BrowserPushPermission = NotificationPermission | 'unsupported';

export type WebPushErrorCode =
  | 'UNSUPPORTED'
  | 'INSECURE_CONTEXT'
  | 'PERMISSION_DENIED'
  | 'PERMISSION_DISMISSED'
  | 'VAPID_UNAVAILABLE'
  | 'VAPID_INVALID_FORMAT'
  | 'SW_REGISTRATION_FAILED'
  | 'BRAVE_PUSH_DISABLED'
  | 'PUSH_SERVICE_ERROR'
  | 'INVALID_SUBSCRIPTION_KEYS'
  | 'BACKEND_PERSIST_FAILED';

export class WebPushStepError extends Error {
  code: WebPushErrorCode;
  step: string;
  rawDetail?: string;

  constructor(code: WebPushErrorCode, step: string, message: string, rawDetail?: string) {
    super(message);
    this.name = 'WebPushStepError';
    this.code = code;
    this.step = step;
    this.rawDetail = rawDetail;
  }
}

export interface WebPushStatus {
  supported: boolean;
  isSecureContext: boolean;
  permission: BrowserPushPermission;
  swRegistered: boolean;
  swControlling: boolean;
  browserSubscribed: boolean;
  backendSubscribed: boolean;
  currentEndpoint: string | null;
  vapidConfigured: boolean;
  totalSubscriptions: number;
  isBrave: boolean;
}

export function isWebPushSupported(): boolean {
  if (typeof window === 'undefined' || typeof navigator === 'undefined') return false;
  return (
    'Notification' in window &&
    'serviceWorker' in navigator &&
    'PushManager' in window
  );
}

export async function detectBraveBrowser(): Promise<boolean> {
  if (typeof navigator === 'undefined') return false;
  try {
    const braveObj = (navigator as any).brave;
    if (braveObj && typeof braveObj.isBrave === 'function') {
      return Boolean(await braveObj.isBrave());
    }
  } catch {
    // Ignore detection errors
  }
  return false;
}

export function getBrowserPermission(): BrowserPushPermission {
  if (!isWebPushSupported()) return 'unsupported';
  return Notification.permission;
}

export function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const cleaned = base64String.trim();
  const padding = '='.repeat((4 - (cleaned.length % 4)) % 4);
  const base64 = (cleaned + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

function uint8ArraysEqual(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

async function ensureServiceWorkerRegistration(): Promise<ServiceWorkerRegistration> {
  let reg = await navigator.serviceWorker.getRegistration('/');
  if (!reg) {
    reg = await navigator.serviceWorker.register('/sw.js', { scope: '/' });
  }
  const readyReg = await navigator.serviceWorker.ready;
  if (!readyReg.active) {
    throw new WebPushStepError(
      'SW_REGISTRATION_FAILED',
      'service_worker',
      'Service worker /sw.js registered but has not reached the active state.'
    );
  }
  return readyReg;
}

function getDeviceLabel(isBrave: boolean): string {
  if (typeof navigator === 'undefined') return 'Web Browser';
  if (isBrave) return 'Brave Browser';
  const ua = navigator.userAgent || '';
  if (/Android/i.test(ua)) return 'Android Chrome / PWA';
  if (/iPhone|iPad|iPod/i.test(ua)) return 'iOS Safari / PWA';
  if (/Edg/i.test(ua)) return 'Microsoft Edge';
  if (/Chrome/i.test(ua)) return 'Chrome Browser';
  if (/Firefox/i.test(ua)) return 'Firefox Browser';
  return 'Web Browser';
}

export async function inspectWebPushStatus(): Promise<WebPushStatus> {
  const supported = isWebPushSupported();
  const secure = typeof window !== 'undefined' ? Boolean(window.isSecureContext) : false;
  const permission = getBrowserPermission();
  const isBrave = await detectBraveBrowser();

  let backendList: { total: number; vapid_configured: boolean; subscriptions: Array<{ endpoint: string }> } = {
    total: 0,
    vapid_configured: false,
    subscriptions: [],
  };

  try {
    backendList = await apiService.notifications.getPushSubscriptions();
  } catch {
    // Ignore transient network failures when inspecting status
  }

  if (!supported) {
    return {
      supported: false,
      isSecureContext: secure,
      permission: 'unsupported',
      swRegistered: false,
      swControlling: false,
      browserSubscribed: false,
      backendSubscribed: backendList.total > 0,
      currentEndpoint: null,
      vapidConfigured: backendList.vapid_configured,
      totalSubscriptions: backendList.total,
      isBrave,
    };
  }

  let swRegistered = false;
  let swControlling = Boolean(navigator.serviceWorker.controller);
  let browserSub: PushSubscription | null = null;
  try {
    const reg = await ensureServiceWorkerRegistration();
    swRegistered = Boolean(reg?.active);
    swControlling = Boolean(navigator.serviceWorker.controller);
    browserSub = await reg.pushManager.getSubscription();
  } catch {
    swRegistered = false;
  }

  const endpoint = browserSub?.endpoint || null;
  const backendMatchesBrowser = Boolean(
    endpoint && backendList.subscriptions.some((s) => s.endpoint === endpoint)
  );

  return {
    supported: true,
    isSecureContext: secure,
    permission,
    swRegistered,
    swControlling,
    browserSubscribed: Boolean(browserSub),
    backendSubscribed: backendMatchesBrowser,
    currentEndpoint: endpoint,
    vapidConfigured: backendList.vapid_configured,
    totalSubscriptions: backendList.total,
    isBrave,
  };
}

/**
 * Requests browser Notification permission (must only be called directly from a user click/toggle),
 * validates SW & VAPID key bytes, subscribes via PushManager, and persists to PostgreSQL.
 */
export async function enableWebPushNotifications(): Promise<WebPushStatus> {
  if (!isWebPushSupported()) {
    throw new WebPushStepError(
      'UNSUPPORTED',
      'capability_check',
      'This browser does not support Web Push notifications (Notification / ServiceWorker / PushManager).'
    );
  }
  if (typeof window !== 'undefined' && !window.isSecureContext) {
    throw new WebPushStepError(
      'INSECURE_CONTEXT',
      'secure_context',
      'Web Push requires a secure origin (https:// or http://localhost).'
    );
  }

  const isBrave = await detectBraveBrowser();

  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    if (permission === 'denied') {
      throw new WebPushStepError(
        'PERMISSION_DENIED',
        'permission_request',
        'Browser notification permission was denied. Enable notifications in site settings and retry.'
      );
    }
    throw new WebPushStepError(
      'PERMISSION_DISMISSED',
      'permission_request',
      'Notification permission prompt was dismissed.'
    );
  }

  let vapid: { configured: boolean; public_key: string };
  try {
    vapid = await apiService.notifications.getVapidPublicKey();
  } catch (err: any) {
    throw new WebPushStepError(
      'VAPID_UNAVAILABLE',
      'vapid_fetch',
      err?.message || 'Unable to fetch server VAPID public key.'
    );
  }

  if (!vapid.configured || !vapid.public_key) {
    throw new WebPushStepError(
      'VAPID_UNAVAILABLE',
      'vapid_fetch',
      'Server VAPID keys are not configured.'
    );
  }

  const keyBytes = urlBase64ToUint8Array(vapid.public_key);
  if (keyBytes.length !== 65 || keyBytes[0] !== 0x04) {
    throw new WebPushStepError(
      'VAPID_INVALID_FORMAT',
      'vapid_decode',
      'Server VAPID public key is not a valid 65-byte uncompressed EC P-256 key.'
    );
  }
  const applicationServerKey = keyBytes.buffer.slice(
    keyBytes.byteOffset,
    keyBytes.byteOffset + keyBytes.byteLength
  ) as ArrayBuffer;

  const reg = await ensureServiceWorkerRegistration();
  let sub = await reg.pushManager.getSubscription();

  // If browser holds an existing subscription bound to an older VAPID key, rotate it cleanly
  if (sub && sub.options?.applicationServerKey) {
    const existingKey = new Uint8Array(sub.options.applicationServerKey);
    if (!uint8ArraysEqual(existingKey, keyBytes)) {
      await sub.unsubscribe().catch(() => null);
      sub = null;
    }
  }

  if (!sub) {
    try {
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey,
      });
    } catch (subErr: any) {
      const rawMsg = subErr?.message ? String(subErr.message) : String(subErr || 'PushManager.subscribe failed');
      const isPushServiceFailure =
        subErr?.name === 'AbortError' ||
        /push service error|registration failed/i.test(rawMsg);

      if (isPushServiceFailure && isBrave) {
        throw new WebPushStepError(
          'BRAVE_PUSH_DISABLED',
          'push_subscribe',
          `PushManager.subscribe() failed (${rawMsg}). In Brave Browser, enable "Use Google services for push messaging" under brave://settings/privacy, relaunch Brave, and try again.`,
          rawMsg
        );
      }

      if (isPushServiceFailure) {
        throw new WebPushStepError(
          'PUSH_SERVICE_ERROR',
          'push_subscribe',
          `PushManager.subscribe() failed (${rawMsg}). Ensure browser push messaging / background FCM connectivity is enabled and retry.`,
          rawMsg
        );
      }

      throw new WebPushStepError('PUSH_SERVICE_ERROR', 'push_subscribe', rawMsg, rawMsg);
    }
  }

  const subJson = sub.toJSON();
  if (!subJson.endpoint || !subJson.keys?.p256dh || !subJson.keys?.auth) {
    throw new WebPushStepError(
      'INVALID_SUBSCRIPTION_KEYS',
      'extract_keys',
      'Browser did not return valid Web Push endpoint or p256dh/auth encryption keys.'
    );
  }

  try {
    await apiService.notifications.subscribePush({
      endpoint: subJson.endpoint,
      keys: {
        p256dh: subJson.keys.p256dh,
        auth: subJson.keys.auth,
      },
      expirationTime: typeof subJson.expirationTime === 'number' ? subJson.expirationTime : null,
      user_agent: typeof navigator !== 'undefined' ? navigator.userAgent.slice(0, 255) : undefined,
      device_label: getDeviceLabel(isBrave),
    });
  } catch (err: any) {
    throw new WebPushStepError(
      'BACKEND_PERSIST_FAILED',
      'backend_subscribe',
      err?.message || 'Failed to save Web Push subscription to PostgreSQL.'
    );
  }

  return await inspectWebPushStatus();
}

export async function disableWebPushNotifications(): Promise<WebPushStatus> {
  let endpointToDelete: string | null = null;

  if (isWebPushSupported()) {
    try {
      const reg = await ensureServiceWorkerRegistration();
      const sub = await reg.pushManager.getSubscription();
      if (sub) {
        endpointToDelete = sub.endpoint;
        await sub.unsubscribe();
      }
    } catch {
      // Continue backend cleanup even if browser unsubscribe fails
    }
  }

  if (endpointToDelete) {
    try {
      await apiService.notifications.unsubscribePush(endpointToDelete);
    } catch {
      // Fallback: ignore 404 if already removed
    }
  } else {
    const list = await apiService.notifications.getPushSubscriptions().catch(() => null);
    if (list?.subscriptions?.length) {
      for (const s of list.subscriptions) {
        await apiService.notifications.deleteSubscription(s.id).catch(() => null);
      }
    }
  }

  return await inspectWebPushStatus();
}

/**
 * KrishiJal AI - API Service Layer
 * 
 * Production integration with Python FastAPI backend at NEXT_PUBLIC_API_BASE_URL (http://localhost:8000)
 * - PostgreSQL relational storage
 * - JWT Farmer Authentication & Isolation
 * - Pretrained Edge LLM (Ollama llama3.2:3b) & Agronomic Telemetry RAG
 * - IoT Sensor Data Ingestion & Analytics
 */

import {
  Field,
  IrrigationSchedule,
  AlertNotification,
  FarmerUser,
  LanguageCode,
  AIChatMessage,
  AIHealthStatus,
  ValveControlOverview,
  ValveCommand,
} from '../types';
import {
  INITIAL_FIELDS,
  INITIAL_SCHEDULES,
  INITIAL_ALERTS,
  INITIAL_USER
} from './mockData';

const _RAW_PUBLIC_API = process.env.NEXT_PUBLIC_API_BASE_URL;
const USE_SAME_ORIGIN_PROXY = _RAW_PUBLIC_API !== undefined && _RAW_PUBLIC_API.trim() === '';
const BASE_URL = (_RAW_PUBLIC_API === undefined ? 'http://localhost:8000' : _RAW_PUBLIC_API)
  .replace(/\/api\/v1\/?$/, '')
  .replace(/\/+$/, '');

function _backendUnreachableMessage(): string {
  if (process.env.NODE_ENV === 'production') {
    return 'KrishiJal backend API is temporarily unavailable. Please try again shortly.';
  }
  const target = USE_SAME_ORIGIN_PROXY ? '/backend-api proxy' : BASE_URL;
  return `Unable to reach FastAPI backend (${target}). Start the backend server with: npm run backend.`;
}

function getStoredToken(): string | null {
  if (typeof window === 'undefined') return null;
  return (
    localStorage.getItem('krishijal_auth_token') ||
    sessionStorage.getItem('krishijal_auth_token') ||
    localStorage.getItem('krishijal_token') ||
    sessionStorage.getItem('krishijal_token')
  );
}

function mapBackendScheduleItem(s: any, fallbackGeneratedAt?: string): IrrigationSchedule {
  const recVol = s.recommended_volume_liters ?? s.volume_liters ?? null;
  const estVol = s.estimated_requirement_liters ?? null;
  const mlVol = s.ml_predicted_volume_liters ?? null;
  const actVol = s.actual_recorded_water_liters ?? s.actual_recorded_water_7d_liters ?? null;
  const rawStatus = s.status;
  const derivedStatus =
    s.valve_active || s.action === 'VALVE_RUNNING'
      ? 'in_progress'
      : rawStatus && ['scheduled', 'completed', 'postponed', 'cancelled', 'not_required', 'insufficient_data', 'stale_sensor'].includes(rawStatus)
      ? rawStatus
      : s.action === 'SCHEDULED_TODAY'
      ? 'scheduled'
      : s.action === 'POSTPONED_RAIN_EXPECTED'
      ? 'postponed'
      : s.insufficient_data || s.action === 'INSUFFICIENT_DATA'
      ? 'insufficient_data'
      : s.is_stale_sensor || s.reading_is_stale || s.action === 'VERIFY_STALE_SENSOR'
      ? 'stale_sensor'
      : 'not_required';

  return {
    id: s.schedule_id || s.id || `sched-${s.field_id}`,
    scheduleId: s.schedule_id,
    fieldId: s.field_id,
    fieldName: s.field_name,
    cropType: s.crop_type || 'Unknown',
    growthStage: s.growth_stage,
    areaAcres: s.area_acres ?? null,
    currentSoilMoisture: s.current_soil_moisture ?? null,
    thresholdMin: s.threshold_min ?? s.min_threshold_pct ?? null,
    thresholdMax: s.threshold_max ?? s.max_threshold_pct ?? null,
    irrigationRequired: Boolean(s.irrigation_required),
    action: s.action,
    statusIndicator: s.status_indicator,
    urgency: s.urgency,
    recommendedDate: s.scheduled_date || s.recommended_date,
    recommendedTime: s.time_slot,
    recommendedStartTime: s.recommended_start_time,
    durationMinutes: s.duration_minutes || 0,
    recommendedWaterLiters: Math.round(recVol || 0),
    recommendedVolumeLiters: recVol !== null && recVol !== undefined ? Math.round(recVol) : null,
    estimatedRequirementLiters: estVol !== null && estVol !== undefined ? Math.round(estVol) : null,
    mlPredictedVolumeLiters: mlVol !== null && mlVol !== undefined ? Math.round(mlVol) : null,
    actualRecordedWaterLiters: actVol !== null && actVol !== undefined ? Math.round(actVol) : null,
    status: derivedStatus,
    isAiRecommendation: Boolean(s.model_name || s.model_used),
    aiConfidencePercentage:
      typeof s.ml_confidence_pct === 'number'
        ? Math.round(s.ml_confidence_pct * 10) / 10
        : typeof s.confidence_pct === 'number'
        ? Math.round(s.confidence_pct * 10) / 10
        : null,
    justification: s.explanation || s.reasoning || '',
    explanationsI18n: s.explanations_i18n || undefined,
    valveZone: s.irrigation_method || 'Precision Drip',
    weatherConsideration: s.weather_summary || s.weather_consideration,
    weatherAvailable: Boolean(s.weather_available ?? s.has_weather_data),
    expectedPrecipitationMm: s.expected_precipitation_mm ?? null,
    rainProbabilityPct: s.rain_probability_pct ?? s.rainfall_probability_pct ?? null,
    etcMm: s.etc_mm ?? null,
    decisionSource: s.decision_source || s.volume_source,
    modelUsed: s.model_name || s.model_used,
    modelVersion: s.model_version ?? null,
    predictionTimestamp: s.prediction_timestamp ?? null,
    generatedAt: s.updated_at || s.generated_at || fallbackGeneratedAt,
    inputFreshness: s.input_freshness,
    isStaleSensor: Boolean(s.is_stale_sensor ?? s.reading_is_stale),
    isSimulatedSensor: s.is_simulated_sensor ?? s.reading_is_simulated ?? null,
    insufficientData: Boolean(s.insufficient_data),
    fallbackReason: s.fallback_reason ?? null,
    flowRateLitersPerMin: s.flow_rate_liters_per_min,
    weatherDeferral: Boolean(s.weather_deferral),
    overwateringPrevented: Boolean(s.overwatering_prevented),
    duplicatePrevented: Boolean(s.duplicate_prevented),
    valveActive: Boolean(s.valve_active),
    waterConservedLiters: Math.round(s.water_conserved_liters || 0),
    completedAt: s.completed_at ?? null,
    postponedUntil: s.postponed_until ?? null,
    cancelledAt: s.cancelled_at ?? null,
    statusReason: s.status_reason ?? null,
  };
}

async function fetchBackendWithRetry(apiPath: string, init?: RequestInit): Promise<Response> {
  const candidates: string[] = [];
  if (!USE_SAME_ORIGIN_PROXY && BASE_URL) {
    candidates.push(`${BASE_URL}${apiPath}`);
    if (BASE_URL.includes('localhost')) {
      candidates.push(`${BASE_URL.replace('localhost', '127.0.0.1')}${apiPath}`);
    }
  }
  if (typeof window !== 'undefined' && apiPath.startsWith('/api/')) {
    candidates.push(`/backend-api${apiPath.slice(4)}`);
  } else if (USE_SAME_ORIGIN_PROXY) {
    const internalBase = (process.env.BACKEND_INTERNAL_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
    candidates.push(`${internalBase}${apiPath}`);
  }

  let lastErr: any = null;
  let lastResponse: Response | null = null;
  const isOffline = typeof navigator !== 'undefined' && navigator.onLine === false;

  for (let i = 0; i < candidates.length; i++) {
    try {
      const res = await fetch(candidates[i], init);
      const ctype = res.headers.get('content-type') || '';
      const isProxyConnFailure = res.status >= 500 && !ctype.includes('application/json');
      if ((res.status === 502 || res.status === 503 || res.status === 504 || isProxyConnFailure) && !isOffline && i < candidates.length - 1) {
        lastResponse = res;
        continue;
      }
      if (
        res.status === 401 &&
        typeof window !== 'undefined' &&
        !apiPath.startsWith('/api/auth/login') &&
        !apiPath.startsWith('/api/auth/register')
      ) {
        window.dispatchEvent(new CustomEvent('krishijal_auth_expired'));
      }
      return res;
    } catch (err: any) {
      lastErr = err;
      if (i < candidates.length - 1) {
        await new Promise((r) => setTimeout(r, 150));
      }
    }
  }
  if (lastResponse) {
    return lastResponse;
  }
  if (isOffline) {
    throw new Error('Offline: live soil moisture, weather forecasts, and ML irrigation predictions require an active internet connection.');
  }
  throw new Error(
    lastErr?.message === 'Failed to fetch'
      ? _backendUnreachableMessage()
      : lastErr?.message || 'Unable to reach FastAPI backend server.'
  );
}

export const apiService = {
  // Authentication Endpoints
  auth: {
    async login(identifier: string, pass: string): Promise<{ user: FarmerUser; token: string }> {
      try {
        const response = await fetchBackendWithRetry('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ identifier: identifier.trim(), password: pass }),
        });

        if (response.ok) {
          const data = await response.json();
          const mappedUser: FarmerUser = {
            id: data.farmer.farmer_id,
            fullName: data.farmer.farmer_name,
            email: data.farmer.email,
            mobile: data.farmer.mobile_number,
            state: data.farmer.state || 'Karnataka',
            district: data.farmer.district || 'Dharwad',
            preferredLanguage: (data.farmer.preferred_language as LanguageCode) || 'en',
            createdAt: data.farmer.created_at,
          };
          return { user: mappedUser, token: data.access_token };
        }

        const contentType = response.headers.get('content-type') || '';
        const errorData = contentType.includes('application/json')
          ? await response.json().catch(() => ({}))
          : {};
        if (response.status >= 500 && !errorData?.detail) {
          throw new Error(_backendUnreachableMessage());
        }
        throw new Error(errorData.detail || 'Invalid email/mobile number or password.');
      } catch (err: any) {
        throw err;
      }
    },

    async register(data: {
      fullName: string;
      email: string;
      mobile: string;
      password: string;
      state?: string;
      district?: string;
      village?: string;
      preferredLanguage?: LanguageCode;
    }): Promise<{ user: FarmerUser; token: string }> {
      try {
        const response = await fetchBackendWithRetry('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            farmer_name: data.fullName.trim(),
            email: data.email.trim(),
            mobile_number: data.mobile.trim(),
            password: data.password,
            confirm_password: data.password,
            state: data.state || 'Karnataka',
            district: data.district || 'Dharwad',
            village: data.village || undefined,
            preferred_language: data.preferredLanguage || 'en',
          }),
        });

        if (response.ok) {
          const resData = await response.json();
          const mappedUser: FarmerUser = {
            id: resData.farmer.farmer_id,
            fullName: resData.farmer.farmer_name,
            email: resData.farmer.email,
            mobile: resData.farmer.mobile_number,
            state: resData.farmer.state || 'Karnataka',
            district: resData.farmer.district || 'Dharwad',
            preferredLanguage: (resData.farmer.preferred_language as LanguageCode) || 'en',
            createdAt: resData.farmer.created_at,
          };
          return { user: mappedUser, token: resData.access_token };
        }

        const contentType = response.headers.get('content-type') || '';
        const errorData = contentType.includes('application/json')
          ? await response.json().catch(() => ({}))
          : {};
        if (response.status >= 500 && !errorData?.detail) {
          throw new Error(_backendUnreachableMessage());
        }
        throw new Error(errorData.detail || 'Registration failed. Please check your details.');
      } catch (err: any) {
        throw err;
      }
    },

    async getMe(token?: string): Promise<FarmerUser | null> {
      const activeToken = token || getStoredToken();
      if (!activeToken || activeToken.startsWith('demo-jwt-token-')) return null;

      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 5000);
        const response = await fetchBackendWithRetry('/api/auth/me', {
          headers: {
            'Authorization': `Bearer ${activeToken}`,
          },
          signal: controller.signal,
        });
        clearTimeout(timeoutId);
        if (response.status === 401) {
          if (typeof window !== 'undefined') {
            window.dispatchEvent(new CustomEvent('krishijal_auth_expired'));
          }
          return null;
        }
        if (response.ok) {
          const data = await response.json();
          return {
            id: data.farmer_id,
            fullName: data.farmer_name,
            email: data.email,
            mobile: data.mobile_number,
            state: data.state || 'Karnataka',
            district: data.district || 'Dharwad',
            preferredLanguage: (data.preferred_language as LanguageCode) || 'en',
            createdAt: data.created_at,
          };
        }
      } catch (e) {
        console.warn('Error fetching /api/auth/me:', e);
      }
      return null;
    },

    async logout(): Promise<void> {
      try {
        await fetchBackendWithRetry('/api/auth/logout', { method: 'POST' });
      } catch { }
    },

    async updateLanguage(lang: LanguageCode, token?: string): Promise<FarmerUser | null> {
      const activeToken = token || getStoredToken();
      if (!activeToken || activeToken.startsWith('demo-jwt-token-')) return null;

      try {
        const res = await fetchBackendWithRetry('/api/auth/language', {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${activeToken}`,
          },
          body: JSON.stringify({ preferred_language: lang }),
        });
        if (!res.ok) return null;
        const data = await res.json();
        return {
          id: data.farmer_id,
          fullName: data.farmer_name,
          email: data.email,
          mobile: data.mobile_number,
          state: data.state || 'Karnataka',
          district: data.district || 'Dharwad',
          preferredLanguage: (data.preferred_language as LanguageCode) || lang,
          createdAt: data.created_at,
        };
      } catch {
        return null;
      }
    },

    async updateProfile(profile: {
      fullName?: string;
      email?: string;
      mobile?: string;
      state?: string;
      district?: string;
    }, token?: string): Promise<FarmerUser> {
      const activeToken = token || getStoredToken();
      if (!activeToken || activeToken.startsWith('demo-jwt-token-')) {
        throw new Error('Authentication required to update profile in PostgreSQL.');
      }
      const res = await fetchBackendWithRetry('/api/auth/profile', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${activeToken}`,
        },
        body: JSON.stringify({
          farmer_name: profile.fullName,
          email: profile.email,
          mobile_number: profile.mobile,
          state: profile.state,
          district: profile.district,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const msg = Array.isArray(data?.detail)
          ? data.detail.map((d: any) => d.msg).join(', ')
          : data?.detail;
        throw new Error(msg || `Failed to update profile (HTTP ${res.status})`);
      }
      return {
        id: data.farmer_id,
        fullName: data.farmer_name,
        email: data.email,
        mobile: data.mobile_number,
        state: data.state || 'Karnataka',
        district: data.district || 'Dharwad',
        preferredLanguage: (data.preferred_language as LanguageCode) || 'en',
        createdAt: data.created_at,
      };
    }
  },

  // AI Assistant Endpoints
  ai: {
    async sendMessage(
      message: string,
      fieldId?: string,
      token?: string,
      sessionId?: string,
      language?: string
    ): Promise<AIChatMessage> {
      const activeToken = token || getStoredToken();
      if (!activeToken) {
        throw new Error('Authentication required. Please log in to use the KrishiJal AI Assistant.');
      }

      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${activeToken}`,
      };

      try {
        const res = await fetch(`${BASE_URL}/api/ai/chat`, {
          method: 'POST',
          headers,
          body: JSON.stringify({
            message,
            field_id: fieldId || undefined,
            session_id: sessionId || undefined,
            language: language || 'auto',
          }),
        });

        if (res.status === 401) {
          throw new Error('Your session expired. Please sign in again to continue.');
        }

        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || `AI backend responded with error ${res.status}: ${res.statusText}`);
        }

        return await res.json();
      } catch (err: any) {
        if (err.message && (err.message.includes('fetch') || err.message.includes('Failed to fetch') || err.message.includes('NetworkError'))) {
          throw new Error(`FastAPI LLM backend is offline or unreachable at ${BASE_URL}. Please ensure the backend server is running on port 8000.`);
        }
        throw err;
      }
    },

    async synthesizeSpeech(text: string, language: string = 'en', token?: string): Promise<Blob> {
      const activeToken = token || getStoredToken();
      if (!activeToken) {
        throw new Error('Authentication required for voice synthesis.');
      }
      const res = await fetch(`${BASE_URL}/api/ai/tts`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${activeToken}`,
        },
        body: JSON.stringify({ text, language }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Speech synthesis failed with status ${res.status}`);
      }
      return await res.blob();
    },

    async transcribeAudio(
      audioBlob: Blob,
      language: string = 'auto',
      token?: string
    ): Promise<{ text: string; language: string; language_code?: string; provider?: string }> {
      const activeToken = token || getStoredToken();
      if (!activeToken) {
        throw new Error('Authentication required for voice transcription.');
      }
      const formData = new FormData();
      formData.append('file', audioBlob, 'recording.wav');
      formData.append('language', language);

      const res = await fetch(`${BASE_URL}/api/ai/transcribe`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${activeToken}`,
        },
        body: formData,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Voice transcription failed');
      }
      return await res.json();
    },

    async getHistory(limit: number = 50, token?: string, sessionId?: string): Promise<AIChatMessage[]> {
      const activeToken = token || getStoredToken();
      const headers: Record<string, string> = {};
      if (activeToken) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }

      try {
        const sessionParam = sessionId ? `&session_id=${encodeURIComponent(sessionId)}` : '';
        const res = await fetch(`${BASE_URL}/api/ai/history?limit=${limit}${sessionParam}`, { headers });
        if (res.ok) {
          const data = await res.json();
          return data.messages || [];
        }
      } catch (e) {
        console.warn('Error fetching AI history:', e);
      }
      return [];
    },

    async getSessions(token?: string): Promise<Array<{ session_id: string; title: string; last_active?: string; message_count: number }>> {
      const activeToken = token || getStoredToken();
      const headers: Record<string, string> = {};
      if (activeToken) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }

      try {
        const res = await fetch(`${BASE_URL}/api/ai/sessions`, { headers });
        if (res.ok) {
          const data = await res.json();
          return data.sessions || [];
        }
      } catch (e) {
        console.warn('Error fetching AI sessions:', e);
      }
      return [];
    },

    async deleteSession(sessionId: string, token?: string): Promise<boolean> {
      const activeToken = token || getStoredToken();
      const headers: Record<string, string> = {};
      if (activeToken) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }

      try {
        const res = await fetch(`${BASE_URL}/api/ai/sessions/${encodeURIComponent(sessionId)}`, {
          method: 'DELETE',
          headers,
        });
        return res.ok;
      } catch (e) {
        console.warn('Error deleting AI session:', e);
        return false;
      }
    },

    async getHealth(): Promise<AIHealthStatus | null> {
      try {
        const res = await fetchBackendWithRetry('/api/ai/health');
        if (res.ok) {
          return res.json();
        }
      } catch (e) {
        console.warn('Error checking AI health:', e);
      }
      return null;
    }
  },

  // Fields Management Endpoints
  fields: {
    async getAll(): Promise<Field[]> {
      const stored = typeof window !== 'undefined' ? localStorage.getItem('krishijal_fields') : null;
      if (stored) {
        try {
          return JSON.parse(stored);
        } catch {
          // fallback
        }
      }
      return INITIAL_FIELDS;
    },

    async create(field: Omit<Field, 'id' | 'currentMoisture' | 'moistureStatus' | 'lastUpdated' | 'irrigationStatus' | 'waterQuantityTodayLiters'>): Promise<Field> {
      const newField: Field = {
        ...field,
        id: 'fld-' + Date.now(),
        currentMoisture: Math.floor(Math.random() * 30) + 35, // 35 - 65%
        moistureStatus: 'sufficient',
        lastUpdated: 'Just now',
        irrigationStatus: 'idle',
        waterQuantityTodayLiters: 0,
      };
      return newField;
    },

    async update(id: string, updates: Partial<Field>): Promise<Field> {
      return { ...INITIAL_FIELDS[0], ...updates, id };
    },

    async delete(_id: string): Promise<boolean> {
      return true;
    }
  },

  // Weather API
  weather: {
    async getCurrentAndForecast(fieldId: string): Promise<any> {
      return this.getFieldForecast(fieldId);
    },
    async getFieldForecast(fieldId: string): Promise<any> {
      const headers: Record<string, string> = {};
      if (typeof window !== 'undefined') {
        const token =
          localStorage.getItem('krishijal_auth_token') ||
          sessionStorage.getItem('krishijal_auth_token') ||
          localStorage.getItem('krishijal_token') ||
          sessionStorage.getItem('krishijal_token');
        if (token && !token.startsWith('demo-jwt-token-')) {
          headers['Authorization'] = `Bearer ${token}`;
        }
      }
      const res = await fetchBackendWithRetry(
        `/api/weather/forecast?field_id=${encodeURIComponent(fieldId)}`,
        { headers, cache: 'no-store' }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch weather forecast: HTTP ${res.status}`);
      }
      return data;
    }
  },

  // Sensor Telemetry & Diagnostics
  sensors: {
    async getDiagnostics(identifier: string): Promise<any> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/sensors/diagnostics/${encodeURIComponent(identifier)}`, {
        headers,
        cache: 'no-store',
      });
      if (!res.ok) {
        throw new Error(`Failed to fetch sensor diagnostics: HTTP ${res.status}`);
      }
      return await res.json();
    }
  },

  // Irrigation Schedule & ML Prediction Endpoints
  irrigation: {
    async getSchedules(options?: {
      view?: 'upcoming' | 'history';
      fieldId?: string;
      statusFilter?: string;
    }): Promise<IrrigationSchedule[]> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const params = new URLSearchParams();
      params.set('view', options?.view || 'upcoming');
      if (options?.fieldId && options.fieldId !== 'all') {
        params.set('field_id', options.fieldId);
      }
      if (options?.statusFilter && options.statusFilter !== 'all') {
        params.set('status_filter', options.statusFilter);
      }
      const res = await fetchBackendWithRetry(`/api/irrigation/schedules?${params.toString()}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load irrigation schedules (HTTP ${res.status})`);
      }
      const items: any[] = Array.isArray(data?.schedules)
        ? data.schedules
        : Array.isArray(data?.plans)
        ? data.plans
        : [];
      return items.map((s: any) => mapBackendScheduleItem(s, data?.generated_at));
    },

    async optimizeSchedules(options?: { fieldId?: string; forceRefresh?: boolean }): Promise<IrrigationSchedule[]> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/irrigation/schedules/optimize', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          field_id: options?.fieldId && options.fieldId !== 'all' ? options.fieldId : null,
          force_refresh: options?.forceRefresh ?? true,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to optimize schedules (HTTP ${res.status})`);
      }
      const items: any[] = Array.isArray(data?.schedules) ? data.schedules : [];
      return items.map((s: any) => mapBackendScheduleItem(s, data?.generated_at));
    },

    async updateScheduleStatus(
      scheduleId: string,
      payload: {
        status: 'completed' | 'postponed' | 'cancelled';
        reason?: string;
        postponed_until?: string;
      }
    ): Promise<IrrigationSchedule> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/irrigation/schedules/${encodeURIComponent(scheduleId)}/status`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to update schedule status (HTTP ${res.status})`);
      }
      return mapBackendScheduleItem(data, data?.updated_at);
    },

    async triggerValve(scheduleId: string, action: 'start' | 'stop'): Promise<{ success: boolean; status: string }> {
      await new Promise(r => setTimeout(r, 600));
      return { success: true, status: action === 'start' ? 'in_progress' : 'completed' };
    },

    async triggerDripValve(payload: {
      field_id: string;
      action?: 'start' | 'stop';
      duration_minutes?: number;
      valve_zone?: string;
      target_liters?: number;
      trigger_reason?: string;
    }): Promise<any> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const safePayload = {
        ...payload,
        duration_minutes:
          payload.duration_minutes !== undefined
            ? Math.min(240, Math.max(1, Math.round(payload.duration_minutes)))
            : 30,
        valve_zone: payload.valve_zone ? payload.valve_zone.slice(0, 120) : undefined,
        trigger_reason: payload.trigger_reason ? payload.trigger_reason.slice(0, 80) : undefined,
      };
      const res = await fetchBackendWithRetry('/api/irrigation/valve/trigger', {
        method: 'POST',
        headers,
        body: JSON.stringify(safePayload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const err: any = new Error(data.detail || `Valve trigger failed with HTTP ${res.status}`);
        err.status = res.status;
        throw err;
      }
      return data;
    },

    async getValveStatus(fieldId: string): Promise<any> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/irrigation/valve/status/${encodeURIComponent(fieldId)}`, { headers });
      if (!res.ok) {
        throw new Error(`Failed to fetch valve status: HTTP ${res.status}`);
      }
      return await res.json();
    },

    async stopValve(fieldId: string): Promise<any> {
      return this.triggerDripValve({ field_id: fieldId, action: 'stop' });
    },

    async getValveOverview(fieldId?: string, limit = 30): Promise<ValveControlOverview> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const params = new URLSearchParams();
      params.set('limit', String(limit));
      if (fieldId && fieldId !== 'all') params.set('field_id', fieldId);
      const res = await fetchBackendWithRetry(`/api/irrigation/valve/overview?${params.toString()}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load valve overview (HTTP ${res.status})`);
      }
      return data;
    },

    async issueValveCommand(payload: {
      field_id: string;
      device_id?: string;
      schedule_id?: string;
      command_type: 'OPEN' | 'CLOSE' | 'EMERGENCY_STOP';
      duration_minutes: number;
      target_volume_liters?: number;
      confirmed: boolean;
      trigger_mode?: 'manual' | 'scheduled_manual';
      idempotency_key?: string;
      reason?: string;
    }): Promise<ValveCommand> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/irrigation/valve/commands', {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Valve command rejected (HTTP ${res.status})`);
      }
      return data;
    },

    async emergencyStopValves(payload?: { field_id?: string; reason?: string }): Promise<ValveCommand> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/irrigation/valve/emergency-stop', {
        method: 'POST',
        headers,
        body: JSON.stringify(payload || {}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Emergency stop failed (HTTP ${res.status})`);
      }
      return data;
    },

    async configureFieldAutomation(
      fieldId: string,
      payload: {
        automation_enabled: boolean;
        max_irrigation_duration_minutes: number;
        max_water_volume_liters?: number | null;
      }
    ): Promise<any> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/irrigation/fields/${encodeURIComponent(fieldId)}/automation`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to save automation settings (HTTP ${res.status})`);
      }
      return data;
    },

    async getHistory(
      params?: string | { fieldId?: string; period?: string; startDate?: string; endDate?: string; limit?: number }
    ): Promise<any[]> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = new URLSearchParams();
      if (typeof params === 'string') {
        if (params && params !== 'all') query.append('field_id', params);
      } else if (params) {
        if (params.fieldId && params.fieldId !== 'all') query.append('field_id', params.fieldId);
        if (params.period) query.append('period', params.period);
        if (params.startDate) query.append('start_date', params.startDate);
        if (params.endDate) query.append('end_date', params.endDate);
        if (params.limit) query.append('limit', String(params.limit));
      }
      const qs = query.toString();
      const res = await fetchBackendWithRetry(`/api/irrigation/history${qs ? `?${qs}` : ''}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ([]));
      if (!res.ok) {
        throw new Error((data as any)?.detail || `Failed to load irrigation history (HTTP ${res.status})`);
      }
      return Array.isArray(data) ? data : [];
    }
  },

  // Historical & Water Usage Analytics
  analytics: {
    async getWaterUsage(params?: {
      fieldId?: string;
      period?: 'daily' | 'weekly' | 'monthly' | 'all';
      dateRange?: '24h' | '7d' | '14d' | '30d' | 'all';
      startDate?: string;
      endDate?: string;
    }): Promise<any> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = new URLSearchParams();
      if (params?.fieldId && params.fieldId !== 'all') query.append('field_id', params.fieldId);
      if (params?.period) query.append('period', params.period);
      if (params?.dateRange) query.append('date_range', params.dateRange);
      if (params?.startDate) query.append('start_date', params.startDate);
      if (params?.endDate) query.append('end_date', params.endDate);
      const qs = query.toString();
      const res = await fetchBackendWithRetry(`/api/analytics/water-usage${qs ? `?${qs}` : ''}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load water usage analytics (HTTP ${res.status})`);
      }
      return data;
    },

    async getSustainability(params?: {
      period?: 'daily' | 'weekly' | 'monthly' | 'seasonal';
      dateRange?: '24h' | '7d' | '14d' | '30d' | '90d' | 'all' | 'custom';
      fieldId?: string;
      cropType?: string;
      startDate?: string;
      endDate?: string;
    }): Promise<any> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = new URLSearchParams();
      if (params?.period) query.append('period', params.period);
      if (params?.dateRange) query.append('date_range', params.dateRange);
      if (params?.fieldId && params.fieldId !== 'all') query.append('field_id', params.fieldId);
      if (params?.cropType && params.cropType !== 'all') query.append('crop_type', params.cropType);
      if (params?.startDate) query.append('start_date', params.startDate);
      if (params?.endDate) query.append('end_date', params.endDate);
      const qs = query.toString();
      const res = await fetchBackendWithRetry(`/api/analytics/sustainability${qs ? `?${qs}` : ''}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load sustainability analytics (HTTP ${res.status})`);
      }
      return data;
    }
  },

  // Alerts
  alerts: {
    _mapAlert(a: any): AlertNotification {
      const mapCategory = (rawType?: string, explicitCat?: string): AlertNotification['category'] => {
        const candidate = (explicitCat || rawType || '').toLowerCase();
        if (candidate === 'low_moisture') return 'low_moisture';
        if (candidate === 'overwatering_risk' || candidate === 'overwatering_warning') return 'overwatering_warning';
        if (
          candidate === 'sensor_disconnected' ||
          candidate === 'sensor_offline' ||
          candidate === 'stale_sensor' ||
          candidate === 'missing_sensor' ||
          candidate === 'offline_sensor' ||
          candidate === 'invalid_sensor'
        ) {
          return 'sensor_disconnected';
        }
        if (candidate === 'drought_risk' || candidate === 'weather_heat') return 'drought_risk';
        return 'irrigation_recommendation';
      };

      const validSeverities = new Set(['critical', 'high', 'medium', 'low', 'warning', 'info']);
      const sev = validSeverities.has(String(a.severity || '').toLowerCase())
        ? (String(a.severity).toLowerCase() as AlertNotification['severity'])
        : 'medium';

      return {
        id: String(a.id),
        dbId: a.db_id ? String(a.db_id) : undefined,
        alertType: a.alertType || a.type || undefined,
        category: mapCategory(a.type, a.category),
        severity: sev,
        source: a.source === 'ml' ? 'ml' : 'rule',
        sourceLabel: a.sourceLabel || (a.source === 'ml' ? 'ML Model Prediction' : 'Rule-Based Engine'),
        status: a.status || 'active',
        title: String(a.title || 'Field Alert'),
        message: String(a.message || ''),
        recommendedAction: a.recommendedAction || undefined,
        fieldId: a.fieldId,
        fieldName: a.fieldName,
        sensorId: a.sensorId,
        timestampIso: a.timestamp,
        timestamp: a.timestamp
          ? new Date(a.timestamp).toLocaleString([], {
              month: 'short',
              day: 'numeric',
              hour: '2-digit',
              minute: '2-digit',
            })
          : 'Unknown time',
        createdAt: a.createdAt || undefined,
        acknowledgedAt: a.acknowledgedAt || null,
        resolvedAt: a.resolvedAt || null,
        dismissedAt: a.dismissedAt || null,
        read: Boolean(a.isRead) || (a.status && a.status !== 'active'),
        actionRequired: a.actionLabel || undefined,
        currentMoisture: typeof a.currentMoisture === 'number' ? a.currentMoisture : undefined,
        thresholdMin: typeof a.thresholdMin === 'number' ? a.thresholdMin : undefined,
        thresholdMax: typeof a.thresholdMax === 'number' ? a.thresholdMax : undefined,
        mlModelName: a.mlModelName || null,
        mlConfidencePct: typeof a.mlConfidencePct === 'number' ? a.mlConfidencePct : null,
        mlProbability: typeof a.mlProbability === 'number' ? a.mlProbability : null,
        mlRecommendedLiters: typeof a.mlRecommendedLiters === 'number' ? a.mlRecommendedLiters : null,
      };
    },

    async getActive(fieldId?: string): Promise<AlertNotification[]> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const qs = fieldId ? `?field_id=${encodeURIComponent(fieldId)}` : '';
      const res = await fetchBackendWithRetry(`/api/alerts/active${qs}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load active alerts (HTTP ${res.status})`);
      }
      const rawAlerts: any[] = Array.isArray(data?.alerts) ? data.alerts : [];
      return rawAlerts.map((a) => this._mapAlert(a));
    },

    async getListWithSummary(params?: {
      fieldId?: string;
      status?: string;
      severity?: string;
      source?: string;
    }): Promise<{ alerts: AlertNotification[]; summary: any }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = new URLSearchParams();
      if (params?.fieldId && params.fieldId !== 'all') query.append('field_id', params.fieldId);
      if (params?.status) query.append('status', params.status);
      if (params?.severity && params.severity !== 'all') query.append('severity', params.severity);
      if (params?.source && params.source !== 'all') query.append('source', params.source);
      const qs = query.toString();
      const res = await fetchBackendWithRetry(`/api/alerts${qs ? `?${qs}` : ''}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load alerts (HTTP ${res.status})`);
      }
      const rawAlerts: any[] = Array.isArray(data?.alerts) ? data.alerts : [];
      return {
        alerts: rawAlerts.map((a) => this._mapAlert(a)),
        summary: {
          mlAvailable: Boolean(data?.ml_available ?? true),
          totalAlerts: Number(data?.total_alerts ?? rawAlerts.length),
          criticalCount: Number(data?.critical_count ?? 0),
          highCount: Number(data?.high_count ?? 0),
          mediumCount: Number(data?.medium_count ?? 0),
          lowCount: Number(data?.low_count ?? 0),
          activeCount: Number(data?.active_count ?? 0),
          acknowledgedCount: Number(data?.acknowledged_count ?? 0),
          resolvedCount: Number(data?.resolved_count ?? 0),
          dismissedCount: Number(data?.dismissed_count ?? 0),
        },
      };
    },

    async acknowledge(alertId: string): Promise<any> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/alerts/${encodeURIComponent(alertId)}/acknowledge`, {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || `Failed to acknowledge alert (HTTP ${res.status})`);
      return data;
    },

    async resolve(alertId: string): Promise<any> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/alerts/${encodeURIComponent(alertId)}/resolve`, {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || `Failed to resolve alert (HTTP ${res.status})`);
      return data;
    },

    async dismiss(alertId: string): Promise<any> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/alerts/${encodeURIComponent(alertId)}/dismiss`, {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || `Failed to dismiss alert (HTTP ${res.status})`);
      return data;
    },

    async getAll(): Promise<AlertNotification[]> {
      return this.getActive();
    },

    async getMonitorStatus(limit = 10): Promise<{
      enabled: boolean;
      running: boolean;
      worker_status: 'running' | 'stopped' | 'error';
      cycle_in_progress: boolean;
      interval_seconds: number;
      initial_delay_seconds: number;
      cycles_completed: number;
      started_at: string | null;
      stopped_at: string | null;
      last_successful_at: string | null;
      last_cycle_started_at: string | null;
      last_cycle_finished_at: string | null;
      next_scheduled_at: string | null;
      last_error: string | null;
      has_farmer_history: boolean;
      last_cycle_fields_checked: number;
      last_cycle_alerts_created: number;
      last_cycle_alerts_updated: number;
      last_cycle_alerts_resolved: number;
      last_cycle_pushes_sent: number;
      last_cycle_pushes_failed: number;
      last_cycle_pushes_removed_invalid: number;
      last_cycle_pushes_skipped_duplicate: number;
      last_cycle_emails_sent: number;
      last_cycle_emails_failed: number;
      last_cycle_emails_skipped: number;
      last_cycle_errors: number;
      valve_commands_sent?: number;
      valve_commands_acknowledged?: number;
      valve_commands_completed?: number;
      valve_commands_failed?: number;
      valve_commands_timeout?: number;
      last_cycle_telegram_sent?: number;
      last_cycle_telegram_failed?: number;
      last_cycle_telegram_skipped?: number;
      telegram_total_sent?: number;
      telegram_total_failed?: number;
      telegram_total_skipped?: number;
      telegram_last_successful_at?: string | null;
      recent_history: Array<{
        id: string;
        cycle_id: string;
        status: string;
        fields_checked: number;
        alerts_created: number;
        alerts_updated: number;
        alerts_resolved: number;
        pushes_sent: number;
        pushes_failed: number;
        pushes_removed_invalid: number;
        pushes_skipped_duplicate: number;
        emails_sent: number;
        emails_failed: number;
        emails_skipped: number;
        errors_count: number;
        error_message: string | null;
        started_at: string | null;
        finished_at: string | null;
      }>;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/alerts/monitor/status?limit=${encodeURIComponent(String(limit))}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load background monitor status (HTTP ${res.status})`);
      }
      return data;
    }
  },

  notifications: {
    async getVapidPublicKey(): Promise<{ configured: boolean; public_key: string }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/vapid-public-key', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load VAPID public key (HTTP ${res.status})`);
      }
      return data;
    },

    async getPushSubscriptions(): Promise<{
      total: number;
      vapid_configured: boolean;
      subscriptions: Array<{
        id: string;
        farmer_id: string;
        endpoint: string;
        endpoint_preview: string;
        device_label?: string | null;
        is_active: boolean;
        failure_count: number;
        last_error?: string | null;
        last_success_at?: string | null;
        created_at?: string | null;
      }>;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/push/subscriptions', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch push subscriptions (HTTP ${res.status})`);
      }
      return data;
    },

    async subscribePush(payload: {
      endpoint: string;
      keys: { p256dh: string; auth: string };
      expirationTime?: number | null;
      user_agent?: string;
      device_label?: string;
    }) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/push/subscribe', {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to save push subscription (HTTP ${res.status})`);
      }
      return data;
    },

    async unsubscribePush(endpoint: string) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/push/subscribe', {
        method: 'DELETE',
        headers,
        body: JSON.stringify({ endpoint }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to unsubscribe push notifications (HTTP ${res.status})`);
      }
      return data;
    },

    async deleteSubscription(subscriptionId: string) {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/notifications/push/subscriptions/${encodeURIComponent(subscriptionId)}`, {
        method: 'DELETE',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to remove push subscription (HTTP ${res.status})`);
      }
      return data;
    },

    async sendTestPush(fieldId?: string) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/push/test', {
        method: 'POST',
        headers,
        body: JSON.stringify(fieldId ? { field_id: fieldId } : {}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to send test push notification (HTTP ${res.status})`);
      }
      return data;
    },

    async getSmsPreferences(): Promise<{
      sms_notifications_enabled: boolean;
      mobile_verified: boolean;
      mobile_verified_at: string | null;
      has_mobile_number: boolean;
      masked_mobile_number: string | null;
      twilio_sms_configured: boolean;
      twilio_verify_configured: boolean;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/preferences', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load SMS preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async updateSmsPreferences(enabled: boolean) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/preferences', {
        method: 'PUT',
        headers,
        body: JSON.stringify({ sms_notifications_enabled: enabled }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to update SMS preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async sendMobileOtp(): Promise<{
      status: string;
      masked_mobile_number: string;
      expires_in_seconds: number;
      resend_cooldown_seconds: number;
      resends_remaining: number;
      message: string;
    }> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/verify/send', {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to send verification OTP (HTTP ${res.status})`);
      }
      return data;
    },

    async confirmMobileOtp(code: string): Promise<{
      verified: boolean;
      mobile_verified: boolean;
      mobile_verified_at: string | null;
      message: string;
    }> {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/verify/confirm', {
        method: 'POST',
        headers,
        body: JSON.stringify({ code }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `OTP verification failed (HTTP ${res.status})`);
      }
      return data;
    },

    async getSmsDeliveries(): Promise<{
      total: number;
      deliveries: Array<{
        id: string;
        alert_id: string | null;
        field_id: string | null;
        channel: string;
        recipient: string | null;
        language: string;
        title: string;
        body: string;
        status: string;
        provider_message_sid: string | null;
        provider_status_code: number | null;
        provider_error_code: string | null;
        error_message: string | null;
        created_at: string | null;
        updated_at: string | null;
      }>;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/deliveries', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch SMS deliveries (HTTP ${res.status})`);
      }
      return data;
    },

    async sendTestSms(fieldId?: string) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/sms/test', {
        method: 'POST',
        headers,
        body: JSON.stringify(fieldId ? { field_id: fieldId } : {}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to dispatch test SMS (HTTP ${res.status})`);
      }
      return data;
    },

    async getEmailPreferences(): Promise<{
      email_notifications_enabled: boolean;
      has_email: boolean;
      email_address: string | null;
      masked_email: string | null;
      resend_configured: boolean;
      sender_verified: boolean;
      sender_email_display: string | null;
      configuration_issue: string | null;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/email/preferences', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load email preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async updateEmailPreferences(enabled: boolean) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/email/preferences', {
        method: 'PUT',
        headers,
        body: JSON.stringify({ email_notifications_enabled: enabled }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to update email preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async getEmailDeliveries(): Promise<{
      total: number;
      deliveries: Array<{
        id: string;
        alert_id: string | null;
        event_ref: string | null;
        field_id: string | null;
        channel: string;
        notification_type: string | null;
        recipient: string | null;
        language: string;
        title: string;
        status: string;
        attempt_count: number;
        provider_status_code: number | null;
        provider_message_id: string | null;
        error_message: string | null;
        last_attempt_at: string | null;
        created_at: string | null;
      }>;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/email/deliveries', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch email delivery logs (HTTP ${res.status})`);
      }
      return data;
    },

    async sendTestEmail(fieldId?: string) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/email/test', {
        method: 'POST',
        headers,
        body: JSON.stringify(fieldId ? { field_id: fieldId } : {}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to dispatch test email (HTTP ${res.status})`);
      }
      return data;
    },

    async getTelegramPreferences() {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/telegram/preferences', {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch Telegram preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async updateTelegramPreferences(payload: {
      telegram_notifications_enabled?: boolean;
      category_preferences?: Record<string, boolean>;
    }) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/telegram/preferences', {
        method: 'PUT',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to save Telegram preferences (HTTP ${res.status})`);
      }
      return data;
    },

    async connectTelegram() {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/telegram/connect', {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to generate Telegram connect link (HTTP ${res.status})`);
      }
      return data;
    },

    async disconnectTelegram() {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/telegram/disconnect', {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to disconnect Telegram (HTTP ${res.status})`);
      }
      return data;
    },

    async getTelegramDeliveries(limit = 20) {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/notifications/telegram/deliveries?limit=${limit}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to fetch Telegram delivery logs (HTTP ${res.status})`);
      }
      return data;
    },

    async sendTestTelegram() {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/notifications/telegram/test', {
        method: 'POST',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to dispatch test Telegram message (HTTP ${res.status})`);
      }
      return data;
    },
  },

  // Sarvam AI Integration Layer (authenticated backend proxy; no client secrets)
  sarvamAi: {
    async synthesizeSpeech(text: string, languageCode: string, token?: string): Promise<Blob> {
      return apiService.ai.synthesizeSpeech(text, languageCode, token);
    },
    async transcribeAudio(audioBlob: Blob, languageCode: string = 'auto', token?: string) {
      return apiService.ai.transcribeAudio(audioBlob, languageCode, token);
    },
  },

  reports: {
    async downloadPdf(params: {
      reportType: string;
      fieldId?: string;
      startDate?: string;
      endDate?: string;
      language?: string;
    }): Promise<{ blob: Blob; filename: string }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = new URLSearchParams();
      query.append('report_type', params.reportType);
      if (params.fieldId && params.fieldId !== 'all') query.append('field_id', params.fieldId);
      if (params.startDate) query.append('start_date', params.startDate);
      if (params.endDate) query.append('end_date', params.endDate);
      if (params.language) query.append('language', params.language);

      const res = await fetchBackendWithRetry(`/api/reports/pdf?${query.toString()}`, {
        headers,
        cache: 'no-store',
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody?.detail || `Failed to generate PDF report (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const disp = res.headers.get('content-disposition') || '';
      const match = disp.match(/filename="?([^";]+)"?/i);
      const filename = match?.[1] || `KrishiJal_${params.reportType}_report.pdf`;
      return { blob, filename };
    },
  },

  iot: {
    async listDevices(fieldId?: string): Promise<{
      total: number;
      devices: Array<{
        device_id: string;
        device_name: string;
        field_id: string;
        field_name: string | null;
        crop_type: string | null;
        sensor_type: string;
        sensor_location: string | null;
        device_source: string;
        connection_status: string;
        configured_status: string;
        is_stale: boolean;
        firmware_version: string | null;
        last_heartbeat: string | null;
        latest_reading_timestamp: string | null;
        latest_soil_moisture: number | null;
        latest_humidity: number | null;
        latest_reading_is_simulated: boolean | null;
        has_device_key: boolean;
        device_key_prefix: string | null;
        created_at: string;
      }>;
    }> {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const query = fieldId ? `?field_id=${encodeURIComponent(fieldId)}` : '';
      const res = await fetchBackendWithRetry(`/api/iot/devices${query}`, {
        headers,
        cache: 'no-store',
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to load IoT devices (HTTP ${res.status})`);
      }
      return data;
    },

    async registerDevice(payload: {
      device_id: string;
      device_name: string;
      field_id: string;
      sensor_type?: string;
      sensor_location?: string;
      device_source?: string;
      connection_status?: string;
    }) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry('/api/iot/devices', {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to register IoT device (HTTP ${res.status})`);
      }
      return data as { device: any; device_api_key: string; note: string };
    },

    async updateDevice(
      deviceId: string,
      payload: {
        device_name?: string;
        field_id?: string;
        sensor_type?: string;
        device_source?: string;
        connection_status?: string;
      }
    ) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/iot/devices/${encodeURIComponent(deviceId)}`, {
        method: 'PATCH',
        headers,
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to update IoT device (HTTP ${res.status})`);
      }
      return data;
    },

    async rotateDeviceKey(deviceId: string) {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(
        `/api/iot/devices/${encodeURIComponent(deviceId)}/rotate-key`,
        { method: 'POST', headers }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to rotate device key (HTTP ${res.status})`);
      }
      return data as { device: any; device_api_key: string; note: string };
    },

    async deleteDevice(deviceId: string) {
      const headers: Record<string, string> = {};
      const token = getStoredToken();
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendWithRetry(`/api/iot/devices/${encodeURIComponent(deviceId)}`, {
        method: 'DELETE',
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Failed to delete IoT device (HTTP ${res.status})`);
      }
      return data;
    },
  },
};

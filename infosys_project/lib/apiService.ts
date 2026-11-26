/**
 * KrishiJal AI - API Service Layer
 * 
 * Designed for future integration readiness:
 * - Python FastAPI backend at NEXT_PUBLIC_API_BASE_URL (default: http://localhost:8000)
 * - PostgreSQL relational storage
 * - IoT MQTT / REST ingestion
 * - OpenWeatherMap / Tomorrow.io APIs
 * - ML prediction microservices
 * - Sarvam AI speech & translation API
 */

import { 
  Field, 
  WeatherCondition, 
  IrrigationSchedule, 
  AlertNotification, 
  FarmerUser,
  LanguageCode
} from '../types';
import { 
  INITIAL_FIELDS, 
  INITIAL_WEATHER, 
  INITIAL_SCHEDULES, 
  INITIAL_ALERTS, 
  INITIAL_USER 
} from './mockData';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api/v1';
const USE_MOCK_FALLBACK = true; // In development / demo mode, falls back gracefully

export const apiService = {
  // Authentication Endpoints
  auth: {
    async login(identifier: string, _pass: string): Promise<{ user: FarmerUser; token: string }> {
      // In production: return fetch(`${API_BASE_URL}/auth/login`, ...).then(r => r.json())
      if (USE_MOCK_FALLBACK) {
        await new Promise(r => setTimeout(r, 400));
        return {
          user: {
            ...INITIAL_USER,
            email: identifier.includes('@') ? identifier : 'farmer@krishijal.in',
            mobile: !identifier.includes('@') ? identifier : '9876543210',
          },
          token: 'demo-jwt-token-' + Date.now(),
        };
      }
      const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identifier, password: _pass }),
      });
      if (!response.ok) throw new Error('Invalid credentials');
      return response.json();
    },

    async register(data: Partial<FarmerUser> & { password: string }): Promise<{ user: FarmerUser; token: string }> {
      if (USE_MOCK_FALLBACK) {
        await new Promise(r => setTimeout(r, 500));
        const newUser: FarmerUser = {
          id: 'usr_' + Date.now(),
          fullName: data.fullName || 'Farmer User',
          email: data.email || 'farmer@krishijal.in',
          mobile: data.mobile || '9876543210',
          state: data.state || 'Karnataka',
          district: data.district || 'Dharwad',
          preferredLanguage: (data.preferredLanguage as LanguageCode) || 'en',
          createdAt: new Date().toISOString(),
        };
        return { user: newUser, token: 'demo-jwt-token-' + Date.now() };
      }
      const res = await fetch(`${API_BASE_URL}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      if (!res.ok) throw new Error('Registration failed');
      return res.json();
    }
  },

  // Fields Management Endpoints
  fields: {
    async getAll(): Promise<Field[]> {
      if (USE_MOCK_FALLBACK) {
        const stored = typeof window !== 'undefined' ? localStorage.getItem('krishijal_fields') : null;
        if (stored) {
          try {
            return JSON.parse(stored);
          } catch {
            // fallback to initial
          }
        }
        return INITIAL_FIELDS;
      }
      const res = await fetch(`${API_BASE_URL}/fields`);
      return res.json();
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

  // Weather API (OpenWeatherMap / Tomorrow.io readiness)
  weather: {
    async getCurrentAndForecast(_district: string): Promise<WeatherCondition> {
      if (USE_MOCK_FALLBACK) {
        return INITIAL_WEATHER;
      }
      const res = await fetch(`${API_BASE_URL}/weather?district=${encodeURIComponent(_district)}`);
      return res.json();
    }
  },

  // Irrigation Schedule & ML Prediction Endpoints
  irrigation: {
    async getSchedules(): Promise<IrrigationSchedule[]> {
      if (USE_MOCK_FALLBACK) {
        return INITIAL_SCHEDULES;
      }
      const res = await fetch(`${API_BASE_URL}/irrigation/schedules`);
      return res.json();
    },

    async triggerValve(scheduleId: string, action: 'start' | 'stop'): Promise<{ success: boolean; status: string }> {
      // Future MQTT publish: `krishijal/valves/{zone}/command` -> "ON" / "OFF"
      await new Promise(r => setTimeout(r, 600));
      return { success: true, status: action === 'start' ? 'in_progress' : 'completed' };
    }
  },

  // Alerts
  alerts: {
    async getAll(): Promise<AlertNotification[]> {
      return INITIAL_ALERTS;
    }
  },

  // Sarvam AI Integration Layer (Future Indic Language Translation & TTS)
  sarvamAi: {
    async translateText(text: string, _targetLanguage: LanguageCode): Promise<string> {
      // Future Sarvam AI endpoint: https://api.sarvam.ai/translate
      // Headers: { "api-subscription-key": process.env.SARVAM_API_KEY }
      return text;
    },
    async textToSpeech(_text: string, _languageCode: string): Promise<string | null> {
      // Future Sarvam AI endpoint: https://api.sarvam.ai/text-to-speech
      return null;
    }
  }
};


import { EffectiveSensorStatus, Field, FieldSensorSummary, SensorReadingRecord } from '@/types';
import { INITIAL_FIELDS } from './mockData';
import { classifySensorStatus } from './moistureStatus';

const FIELDS_STORAGE_KEY = 'krishijal_fields';
const READINGS_STORAGE_KEY = 'krishijal_sensor_readings';
const _RAW_FIELD_API = process.env.NEXT_PUBLIC_API_BASE_URL;
const USE_PROXY_ONLY = _RAW_FIELD_API !== undefined && _RAW_FIELD_API.trim() === '';
const BACKEND_API_URL = (_RAW_FIELD_API === undefined ? 'http://localhost:8000' : _RAW_FIELD_API)
  .replace(/\/api\/v1\/?$/, '')
  .replace(/\/+$/, '');

function resolveApiUrl(apiPath: string): string {
  if (USE_PROXY_ONLY && apiPath.startsWith('/api/')) {
    return typeof window !== 'undefined'
      ? `/backend-api${apiPath.slice(4)}`
      : `${(process.env.BACKEND_INTERNAL_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '')}${apiPath}`;
  }
  return `${BACKEND_API_URL}${apiPath}`;
}

async function fetchBackendApi(apiPath: string, init?: RequestInit): Promise<Response> {
  const candidates: string[] = [];
  if (!USE_PROXY_ONLY && BACKEND_API_URL) {
    candidates.push(`${BACKEND_API_URL}${apiPath}`);
    if (BACKEND_API_URL.includes('localhost')) {
      candidates.push(`${BACKEND_API_URL.replace('localhost', '127.0.0.1')}${apiPath}`);
    }
  }
  if (typeof window !== 'undefined' && apiPath.startsWith('/api/')) {
    candidates.push(`/backend-api${apiPath.slice(4)}`);
  } else if (USE_PROXY_ONLY) {
    candidates.push(resolveApiUrl(apiPath));
  }

  let lastErr: any = null;
  let lastRes: Response | null = null;
  const isOffline = typeof navigator !== 'undefined' && navigator.onLine === false;

  for (let i = 0; i < candidates.length; i++) {
    try {
      const res = await fetch(candidates[i], init);
      if (res.status === 503 && !isOffline && i < candidates.length - 1) {
        lastRes = res;
        continue;
      }
      if (res.status === 401 && typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('krishijal_auth_expired'));
      }
      return res;
    } catch (err: any) {
      lastErr = err;
    }
  }
  if (lastRes) return lastRes;
  if (isOffline) {
    throw new Error('Offline: live soil moisture, weather forecasts, and ML irrigation predictions require an active internet connection.');
  }
  throw new Error(
    lastErr?.message === 'Failed to fetch'
      ? (process.env.NODE_ENV === 'production'
          ? 'KrishiJal backend API is temporarily unavailable. Please try again shortly.'
          : `Unable to reach FastAPI backend (${BACKEND_API_URL}). Start the backend server with: npm run backend.`)
      : lastErr?.message || 'Unable to reach FastAPI backend server.'
  );
}

export const INITIAL_SENSOR_READINGS: SensorReadingRecord[] = [
  {
    id: 'rdg-001',
    fieldId: 'fld-02',
    fieldName: 'Field 2 – Wheat',
    sensorId: 'SENS-WHEAT-02',
    soilMoisture: 28,
    soilTemperature: 24,
    airTemperature: 29,
    soilPh: 6.8,
    readingDate: '2026-11-05',
    readingTime: '06:30',
    sensorStatus: 'Online',
    submittedAt: 'Today at 06:30 AM',
    notes: 'Low soil moisture detected; automated irrigation advised.'
  },
  {
    id: 'rdg-002',
    fieldId: 'fld-01',
    fieldName: 'Field 1 – Rice',
    sensorId: 'SENS-RICE-01',
    soilMoisture: 72,
    soilTemperature: 26,
    airTemperature: 30,
    soilPh: 7.1,
    readingDate: '2026-11-05',
    readingTime: '08:15',
    sensorStatus: 'Online',
    submittedAt: 'Today at 08:15 AM',
    notes: 'Optimal hydration across paddy basin.'
  },
  {
    id: 'rdg-003',
    fieldId: 'fld-03',
    fieldName: 'Field 3 – Cotton',
    sensorId: 'SENS-COTTON-03',
    soilMoisture: 48,
    soilTemperature: 25,
    airTemperature: 28,
    soilPh: 6.5,
    readingDate: '2026-11-05',
    readingTime: '10:00',
    sensorStatus: 'Online',
    submittedAt: 'Today at 10:00 AM',
    notes: 'Rain predicted; root moisture steady.'
  }
];

export const fieldDataService = {
  // Get all registered fields
  getFields(): Field[] {
    if (typeof window === 'undefined') return [];
    try {
      const activeUser = localStorage.getItem('krishijal_auth_user') || sessionStorage.getItem('krishijal_auth_user');
      const stored = localStorage.getItem(FIELDS_STORAGE_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
      if (activeUser) {
        // Authenticated user starts with empty fields until synced from backend
        return [];
      }
      return [];
    } catch {
      return [];
    }
  },

  // Save or update field
  saveField(fieldData: Partial<Field>): Field {
    const fields = this.getFields();
    let savedField: Field;

    if (fieldData.id && fields.some(f => f.id === fieldData.id)) {
      // Update existing
      fields.forEach((f, idx) => {
        if (f.id === fieldData.id) {
          fields[idx] = { ...f, ...fieldData } as Field;
          savedField = fields[idx];
        }
      });
      savedField = fields.find(f => f.id === fieldData.id)!;
    } else {
      // Create new
      const id = 'fld-' + Date.now();
      const minThresh = fieldData.moistureThresholdMin || 35;
      const maxThresh = fieldData.moistureThresholdMax || 70;
      const initialMoisture = fieldData.currentMoisture !== undefined ? fieldData.currentMoisture : 45;

      let status: Field['moistureStatus'] = 'moderate';
      if (initialMoisture < minThresh) status = 'low';
      else if (initialMoisture >= maxThresh) status = 'sufficient';

      savedField = {
        id,
        name: fieldData.name || `Field ${fields.length + 1}`,
        cropName: fieldData.cropName || fieldData.cropType || 'Wheat',
        cropType: fieldData.cropType || 'Cereal / Grain',
        location: fieldData.location || (fieldData.village ? `${fieldData.village}, ${fieldData.district}` : 'Farm Ridge'),
        area: Number(fieldData.area) || 2.5,
        areaUnit: fieldData.areaUnit || 'Acres',
        growthStage: fieldData.growthStage || 'Vegetative',
        soilType: fieldData.soilType || 'Black Cotton Soil',
        sensorId: fieldData.sensorId || `SENS-${(fieldData.cropName || 'CROP').toUpperCase().slice(0, 4)}-${Math.floor(Math.random() * 90 + 10)}`,
        sensorStatus: fieldData.sensorStatus || 'online',
        currentMoisture: initialMoisture,
        moistureThresholdMin: minThresh,
        moistureThresholdMax: maxThresh,
        moistureStatus: status,
        lastUpdated: 'Just now',
        irrigationStatus: 'idle',
        waterQuantityTodayLiters: 0,
        // Extended attributes
        farmerName: fieldData.farmerName || 'Rajesh Patel',
        mobileNumber: fieldData.mobileNumber || '9876543210',
        emailAddress: fieldData.emailAddress || 'demo.farmer@example.com',
        farmName: fieldData.farmName || 'Green Acre Farm',
        state: fieldData.state || 'Karnataka',
        district: fieldData.district || 'Dharwad',
        village: fieldData.village || 'Navalgund',
        cropVariety: fieldData.cropVariety || '',
        sowingDate: fieldData.sowingDate || new Date().toISOString().split('T')[0],
        sensorType: fieldData.sensorType || 'Capacitive Soil Moisture Probe',
        sensorInstallationDate: fieldData.sensorInstallationDate || new Date().toISOString().split('T')[0],
        sensorLocationInField: fieldData.sensorLocationInField || 'Central Root Zone',
      };
      fields.unshift(savedField);
    }

    if (typeof window !== 'undefined') {
      localStorage.setItem(FIELDS_STORAGE_KEY, JSON.stringify(fields));
      window.dispatchEvent(new Event('krishijal_data_updated'));
    }
    return savedField!;
  },

  // Delete field
  deleteField(fieldId: string): void {
    const fields = this.getFields().filter(f => f.id !== fieldId);
    if (typeof window !== 'undefined') {
      localStorage.setItem(FIELDS_STORAGE_KEY, JSON.stringify(fields));
      window.dispatchEvent(new Event('krishijal_data_updated'));
    }
  },

  // Get all submitted sensor readings
  getSensorReadings(): SensorReadingRecord[] {
    if (typeof window === 'undefined') return INITIAL_SENSOR_READINGS;
    try {
      const stored = localStorage.getItem(READINGS_STORAGE_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
      localStorage.setItem(READINGS_STORAGE_KEY, JSON.stringify(INITIAL_SENSOR_READINGS));
      return INITIAL_SENSOR_READINGS;
    } catch {
      return INITIAL_SENSOR_READINGS;
    }
  },

  // Submit new sensor reading and sync with field
  submitSensorReading(reading: Omit<SensorReadingRecord, 'id' | 'submittedAt'>): SensorReadingRecord {
    const readings = this.getSensorReadings();
    const newRecord: SensorReadingRecord = {
      ...reading,
      id: 'rdg-' + Date.now(),
      submittedAt: 'Just now (' + (reading.readingTime || 'Recent') + ')',
    };

    readings.unshift(newRecord);

    if (typeof window !== 'undefined') {
      localStorage.setItem(READINGS_STORAGE_KEY, JSON.stringify(readings));

      // Synchronize reading with corresponding field
      const fields = this.getFields();
      const targetField = fields.find(f => f.id === reading.fieldId);
      if (targetField) {
        targetField.currentMoisture = reading.soilMoisture;
        targetField.sensorStatus = reading.sensorStatus.toLowerCase() === 'online' ? 'online' : 'offline';
        targetField.lastUpdated = `Reading logged at ${reading.readingTime}`;

        if (reading.soilMoisture < targetField.moistureThresholdMin) {
          targetField.moistureStatus = 'low';
        } else if (reading.soilMoisture > targetField.moistureThresholdMax) {
          targetField.moistureStatus = 'sufficient';
        } else {
          targetField.moistureStatus = 'moderate';
        }

        localStorage.setItem(FIELDS_STORAGE_KEY, JSON.stringify(fields));
      }

      window.dispatchEvent(new Event('krishijal_data_updated'));
    }

    return newRecord;
  },

  // --- FastAPI Backend Integration Methods ---

  async fetchFieldsFromBackend(): Promise<Field[]> {
    const activeToken =
      typeof window !== 'undefined'
        ? localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')
        : null;
    const headers: Record<string, string> = {};
    if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${activeToken}`;
    }

    const candidates: string[] = [];
    if (!USE_PROXY_ONLY && BACKEND_API_URL) {
      candidates.push(`${BACKEND_API_URL}/api/fields/`);
      if (BACKEND_API_URL.includes('localhost')) {
        candidates.push(`${BACKEND_API_URL.replace('localhost', '127.0.0.1')}/api/fields/`);
      }
    }
    if (typeof window !== 'undefined') {
      candidates.push('/backend-api/fields/');
    } else if (USE_PROXY_ONLY) {
      candidates.push(resolveApiUrl('/api/fields/'));
    }

    let res: Response | null = null;
    let lastErr: any = null;
    for (const url of candidates) {
      try {
        res = await fetch(url, { headers, cache: 'no-store' });
        break;
      } catch (err) {
        lastErr = err;
      }
    }
    if (!res) {
      throw new Error(lastErr?.message || 'Unable to reach backend field service.');
    }
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const backendFields = await res.json();
    const mapped: Field[] = backendFields.map((bf: any) => {
      const sensors: FieldSensorSummary[] = Array.isArray(bf.sensors)
        ? bf.sensors.map((s: any) => {
            const sTs: string | null = s.latest_reading_timestamp || null;
            const sHasReading = sTs !== null && sTs !== undefined;
            const sEff: EffectiveSensorStatus = classifySensorStatus(
              s.sensor_status,
              sTs,
              sHasReading
            );
            return {
              sensorId: s.sensor_id,
              fieldId: s.field_id,
              sensorType: s.sensor_type || 'Capacitive Soil Moisture Probe',
              sensorStatus: s.sensor_status || 'Online',
              effectiveStatus: sEff,
              isStale: sEff !== 'online',
              latestReadingTimestamp: sTs,
              latestSoilMoisture:
                s.latest_soil_moisture !== null && s.latest_soil_moisture !== undefined
                  ? Number(s.latest_soil_moisture)
                  : null,
              latestReadingIsSimulated:
                s.latest_reading_is_simulated !== null && s.latest_reading_is_simulated !== undefined
                  ? Boolean(s.latest_reading_is_simulated)
                  : null,
              lastHeartbeat: s.last_heartbeat || null,
            };
          })
        : [];
      const primarySensor =
        sensors.find((s) => s.effectiveStatus === 'online') || sensors[0] || null;
      const hasReading = bf.latest_soil_moisture !== null && bf.latest_soil_moisture !== undefined;
      const moisture = hasReading ? Number(bf.latest_soil_moisture) : 0;
      const minThr = Number.isFinite(Number(bf.moisture_threshold_min))
        ? Number(bf.moisture_threshold_min)
        : 35;
      const maxThr = Number.isFinite(Number(bf.moisture_threshold_max))
        ? Number(bf.moisture_threshold_max)
        : 75;
      const rawSensorStatus = (primarySensor?.sensorStatus || '').toLowerCase();
      const sensorStatus: Field['sensorStatus'] =
        !primarySensor || rawSensorStatus === 'offline'
          ? 'offline'
          : rawSensorStatus === 'weak'
            ? 'weak'
            : 'online';
      const tsIso: string | null = bf.latest_reading_timestamp || null;
      const effectiveSensorStatus: EffectiveSensorStatus = classifySensorStatus(
        sensorStatus,
        tsIso,
        hasReading
      );
      const isStaleReading = effectiveSensorStatus !== 'online';
      const moistureStatus: Field['moistureStatus'] = !hasReading
        ? 'moderate'
        : moisture < minThr
          ? 'low'
          : moisture >= maxThr
            ? 'excess'
            : moisture > minThr + 8
              ? 'sufficient'
              : 'moderate';
      const moistureTier = (bf.moisture_status_tier as Field['moistureTier']) ||
        (!hasReading
          ? 'unknown'
          : moisture < minThr
            ? 'critical'
            : moisture <= minThr + 8 || moisture > maxThr
              ? 'warning'
              : 'healthy');

      return {
        id: bf.field_id,
        name: bf.field_name,
        cropName: bf.crop_variety ? `${bf.crop_type} (${bf.crop_variety})` : bf.crop_type,
        cropType: bf.crop_type,
        location: bf.location,
        area: bf.area_acres,
        areaUnit: 'Acres' as const,
        growthStage: bf.growth_stage || 'Vegetative',
        soilType: bf.soil_type || 'Black Soil',
        sensorId: primarySensor ? primarySensor.sensorId : 'UNASSIGNED',
        sensorStatus,
        effectiveSensorStatus,
        sensors,
        currentMoisture: moisture,
        moistureThresholdMin: minThr,
        moistureThresholdMax: maxThr,
        moistureStatus,
        moistureTier,
        hasReading,
        latestReadingTimestamp: tsIso,
        latestReadingIsSimulated:
          bf.latest_reading_is_simulated !== undefined ? Boolean(bf.latest_reading_is_simulated) : undefined,
        isStaleReading,
        lastUpdated: tsIso
          ? new Date(tsIso).toLocaleString([], {
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
          })
          : 'No reading recorded',
        irrigationStatus: 'idle' as const,
        waterQuantityTodayLiters: 0,
        farmName: bf.farm_name || undefined,
        state: bf.state,
        district: bf.district,
        village: bf.village || undefined,
        latitude: bf.latitude ?? undefined,
        longitude: bf.longitude ?? undefined,
        gpsLatitude: bf.gps_latitude ?? undefined,
        gpsLongitude: bf.gps_longitude ?? undefined,
        cropVariety: bf.crop_variety || undefined,
        sowingDate: bf.sowing_date || undefined,
        sensorType: primarySensor?.sensorType,
        sensorInstallationDate: bf.sensors?.[0]?.installation_date,
        sensorLocationInField: bf.sensors?.[0]?.sensor_location,
      };
    });

    if (typeof window !== 'undefined') {
      localStorage.setItem(FIELDS_STORAGE_KEY, JSON.stringify(mapped));
      window.dispatchEvent(new Event('krishijal_data_updated'));
    }
    return mapped;
  },

  async syncFieldsFromBackend(): Promise<Field[]> {
    try {
      return await this.fetchFieldsFromBackend();
    } catch {
      return this.getFields();
    }
  },

  async saveFieldRemote(fieldData: Partial<Field>): Promise<{ field: Field; synced: boolean; error?: string }> {
    const isEdit = Boolean(fieldData.id && !fieldData.id.startsWith('fld-17'));
    let activeToken: string | null = null;
    let currentUser: any = null;
    if (typeof window !== 'undefined') {
      activeToken = localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token');
      const userStr = localStorage.getItem('krishijal_auth_user') || sessionStorage.getItem('krishijal_auth_user');
      if (userStr) {
        try { currentUser = JSON.parse(userStr); } catch { }
      }
    }

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${activeToken}`;
    }

    try {
      if (isEdit && fieldData.id) {
        const res = await fetchBackendApi(`/api/fields/${encodeURIComponent(fieldData.id)}`, {
          method: 'PUT',
          headers,
          body: JSON.stringify({
            farm_name: fieldData.farmName,
            field_name: fieldData.name,
            location: fieldData.location,
            state: fieldData.state,
            district: fieldData.district,
            village: fieldData.village,
            latitude: fieldData.latitude ?? null,
            longitude: fieldData.longitude ?? null,
            gps_latitude: fieldData.gpsLatitude ?? null,
            gps_longitude: fieldData.gpsLongitude ?? null,
            area_acres: Number(fieldData.area),
            soil_type: fieldData.soilType,
            crop_type: fieldData.cropType,
            crop_variety: fieldData.cropVariety,
            sowing_date: fieldData.sowingDate || null,
            growth_stage: fieldData.growthStage,
            moisture_threshold_min:
              fieldData.moistureThresholdMin !== undefined ? Number(fieldData.moistureThresholdMin) : undefined,
            moisture_threshold_max:
              fieldData.moistureThresholdMax !== undefined ? Number(fieldData.moistureThresholdMax) : undefined,
            sensor_type: fieldData.sensorType,
            sensor_location: fieldData.sensorLocationInField,
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          return { field: this.saveField(fieldData), synced: false, error: err.detail || `Backend HTTP ${res.status}` };
        }
        const saved = await res.json();
        const localSaved = this.saveField({ ...fieldData, id: saved.field_id });
        return { field: localSaved, synced: true };
      } else {
        const res = await fetchBackendApi('/api/fields/', {
          method: 'POST',
          headers,
          body: JSON.stringify({
            farmer_id: currentUser?.id || undefined,
            farmer_name: fieldData.farmerName || currentUser?.fullName || 'Rajesh Patel',
            mobile_number: fieldData.mobileNumber || currentUser?.mobile || '9876543210',
            email: fieldData.emailAddress || currentUser?.email || 'demo.farmer@example.com',
            farm_name: fieldData.farmName,
            field_name: fieldData.name,
            location: fieldData.location,
            state: fieldData.state || 'Karnataka',
            district: fieldData.district || 'Dharwad',
            village: fieldData.village,
            latitude: fieldData.latitude ?? null,
            longitude: fieldData.longitude ?? null,
            gps_latitude: fieldData.gpsLatitude ?? null,
            gps_longitude: fieldData.gpsLongitude ?? null,
            area_acres: Number(fieldData.area) || 2.5,
            soil_type: fieldData.soilType || 'Black Soil',
            crop_type: fieldData.cropType || 'Wheat',
            crop_variety: fieldData.cropVariety,
            sowing_date: fieldData.sowingDate || null,
            growth_stage: fieldData.growthStage || 'Vegetative',
            moisture_threshold_min:
              fieldData.moistureThresholdMin !== undefined ? Number(fieldData.moistureThresholdMin) : undefined,
            moisture_threshold_max:
              fieldData.moistureThresholdMax !== undefined ? Number(fieldData.moistureThresholdMax) : undefined,
            sensor_id: fieldData.sensorId,
            sensor_type: fieldData.sensorType,
            sensor_installation_date: fieldData.sensorInstallationDate || null,
            sensor_location: fieldData.sensorLocationInField,
          }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          return { field: this.saveField(fieldData), synced: false, error: err.detail || `Backend HTTP ${res.status}` };
        }
        const saved = await res.json();
        const localSaved = this.saveField({ ...fieldData, id: saved.field_id });
        return { field: localSaved, synced: true };
      }
    } catch {
      return { field: this.saveField(fieldData), synced: false };
    }
  },

  async deleteFieldRemote(fieldId: string): Promise<boolean> {
    this.deleteField(fieldId);
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetchBackendApi(`/api/fields/${encodeURIComponent(fieldId)}`, {
        method: 'DELETE',
        headers,
      });
      return res.ok;
    } catch {
      return false;
    }
  },

  async submitSensorReadingRemote(
    reading: Omit<SensorReadingRecord, 'id' | 'submittedAt'>
  ): Promise<{ record: SensorReadingRecord; synced: boolean; error?: string }> {
    const localDateTime = new Date(`${reading.readingDate}T${reading.readingTime}:00`);
    const isoTimestamp = Number.isNaN(localDateTime.getTime())
      ? new Date().toISOString()
      : localDateTime.toISOString();
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetchBackendApi('/api/sensors/data', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          sensor_id: reading.sensorId,
          field_id: reading.fieldId || undefined,
          soil_moisture: reading.soilMoisture,
          soil_temperature: reading.soilTemperature,
          air_temperature: reading.airTemperature,
          soil_ph: reading.soilPh,
          reading_timestamp: isoTimestamp,
          sensor_status: reading.sensorStatus,
          notes: reading.notes,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        const detail = Array.isArray(err.detail) ? err.detail.map((d: any) => d.msg).join(', ') : err.detail;
        return {
          record: this.submitSensorReading(reading),
          synced: false,
          error: detail || `Backend validation error (${res.status})`,
        };
      }
      const record = this.submitSensorReading(reading);
      return { record, synced: true };
    } catch {
      const record = this.submitSensorReading(reading);
      return { record, synced: false };
    }
  },

  async fetchWeatherForField(fieldId: string): Promise<any> {
    const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
    const headers: Record<string, string> = {};
    if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${activeToken}`;
    }
    const res = await fetchBackendApi(
      `/api/weather/current?field_id=${encodeURIComponent(fieldId)}`,
      { headers, cache: 'no-store' }
    );
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(payload?.detail || `Weather service error (HTTP ${res.status})`);
    }
    return payload;
  },

  async fetchWeatherForecastForField(fieldId: string): Promise<any> {
    const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
    const headers: Record<string, string> = {};
    if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${activeToken}`;
    }
    const res = await fetchBackendApi(
      `/api/weather/forecast?field_id=${encodeURIComponent(fieldId)}`,
      { headers, cache: 'no-store' }
    );
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(payload?.detail || `Weather forecast error (HTTP ${res.status})`);
    }
    return payload;
  },

  async fetchHistoricalSensorReadings(fieldId?: string, startDate?: string, endDate?: string): Promise<any[]> {
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      let apiPath = fieldId
        ? `/api/fields/${encodeURIComponent(fieldId)}/sensor-readings?limit=100`
        : `/api/sensors/readings?limit=100`;

      if (startDate) apiPath += `&start_date=${encodeURIComponent(startDate)}`;
      if (endDate) apiPath += `&end_date=${encodeURIComponent(endDate)}`;

      const res = await fetchBackendApi(apiPath, { headers, cache: 'no-store' });
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  async fetchLatestSensorReading(fieldId: string): Promise<any | null> {
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetchBackendApi(`/api/sensors/latest/${encodeURIComponent(fieldId)}`, {
        headers,
        cache: 'no-store',
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchMlDatasetSummary(): Promise<any | null> {
    const res = await fetchBackendApi('/api/ml/dataset/summary', { cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (res.status === 404) return null;
    if (!res.ok) {
      throw new Error(data?.detail || `ML dataset summary unavailable (HTTP ${res.status})`);
    }
    return data;
  },

  async fetchMlDatasetPreview(limit: number = 10): Promise<any[]> {
    const res = await fetchBackendApi(`/api/ml/dataset/preview?limit=${limit}`, { cache: 'no-store' });
    if (!res.ok) return [];
    const data = await res.json().catch(() => []);
    return Array.isArray(data) ? data : [];
  },

  async fetchMlModelStatus(): Promise<any | null> {
    const res = await fetchBackendApi('/api/ml/model/status', { cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || `ML model status unavailable (HTTP ${res.status})`);
    }
    return data;
  },

  async fetchMlModelMetrics(): Promise<any | null> {
    const res = await fetchBackendApi('/api/ml/model/metrics', { cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (res.status === 404) return null;
    if (!res.ok) {
      throw new Error(data?.detail || `ML metrics unavailable (HTTP ${res.status})`);
    }
    return data;
  },

  async triggerMlTraining(rebuildDataset: boolean = false): Promise<any | null> {
    const res = await fetchBackendApi(`/api/ml/train?rebuild_dataset=${rebuildDataset}`, {
      method: 'POST',
    });
    if (!res.ok) return null;
    return await res.json();
  },

  async predictIrrigation(payload: {
    field_id?: string;
    crop_type?: string;
    crop_growth_stage?: string;
    soil_type?: string;
    soil_moisture_pct?: number;
    weather_rainfall_prob_pct?: number;
  }): Promise<any> {
    const token =
      typeof window !== 'undefined'
        ? localStorage.getItem('krishijal_auth_token') ||
        sessionStorage.getItem('krishijal_auth_token') ||
        localStorage.getItem('krishijal_token') ||
        sessionStorage.getItem('krishijal_token')
        : null;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (token && !token.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const candidates: string[] = [];
    if (!USE_PROXY_ONLY && BACKEND_API_URL) {
      candidates.push(`${BACKEND_API_URL}/api/ml/predict-irrigation`);
      if (BACKEND_API_URL.includes('localhost')) {
        candidates.push(`${BACKEND_API_URL.replace('localhost', '127.0.0.1')}/api/ml/predict-irrigation`);
      }
    }
    if (typeof window !== 'undefined') {
      candidates.push('/backend-api/ml/predict-irrigation');
    } else if (USE_PROXY_ONLY) {
      candidates.push(resolveApiUrl('/api/ml/predict-irrigation'));
    }

    let res: Response | null = null;
    let lastErr: any = null;
    for (const url of candidates) {
      try {
        res = await fetch(url, {
          method: 'POST',
          headers,
          body: JSON.stringify(payload),
        });
        break;
      } catch (err) {
        lastErr = err;
      }
    }
    if (!res) {
      throw new Error(lastErr?.message || 'Unable to reach ML prediction service.');
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || `Prediction request failed (HTTP ${res.status})`);
    }
    return data;
  },

  async fetchEngineeredFeatures(fieldId: string): Promise<any> {
    const token =
      typeof window !== 'undefined'
        ? localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')
        : null;
    const headers: Record<string, string> = {};
    if (token && !token.startsWith('demo-jwt-token-')) headers['Authorization'] = `Bearer ${token}`;
    const res = await fetchBackendApi(
      `/api/ml/features/engineer?field_id=${encodeURIComponent(fieldId)}`,
      { headers, cache: 'no-store' }
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.detail || `Feature engineering failed (HTTP ${res.status})`);
    return data;
  },

  async fetchMlModelInfo(): Promise<any | null> {
    const res = await fetchBackendApi('/api/ml/model/info', { cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || `ML model info unavailable (HTTP ${res.status})`);
    }
    return data;
  },

  async fetchMlflowExperiments(): Promise<any | null> {
    const res = await fetchBackendApi('/api/ml/mlflow/experiments', { cache: 'no-store' });
    if (!res.ok) throw new Error(`MLflow experiments failed (HTTP ${res.status})`);
    return await res.json();
  },

  async fetchMlflowRuns(experimentName?: string, limit: number = 30): Promise<any> {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (experimentName && experimentName !== 'ALL') {
      qs.append('experiment_name', experimentName);
    }
    const res = await fetchBackendApi(`/api/ml/mlflow/runs?${qs.toString()}`, { cache: 'no-store' });
    if (!res.ok) throw new Error(`MLflow runs fetch failed (HTTP ${res.status})`);
    return await res.json();
  },

  async fetchMlflowRunDetail(runId: string): Promise<any> {
    const res = await fetchBackendApi(`/api/ml/mlflow/runs/${encodeURIComponent(runId)}`, {
      cache: 'no-store',
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.detail || `Run detail failed (HTTP ${res.status})`);
    return data;
  },

  async compareMlflowRuns(runIds: string[]): Promise<any> {
    const res = await fetchBackendApi(
      `/api/ml/mlflow/runs/compare?run_ids=${encodeURIComponent(runIds.join(','))}`,
      { cache: 'no-store' }
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.detail || `Run comparison failed (HTTP ${res.status})`);
    return data;
  },

  async fetchMlflowModels(): Promise<any> {
    const res = await fetchBackendApi('/api/ml/mlflow/models', { cache: 'no-store' });
    if (!res.ok) throw new Error(`MLflow models fetch failed (HTTP ${res.status})`);
    return await res.json();
  },

  async promoteMlflowModel(modelName: string, version: string, force: boolean = false): Promise<any> {
    const token =
      typeof window !== 'undefined'
        ? localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')
        : null;
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetchBackendApi('/api/ml/mlflow/models/promote', {
      method: 'POST',
      headers,
      body: JSON.stringify({ model_name: modelName, version, force }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.detail || `Promotion failed (HTTP ${res.status})`);
    return data;
  },

  async archiveMlflowModel(modelName: string, version: string): Promise<any> {
    const token =
      typeof window !== 'undefined'
        ? localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')
        : null;
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetchBackendApi('/api/ml/mlflow/models/archive', {
      method: 'POST',
      headers,
      body: JSON.stringify({ model_name: modelName, version }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.detail || `Archiving failed (HTTP ${res.status})`);
    return data;
  },

  async fetchMlRecommendations(): Promise<any | null> {
    try {
      const headers: Record<string, string> = {};
      const token =
        typeof window !== 'undefined'
          ? localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')
          : null;
      if (token && !token.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetchBackendApi('/api/ml/recommendations', {
        headers,
        cache: 'no-store',
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchHistoricalAnalytics(params?: {
    fieldId?: string;
    sensorId?: string;
    dateRange?: string;
    startDate?: string;
    endDate?: string;
    limit?: number;
  }): Promise<any | null> {
    const queryParams = new URLSearchParams();
    if (params?.fieldId && params.fieldId !== 'all') queryParams.append('field_id', params.fieldId);
    if (params?.sensorId && params.sensorId !== 'all') queryParams.append('sensor_id', params.sensorId);
    if (params?.dateRange) queryParams.append('date_range', params.dateRange);
    if (params?.startDate) queryParams.append('start_date', params.startDate);
    if (params?.endDate) queryParams.append('end_date', params.endDate);
    if (params?.limit) queryParams.append('limit', String(params.limit));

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

    const qs = queryParams.toString();
    const res = await fetchBackendApi(`/api/analytics/historical${qs ? `?${qs}` : ''}`, { headers, cache: 'no-store' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data?.detail || `Failed to load historical analytics (HTTP ${res.status})`);
    }
    return data;
  },

  async fetchRawSensorReadings(params?: {
    fieldId?: string;
    sensorId?: string;
    startDate?: string;
    endDate?: string;
    limit?: number;
  }): Promise<any[]> {
    const queryParams = new URLSearchParams();
    if (params?.fieldId && params.fieldId !== 'all') queryParams.append('field_id', params.fieldId);
    if (params?.sensorId && params.sensorId !== 'all') queryParams.append('sensor_id', params.sensorId);
    if (params?.startDate) queryParams.append('start_date', params.startDate);
    if (params?.endDate) queryParams.append('end_date', params.endDate);
    if (params?.limit) queryParams.append('limit', String(params.limit));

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

    const qs = queryParams.toString();
    const res = await fetchBackendApi(`/api/sensors/readings${qs ? `?${qs}` : ''}`, { headers, cache: 'no-store' });
    const data = await res.json().catch(() => []);
    if (!res.ok) {
      throw new Error((data as any)?.detail || `Failed to load sensor readings (HTTP ${res.status})`);
    }
    return Array.isArray(data) ? data : [];
  },
};


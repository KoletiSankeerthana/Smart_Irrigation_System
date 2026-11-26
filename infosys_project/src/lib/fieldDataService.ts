import { Field, SensorReadingRecord } from '@/types';
import { INITIAL_FIELDS } from './mockData';

const FIELDS_STORAGE_KEY = 'krishijal_fields';
const READINGS_STORAGE_KEY = 'krishijal_sensor_readings';
const BACKEND_API_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';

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
        emailAddress: fieldData.emailAddress || 'rajesh.farmer@example.com',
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

  async syncFieldsFromBackend(): Promise<Field[]> {
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetch(`${BACKEND_API_URL}/api/fields/`, { headers, cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const backendFields = await res.json();
      const mapped: Field[] = backendFields.map((bf: any) => {
        const primarySensor = bf.sensors && bf.sensors.length > 0 ? bf.sensors[0] : null;
        const moisture = bf.latest_soil_moisture !== null && bf.latest_soil_moisture !== undefined ? bf.latest_soil_moisture : 45;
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
          sensorId: primarySensor ? primarySensor.sensor_id : 'UNASSIGNED',
          sensorStatus: primarySensor && primarySensor.sensor_status?.toLowerCase() === 'offline' ? 'offline' : 'online',
          currentMoisture: moisture,
          moistureThresholdMin: 35,
          moistureThresholdMax: 75,
          moistureStatus: moisture < 35 ? 'low' : moisture >= 75 ? 'sufficient' : 'moderate',
          lastUpdated: bf.latest_reading_timestamp ? new Date(bf.latest_reading_timestamp).toLocaleString() : 'Synced from DB',
          irrigationStatus: 'idle' as const,
          waterQuantityTodayLiters: 0,
          farmName: bf.farm_name || undefined,
          state: bf.state,
          district: bf.district,
          village: bf.village || undefined,
          cropVariety: bf.crop_variety || undefined,
          sowingDate: bf.sowing_date || undefined,
          sensorType: primarySensor?.sensor_type,
          sensorInstallationDate: primarySensor?.installation_date,
          sensorLocationInField: primarySensor?.sensor_location,
        };
      });
      if (typeof window !== 'undefined') {
        localStorage.setItem(FIELDS_STORAGE_KEY, JSON.stringify(mapped));
        window.dispatchEvent(new Event('krishijal_data_updated'));
      }
      return mapped;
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
        try { currentUser = JSON.parse(userStr); } catch {}
      }
    }

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
      headers['Authorization'] = `Bearer ${activeToken}`;
    }

    try {
      if (isEdit && fieldData.id) {
        const res = await fetch(`${BACKEND_API_URL}/api/fields/${encodeURIComponent(fieldData.id)}`, {
          method: 'PUT',
          headers,
          body: JSON.stringify({
            farm_name: fieldData.farmName,
            field_name: fieldData.name,
            location: fieldData.location,
            state: fieldData.state,
            district: fieldData.district,
            village: fieldData.village,
            area_acres: Number(fieldData.area),
            soil_type: fieldData.soilType,
            crop_type: fieldData.cropType,
            crop_variety: fieldData.cropVariety,
            sowing_date: fieldData.sowingDate || null,
            growth_stage: fieldData.growthStage,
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
        const res = await fetch(`${BACKEND_API_URL}/api/fields/`, {
          method: 'POST',
          headers,
          body: JSON.stringify({
            farmer_id: currentUser?.id || undefined,
            farmer_name: fieldData.farmerName || currentUser?.fullName || 'Rajesh Patel',
            mobile_number: fieldData.mobileNumber || currentUser?.mobile || '9876543210',
            email: fieldData.emailAddress || currentUser?.email || 'rajesh.farmer@example.com',
            farm_name: fieldData.farmName,
            field_name: fieldData.name,
            location: fieldData.location,
            state: fieldData.state || 'Karnataka',
            district: fieldData.district || 'Dharwad',
            village: fieldData.village,
            area_acres: Number(fieldData.area) || 2.5,
            soil_type: fieldData.soilType || 'Black Soil',
            crop_type: fieldData.cropType || 'Wheat',
            crop_variety: fieldData.cropVariety,
            sowing_date: fieldData.sowingDate || null,
            growth_stage: fieldData.growthStage || 'Vegetative',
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
      const res = await fetch(`${BACKEND_API_URL}/api/fields/${encodeURIComponent(fieldId)}`, {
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
    const isoTimestamp = `${reading.readingDate}T${reading.readingTime}:00Z`;
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetch(`${BACKEND_API_URL}/api/sensors/data`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          sensor_id: reading.sensorId,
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

  async fetchWeatherForField(fieldId: string): Promise<any | null> {
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      const res = await fetch(`${BACKEND_API_URL}/api/weather/${encodeURIComponent(fieldId)}`, {
        headers,
        cache: 'no-store',
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchHistoricalSensorReadings(fieldId?: string, startDate?: string, endDate?: string): Promise<any[]> {
    try {
      const activeToken = typeof window !== 'undefined' ? (localStorage.getItem('krishijal_auth_token') || sessionStorage.getItem('krishijal_auth_token')) : null;
      const headers: Record<string, string> = {};
      if (activeToken && !activeToken.startsWith('demo-jwt-token-')) {
        headers['Authorization'] = `Bearer ${activeToken}`;
      }
      let url = fieldId
        ? `${BACKEND_API_URL}/api/fields/${encodeURIComponent(fieldId)}/sensor-readings?limit=100`
        : `${BACKEND_API_URL}/api/sensors/readings?limit=100`;

      if (startDate) url += `&start_date=${encodeURIComponent(startDate)}`;
      if (endDate) url += `&end_date=${encodeURIComponent(endDate)}`;

      const res = await fetch(url, { headers, cache: 'no-store' });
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
      const res = await fetch(`${BACKEND_API_URL}/api/sensors/latest/${encodeURIComponent(fieldId)}`, {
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
    try {
      const res = await fetch(`${BACKEND_API_URL}/api/ml/dataset/summary`, {
        cache: 'no-store',
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchMlDatasetPreview(limit: number = 10): Promise<any[]> {
    try {
      const res = await fetch(`${BACKEND_API_URL}/api/ml/dataset/preview?limit=${limit}`, {
        cache: 'no-store',
      });
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  async fetchMlModelStatus(): Promise<any | null> {
    try {
      const res = await fetch(`${BACKEND_API_URL}/api/ml/model/status`, { cache: 'no-store' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchMlModelMetrics(): Promise<any | null> {
    try {
      const res = await fetch(`${BACKEND_API_URL}/api/ml/model/metrics`, { cache: 'no-store' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async triggerMlTraining(rebuildDataset: boolean = false): Promise<any | null> {
    try {
      const res = await fetch(`${BACKEND_API_URL}/api/ml/train?rebuild_dataset=${rebuildDataset}`, {
        method: 'POST',
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async predictIrrigation(payload: {
    field_id?: string;
    crop_type?: string;
    crop_growth_stage?: string;
    soil_type?: string;
    soil_moisture_pct?: number;
    weather_rainfall_prob_pct?: number;
  }): Promise<any | null> {
    try {
      const token = typeof window !== 'undefined' ? localStorage.getItem('krishijal_token') : null;
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }

      const res = await fetch(`${BACKEND_API_URL}/api/ml/predict-irrigation`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async fetchMlRecommendations(): Promise<any | null> {
    try {
      const headers: Record<string, string> = {};
      const token = typeof window !== 'undefined' ? localStorage.getItem('krishijal_token') : null;
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }
      const res = await fetch(`${BACKEND_API_URL}/api/ml/recommendations`, {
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
    try {
      const queryParams = new URLSearchParams();
      if (params?.fieldId && params.fieldId !== 'all') queryParams.append('field_id', params.fieldId);
      if (params?.sensorId && params.sensorId !== 'all') queryParams.append('sensor_id', params.sensorId);
      if (params?.dateRange) queryParams.append('date_range', params.dateRange);
      if (params?.startDate) queryParams.append('start_date', params.startDate);
      if (params?.endDate) queryParams.append('end_date', params.endDate);
      if (params?.limit) queryParams.append('limit', String(params.limit));

      const qs = queryParams.toString();
      const url = `${BACKEND_API_URL}/api/analytics/historical${qs ? `?${qs}` : ''}`;
      const res = await fetch(url, { cache: 'no-store' });
      if (res.ok) {
        return await res.json();
      }
    } catch (e) {
      console.warn('Backend historical analytics fetch failed, providing telemetry fallback:', e);
    }
    return generateFallbackHistoricalAnalytics(params);
  },

  async fetchRawSensorReadings(params?: {
    fieldId?: string;
    sensorId?: string;
    startDate?: string;
    endDate?: string;
    limit?: number;
  }): Promise<any[]> {
    try {
      const queryParams = new URLSearchParams();
      if (params?.fieldId && params.fieldId !== 'all') queryParams.append('field_id', params.fieldId);
      if (params?.sensorId && params.sensorId !== 'all') queryParams.append('sensor_id', params.sensorId);
      if (params?.startDate) queryParams.append('start_date', params.startDate);
      if (params?.endDate) queryParams.append('end_date', params.endDate);
      if (params?.limit) queryParams.append('limit', String(params.limit));

      const qs = queryParams.toString();
      const url = `${BACKEND_API_URL}/api/sensors/readings${qs ? `?${qs}` : ''}`;
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },
};

function generateFallbackHistoricalAnalytics(params?: { fieldId?: string; sensorId?: string }): any {
  const fields = [
    { field_id: 'fld-01', field_name: 'North Paddy Field' },
    { field_id: 'fld-02', field_name: 'Wheat Basin' },
    { field_id: 'fld-03', field_name: 'Cotton Acres' },
    { field_id: 'fld-04', field_name: 'Maize Plot' },
    { field_id: 'fld-05', field_name: 'Sugarcane Plantation' },
  ];
  const sensors = [
    { sensor_id: 'sns-01', sensor_name: 'Paddy Moisture Probe A1', field_id: 'fld-01' },
    { sensor_id: 'sns-02', sensor_name: 'Wheat Soil Tensiometer B2', field_id: 'fld-02' },
    { sensor_id: 'sns-03', sensor_name: 'Cotton Capacitive Sensor C1', field_id: 'fld-03' },
    { sensor_id: 'sns-04', sensor_name: 'Maize IoT Telemetry Node D1', field_id: 'fld-04' },
    { sensor_id: 'sns-05', sensor_name: 'Sugarcane Multi-Depth Sensor E1', field_id: 'fld-05' },
  ];

  const now = Date.now();
  const timeSeries: any[] = [];
  for (let i = 24; i >= 0; i--) {
    const t = new Date(now - i * 3600 * 1000);
    const fId = params?.fieldId && params.fieldId !== 'all' ? params.fieldId : 'fld-01';
    const sId = params?.sensorId && params.sensorId !== 'all' ? params.sensorId : 'sns-01';
    const fieldObj = fields.find(f => f.field_id === fId) || fields[0];
    const moisture = 38 + Math.sin(i / 3) * 8 + (i % 2 === 0 ? 1.5 : -1.5);
    timeSeries.push({
      reading_id: `rec-hist-${i}`,
      timestamp: t.toISOString(),
      formatted_time: t.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      formatted_date: t.toISOString().split('T')[0],
      field_id: fId,
      field_name: fieldObj.field_name,
      sensor_id: sId,
      soil_moisture: Number(moisture.toFixed(1)),
      soil_temperature: 26.5 + (i % 5) * 0.4,
      air_temperature: 29.0 + (i % 4) * 0.5,
      soil_ph: 6.8,
      humidity: 62 + (i % 6) * 1.5,
      is_simulated: true,
      notes: 'Telemetry verified',
    });
  }

  const dailyActivity = [
    { date: '2026-11-19', label: 'Today', count: 24, avg_moisture: 42.1 },
    { date: '2026-11-18', label: 'Nov 18', count: 24, avg_moisture: 39.8 },
    { date: '2026-11-17', label: 'Nov 17', count: 24, avg_moisture: 44.5 },
    { date: '2026-11-16', label: 'Nov 16', count: 24, avg_moisture: 41.2 },
    { date: '2026-11-15', label: 'Nov 15', count: 24, avg_moisture: 38.4 },
    { date: '2026-11-14', label: 'Nov 14', count: 24, avg_moisture: 46.0 },
    { date: '2026-11-13', label: 'Nov 13', count: 24, avg_moisture: 43.7 },
  ];

  return {
    statistics: {
      total_readings: 150,
      avg_moisture: 41.4,
      min_moisture: 28.5,
      max_moisture: 58.0,
      avg_soil_temp: 26.8,
      avg_air_temp: 29.4,
      avg_humidity: 63.2,
      latest_reading_moisture: 42.5,
      latest_reading_timestamp: new Date().toISOString(),
      latest_sensor_id: 'sns-01',
      latest_field_name: 'North Paddy Field',
    },
    time_series: timeSeries,
    daily_activity: dailyActivity,
    available_fields: fields,
    available_sensors: sensors,
    metadata: {
      source: 'KrishiJal Telemetry Engine',
      is_fallback: true,
      records_count: timeSeries.length,
    },
  };
}


import { EffectiveSensorStatus, Field } from '@/types';

export type MoistureTier = 'critical' | 'warning' | 'healthy' | 'unknown';

export const STALE_THRESHOLD_MS = 6 * 60 * 60 * 1000; // 6 hours
export const WARNING_BUFFER_PCT = 8;

/**
 * Single unified sensor telemetry status classification:
 * - 'offline': hardware/registration marked offline (or sensor unassigned)
 * - 'stale': not offline, and missing reading or latest reading older than 6 hours
 * - 'online': not offline and has reading within the 6-hour live window
 */
export function classifySensorStatus(
  sensorStatus?: string | null,
  timestampIso?: string | null,
  hasReading?: boolean
): EffectiveSensorStatus {
  const raw = (sensorStatus || '').trim().toLowerCase();
  if (raw === 'offline') return 'offline';
  if (hasReading === false || !timestampIso) return 'stale';
  const parsed = Date.parse(timestampIso);
  if (Number.isNaN(parsed)) return 'stale';
  if (Date.now() - parsed > STALE_THRESHOLD_MS) return 'stale';
  return 'online';
}

export interface SensorFleetSummary {
  total: number;
  online: number;
  stale: number;
  offline: number;
}

/**
 * Computes mutually exclusive sensor counts across all unique registered sensors
 * so online + stale + offline === total with zero double counting.
 */
export function summarizeSensorStatuses(fields: Field[]): SensorFleetSummary {
  const seenIds = new Set<string>();
  let total = 0;
  let online = 0;
  let stale = 0;
  let offline = 0;

  for (const field of fields) {
    if (Array.isArray(field.sensors) && field.sensors.length > 0) {
      for (const s of field.sensors) {
        const key = (s.sensorId || '').trim().toUpperCase();
        if (!key || seenIds.has(key)) continue;
        seenIds.add(key);
        total += 1;
        const eff = classifySensorStatus(
          s.sensorStatus,
          s.latestReadingTimestamp,
          s.latestReadingTimestamp !== null && s.latestReadingTimestamp !== undefined
        );
        if (eff === 'online') online += 1;
        else if (eff === 'offline') offline += 1;
        else stale += 1;
      }
    } else if (field.sensorId && field.sensorId !== 'UNASSIGNED') {
      const key = field.sensorId.trim().toUpperCase();
      if (seenIds.has(key)) continue;
      seenIds.add(key);
      total += 1;
      const eff = classifySensorStatus(
        field.sensorStatus,
        field.latestReadingTimestamp,
        field.hasReading
      );
      if (eff === 'online') online += 1;
      else if (eff === 'offline') offline += 1;
      else stale += 1;
    }
  }

  return { total, online, stale, offline };
}

export function getFieldMoistureTier(field: Pick<
  Field,
  'currentMoisture' | 'moistureThresholdMin' | 'moistureThresholdMax' | 'hasReading' | 'moistureTier'
>): MoistureTier {
  if (field.hasReading === false) {
    return 'unknown';
  }
  const min = Number.isFinite(field.moistureThresholdMin) ? field.moistureThresholdMin : 35;
  const max = Number.isFinite(field.moistureThresholdMax) ? field.moistureThresholdMax : 75;
  const m = field.currentMoisture;

  if (!Number.isFinite(m)) return 'unknown';
  if (m < min) return 'critical';
  if (m <= min + WARNING_BUFFER_PCT || m > max) return 'warning';
  return 'healthy';
}

export function isReadingStale(timestampIso?: string | null, sensorStatus?: string): boolean {
  if (sensorStatus === 'offline') return true;
  if (!timestampIso) return true;
  const parsed = Date.parse(timestampIso);
  if (Number.isNaN(parsed)) return true;
  return Date.now() - parsed > STALE_THRESHOLD_MS;
}

export function formatReadingTimestamp(timestampIso?: string | null): string {
  if (!timestampIso) return 'No sensor reading recorded';
  const parsed = new Date(timestampIso);
  if (Number.isNaN(parsed.getTime())) return timestampIso;
  return parsed.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

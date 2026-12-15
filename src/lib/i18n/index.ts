import { LanguageCode } from '@/types';
import { AppTranslations, SUPPORTED_LANGUAGES } from './types';
import { en } from './en';
import { hi } from './hi';
import { kn } from './kn';

export { SUPPORTED_LANGUAGES };
export type { AppTranslations };

export const LANGUAGE_STORAGE_KEY = 'krishijal_language';
export const DEFAULT_LANGUAGE: LanguageCode = 'en';

export const DICTIONARIES: Record<LanguageCode, AppTranslations> = {
  en,
  hi,
  kn,
};

export function normalizeLanguage(raw?: string | null): LanguageCode {
  if (raw === 'hi' || raw === 'kn' || raw === 'en') return raw;
  return DEFAULT_LANGUAGE;
}

export function getTranslations(lang?: LanguageCode | null): AppTranslations {
  return DICTIONARIES[normalizeLanguage(lang)] || DICTIONARIES.en;
}

const CROP_LABELS: Record<string, Record<LanguageCode, string>> = {
  rice: { en: 'Rice', hi: 'धान (चावल)', kn: 'ಭತ್ತ' },
  paddy: { en: 'Paddy', hi: 'धान', kn: 'ಭತ್ತ' },
  wheat: { en: 'Wheat', hi: 'गेहूँ', kn: 'ಗೋಧಿ' },
  cotton: { en: 'Cotton', hi: 'कपास', kn: 'ಹತ್ತಿ' },
  tomato: { en: 'Tomato', hi: 'टमाटर', kn: 'ಟೊಮೆಟೊ' },
  sugarcane: { en: 'Sugarcane', hi: 'गन्ना', kn: 'ಕಬ್ಬು' },
  maize: { en: 'Maize', hi: 'मक्का', kn: 'ಮೆಕ್ಕೆಜೋಳ' },
  corn: { en: 'Corn', hi: 'मक्का', kn: 'ಮೆಕ್ಕೆಜೋಳ' },
};

const GROWTH_STAGE_LABELS: Record<string, Record<LanguageCode, string>> = {
  seedling: { en: 'Seedling', hi: 'अंकुर / पौध अवस्था', kn: 'ಸಸಿ ಹಂತ' },
  germination: { en: 'Germination', hi: 'अंकुरण अवस्था', kn: 'ಮೊಳಕೆಯೊಡೆಯುವ ಹಂತ' },
  vegetative: { en: 'Vegetative', hi: 'वानस्पतिक वृद्धि', kn: 'ಬೆಳವಣಿಗೆ ಹಂತ' },
  flowering: { en: 'Flowering', hi: 'फूल अवस्था', kn: 'ಹೂಬಿಡುವ ಹಂತ' },
  'yield formation': { en: 'Yield Formation', hi: 'दाना / फल बनना', kn: 'ಇಳುವರಿ ರಚನೆ ಹಂತ' },
  maturity: { en: 'Maturity', hi: 'पकने की अवस्था', kn: 'ಪಕ್ವತಾ ಹಂತ' },
  'ripening / maturity': { en: 'Ripening / Maturity', hi: 'पकाव अवस्था', kn: 'ಕೊಯ್ಲು ಹಂತ' },
};

const SOIL_LABELS: Record<string, Record<LanguageCode, string>> = {
  clay: { en: 'Clay', hi: 'चिकनी मिट्टी', kn: 'ಜೇಡಿ ಮಣ್ಣು' },
  sandy: { en: 'Sandy', hi: 'बलुई मिट्टी', kn: 'ಮರಳು ಮಣ್ಣು' },
  loamy: { en: 'Loamy', hi: 'दोमट मिट्टी', kn: 'ಗೋಡು ಮಣ್ಣು' },
  'black soil': { en: 'Black Soil', hi: 'काली मिट्टी', kn: 'ಕಪ್ಪು ಮಣ್ಣು' },
  'black cotton soil': { en: 'Black Cotton Soil', hi: 'काली कपास मिट्टी', kn: 'ಕಪ್ಪು ಹತ್ತಿ ಮಣ್ಣು' },
  'red soil': { en: 'Red Soil', hi: 'लाल मिट्टी', kn: 'ಕೆಂಪು ಮಣ್ಣು' },
  'alluvial soil': { en: 'Alluvial Soil', hi: 'जलोढ़ मिट्टी', kn: 'ಮೆಕ್ಕಲು ಮಣ್ಣು' },
  'laterite soil': { en: 'Laterite Soil', hi: 'लैटेराइट मिट्टी', kn: 'ಜಂಬಿಟ್ಟಿಗೆ ಮಣ್ಣು' },
  'sandy loam': { en: 'Sandy Loam', hi: 'बलुई दोमट', kn: 'ಮರಳು ಮಿಶ್ರಿತ ಗೋಡು' },
  'clay loam': { en: 'Clay Loam', hi: 'चिकनी दोमट', kn: 'ಜೇಡಿ ಮಿಶ್ರಿತ ಗೋಡು' },
};

export function localizeCropName(crop: string, lang: LanguageCode): string {
  if (lang === 'en' || !crop) return crop;
  const lower = crop.toLowerCase();
  for (const [key, map] of Object.entries(CROP_LABELS)) {
    if (lower === key || lower.startsWith(`${key} `) || lower.includes(key)) {
      return lower === key ? map[lang] : `${map[lang]} (${crop})`;
    }
  }
  return crop;
}

export function localizeGrowthStage(stage: string, lang: LanguageCode): string {
  if (lang === 'en' || !stage) return stage;
  return GROWTH_STAGE_LABELS[stage.trim().toLowerCase()]?.[lang] || stage;
}

export function localizeSoilType(soil: string, lang: LanguageCode): string {
  if (lang === 'en' || !soil) return soil;
  return SOIL_LABELS[soil.trim().toLowerCase()]?.[lang] || soil;
}

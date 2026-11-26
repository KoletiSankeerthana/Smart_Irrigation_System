import { LanguageCode } from '../types';

export interface TranslationDictionary {
  appName: string;
  appTagline: string;
  dashboard: string;
  myFields: string;
  soilMonitoring: string;
  weather: string;
  irrigationSchedule: string;
  alerts: string;
  history: string;
  reports: string;
  aiAssistant: string;
  settings: string;
  logout: string;
  welcome: string;
  demoDataBadge: string;
  totalFields: string;
  activeSensors: string;
  irrigationRequired: string;
  waterUsageToday: string;
  waterSavedWeek: string;
  quickIrrigate: string;
  moistureStatus: {
    low: string;
    moderate: string;
    sufficient: string;
    excess: string;
  };
  actions: {
    add: string;
    edit: string;
    delete: string;
    cancel: string;
    save: string;
    refresh: string;
    startIrrigation: string;
    stopIrrigation: string;
  };
}

export const TRANSLATIONS: Record<LanguageCode, TranslationDictionary> = {
  en: {
    appName: 'KrishiJal AI',
    appTagline: 'Smart Irrigation & Crop Optimization System',
    dashboard: 'Dashboard',
    myFields: 'My Fields',
    soilMonitoring: 'Soil Monitoring',
    weather: 'Weather Forecast',
    irrigationSchedule: 'Irrigation Schedule',
    alerts: 'Alerts & Notifications',
    history: 'Irrigation History',
    reports: 'Reports & Analytics',
    aiAssistant: 'KrishiJal AI Assistant',
    settings: 'Settings',
    logout: 'Logout',
    welcome: 'Welcome back',
    demoDataBadge: 'Demo Mode (Simulated AI & Sensors)',
    totalFields: 'Total Registered Fields',
    activeSensors: 'Active Sensors Online',
    irrigationRequired: 'Fields Needing Water',
    waterUsageToday: "Today's Water Consumption",
    waterSavedWeek: 'Water Saved This Week',
    quickIrrigate: 'Irrigate Now',
    moistureStatus: {
      low: 'Low (Action Needed)',
      moderate: 'Moderate (Adequate)',
      sufficient: 'Optimal (Sufficient)',
      excess: 'Excess (Waterlogged)',
    },
    actions: {
      add: 'Add Field',
      edit: 'Edit Field',
      delete: 'Delete',
      cancel: 'Cancel',
      save: 'Save Changes',
      refresh: 'Refresh Telemetry',
      startIrrigation: 'Start Water Pump',
      stopIrrigation: 'Stop Water Pump',
    }
  },
  hi: {
    appName: 'कृषिजल AI',
    appTagline: 'स्मार्ट सिंचाई और फसल जल प्रबंधन प्रणाली',
    dashboard: 'डैशबोर्ड',
    myFields: 'मेरे खेत',
    soilMonitoring: 'मृदा नमी निगरानी',
    weather: 'मौसम पूर्वानुमान',
    irrigationSchedule: 'सिंचाई कार्यक्रम',
    alerts: 'अलर्ट और सूचनाएं',
    history: 'सिंचाई इतिहास',
    reports: 'रिपोर्ट और बचत',
    aiAssistant: 'कृषिजल AI सहायक',
    settings: 'सेटिंग्स',
    logout: 'लॉगआउट',
    welcome: 'नमस्ते किसान मित्र',
    demoDataBadge: 'डेमो मोड (सेंसर डेटा)',
    totalFields: 'कुल पंजीकृत खेत',
    activeSensors: 'सक्रिय सेंसर ऑनलाइन',
    irrigationRequired: 'सिंचाई की आवश्यकता वाले खेत',
    waterUsageToday: 'आज का जल उपयोग',
    waterSavedWeek: 'इस सप्ताह जल बचत',
    quickIrrigate: 'सिंचाई चालू करें',
    moistureStatus: {
      low: 'कम नमी (पानी चाहिए)',
      moderate: 'मध्यम (संतोषजनक)',
      sufficient: 'पर्याप्त (उत्कृष्ट)',
      excess: 'अधिक नमी (जलभराव)',
    },
    actions: {
      add: 'नया खेत जोड़ें',
      edit: 'संपादित करें',
      delete: 'हटाएं',
      cancel: 'रद्द करें',
      save: 'सहेजें',
      refresh: 'रीफ्रेश करें',
      startIrrigation: 'मोटर पंप चालू करें',
      stopIrrigation: 'मोटर पंप बंद करें',
    }
  },
  kn: {
    appName: 'ಕೃಷಿಜಲ AI',
    appTagline: 'ಬುದ್ಧಿವಂತ ನೀರಾವರಿ ಮತ್ತು ಬೆಳೆ ನಿರ್ವಹಣಾ ವ್ಯವಸ್ಥೆ',
    dashboard: 'ಡ್ಯಾಶ್‌ಬೋರ್ಡ್',
    myFields: 'ನನ್ನ ಜಮೀನುಗಳು',
    soilMonitoring: 'ಮಣ್ಣಿನ ತೇವಾಂಶ ಮೇಲ್ವಿಚಾರಣೆ',
    weather: 'ಹವಾಮಾನ ಮುನ್ಸೂಚನೆ',
    irrigationSchedule: 'ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿ',
    alerts: 'ಎಚ್ಚರಿಕೆ ಮತ್ತು ಸೂಚನೆಗಳು',
    history: 'ನೀರಾವರಿ ಇತಿಹಾಸ',
    reports: 'ವರದಿಗಳು ಮತ್ತು ವಿಶ್ಲೇಷಣೆ',
    aiAssistant: 'ಕೃಷಿಜಲ AI ಸಹಾಯಕ',
    settings: 'ಸೆಟ್ಟಿಂಗ್‌ಗಳು',
    logout: 'ನಿರ್ಗಮಿಸಿ (Logout)',
    welcome: 'ನಮಸ್ಕಾರ ರೈತ ಬಾಂಧವರೇ',
    demoDataBadge: 'ಡೆಮೊ ಮೋಡ್ (ಸೆನ್ಸರ್ ಡೇಟಾ)',
    totalFields: 'ಒಟ್ಟು ನೋಂದಾಯಿತ ಜಮೀನುಗಳು',
    activeSensors: 'ಸಕ್ರಿಯ ಸೆನ್ಸರ್‌ಗಳು',
    irrigationRequired: 'ನೀರು ಬೇಕಾದ ಜಮೀನುಗಳು',
    waterUsageToday: 'ಇಂದಿನ ನೀರಿನ ಬಳಕೆ',
    waterSavedWeek: 'ಈ ವಾರ ಉಳಿಸಿದ ನೀರು',
    quickIrrigate: 'ಈಗಲೇ ನೀರು ಹರಿಸಿ',
    moistureStatus: {
      low: 'ಕಡಿಮೆ ತೇವಾಂಶ (ನೀರು ಅಗತ್ಯ)',
      moderate: 'ಮಧ್ಯಮ ತೇವಾಂಶ',
      sufficient: 'ಸೂಕ್ತ ತೇವಾಂಶ',
      excess: 'ಅತಿಯಾದ ನೀರು',
    },
    actions: {
      add: 'ಹೊಸ ಜಮೀನು ಸೇರಿಸಿ',
      edit: 'ತಿದ್ದುಪಡಿ ಮಾಡಿ',
      delete: 'ತೆಗೆದುಹಾಕಿ',
      cancel: 'ರದ್ದುಮಾಡಿ',
      save: 'ಉಳಿಸಿ',
      refresh: 'ನವೀಕರಿಸಿ',
      startIrrigation: 'ಪಂಪ್ ಪ್ರಾರಂಭಿಸಿ',
      stopIrrigation: 'ಪಂಪ್ ನಿಲ್ಲಿಸಿ',
    }
  }
};


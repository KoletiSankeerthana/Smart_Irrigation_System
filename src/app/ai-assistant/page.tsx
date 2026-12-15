'use client';

import React, { useState, useEffect, useRef, useMemo } from 'react';
import Link from 'next/link';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { 
  Bot, 
  Send, 
  Sparkles, 
  Cpu, 
  Radio, 
  Droplet, 
  AlertCircle, 
  RotateCcw, 
  Layers, 
  Sprout, 
  Info,
  CheckCircle2,
  HelpCircle,
  CloudRain,
  Activity,
  AlertTriangle,
  RefreshCw,
  Plus,
  Trash2,
  Edit3,
  Check,
  Copy,
  PanelLeftClose,
  PanelLeft,
  Search,
  MessageSquare,
  ArrowUp,
  X,
  User as UserIcon,
  ChevronDown,
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Play,
  Pause,
  Square,
  Globe,
  Loader2,
  Languages
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { AIChatMessage, AIHealthStatus, Field } from '@/types';
import { MarkdownRenderer } from '@/components/common/MarkdownRenderer';

interface ChatSession {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: AIChatMessage[];
}

type LanguageCode = 'auto' | 'en' | 'hi' | 'kn' | 'te';

interface LanguageOption {
  code: LanguageCode;
  label: string;
  nativeLabel: string;
  flag: string;
  speechCode: string;
}

const LANGUAGES: LanguageOption[] = [
  { code: 'auto', label: 'Auto Detect', nativeLabel: 'Auto (ಕನ್ನಡ / हिन्दी / En)', flag: '🌐', speechCode: 'en-IN' },
  { code: 'hi', label: 'Hindi', nativeLabel: 'हिन्दी (Hindi)', flag: '🇮🇳', speechCode: 'hi-IN' },
  { code: 'kn', label: 'Kannada', nativeLabel: 'ಕನ್ನಡ (Kannada)', flag: '🌾', speechCode: 'kn-IN' },
  { code: 'te', label: 'Telugu', nativeLabel: 'తెలుగు (Telugu)', flag: '🌱', speechCode: 'te-IN' },
  { code: 'en', label: 'English', nativeLabel: 'English (India)', flag: '🇬🇧', speechCode: 'en-IN' },
];

const MULTILINGUAL_PROMPTS: Record<string, { title: string; subtitle: string; prompt: string }[]> = {
  en: [
    {
      title: "🌾 List all my fields",
      subtitle: "Check live moisture levels and status across every registered plot",
      prompt: "list out all the fields in my dashboard and check their soil moisture",
    },
    {
      title: "💧 Irrigation recommendation",
      subtitle: "Calculate exact water need based on current soil and weather",
      prompt: "Does my crop need irrigation today based on sensor telemetry and weather?",
    },
    {
      title: "📊 Field comparison",
      subtitle: "Identify which crop zone requires immediate watering priority",
      prompt: "Which of my fields needs water the most? Compare soil moisture levels.",
    },
    {
      title: "🌦️ Weather & rainfall impact",
      subtitle: "Analyze upcoming 72-hour forecast to avoid unnecessary pumping",
      prompt: "Will it rain tomorrow and how will rainfall affect my irrigation schedule?",
    },
  ],
  hi: [
    {
      title: "🌾 मेरे सभी खेत दिखाओ",
      subtitle: "प्रत्येक पंजीकृत खेत में मिट्टी की नमी व स्थिति जांचें",
      prompt: "मेरे सभी खेतों की सूची दिखाओ और उनकी नमी का स्तर बताओ",
    },
    {
      title: "💧 सिंचाई की सिफ़ारिश",
      subtitle: "मौसम और नमी के आधार पर पानी की सही मात्रा जानें",
      prompt: "क्या आज मेरे धान के खेत को पानी देने की जरूरत है?",
    },
    {
      title: "📊 खेतों में नमी की तुलना",
      subtitle: "जानें किस खेत को सबसे पहले पानी की आवश्यकता है",
      prompt: "किस खेत को सबसे ज्यादा पानी चाहिए? खेतों की तुलना करो।",
    },
    {
      title: "🌦️ बारिश व मौसम पूर्वानुमान",
      subtitle: "आने वाले मौसम की रिपोर्ट देखकर पंपिंग का सही समय तय करें",
      prompt: "क्या कल बारिश होगी? मौसम का सिंचाई पर क्या असर होगा?",
    },
  ],
  kn: [
    {
      title: "🌾 ನನ್ನ ಎಲ್ಲಾ ಜಮೀನುಗಳು",
      subtitle: "ನೋಂದಾಯಿತ ಎಲ್ಲಾ ಜಮೀನುಗಳ ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ಸ್ಥಿತಿಯನ್ನು ಪರಿಶೀಲಿಸಿ",
      prompt: "ನನ್ನ ಎಲ್ಲಾ ಜಮೀನುಗಳ ಪಟ್ಟಿ ಮತ್ತು ಅವುಗಳ ಮಣ್ಣಿನ ತೇವಾಂಶದ ಮಟ್ಟವನ್ನು ತಿಳಿಸಿ",
    },
    {
      title: "💧 ನೀರಾವರಿ ಶಿಫಾರಸು",
      subtitle: "ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ಹವಾಮಾನದ ಆಧಾರದ ಮೇಲೆ ನೀರಿನ ಅಗತ್ಯವನ್ನು ಲೆಕ್ಕಹಾಕಿ",
      prompt: "ಇಂದು ನನ್ನ ಬೆಳೆಗೆ ನೀರು ಹರಿಸುವ ಅಗತ್ಯವಿದೆಯೇ?",
    },
    {
      title: "📊 ಜಮೀನುಗಳ ಹೋಲಿಕೆ",
      subtitle: "ಯಾವ ಜಮೀನಿಗೆ ತಕ್ಷಣ ನೀರಾವರಿ ಅಗತ್ಯವಿದೆ ಎಂದು ತಿಳಿಯಿರಿ",
      prompt: "ಯಾವ ಜಮೀನಿಗೆ ಹೆಚ್ಚು ನೀರು ಬೇಕಾಗಿದೆ? ತೇವಾಂಶದ ಮಟ್ಟವನ್ನು ಹೋಲಿಸಿ.",
    },
    {
      title: "🌦️ ಮಳೆ ಮತ್ತು ಹವಾಮಾನ ಮುನ್ಸೂಚನೆ",
      subtitle: "ಮುಂದಿನ ಮಳೆ ಮುನ್ಸೂಚನೆ ನೋಡಿ ಅನಾವಶ್ಯಕ ಪಂಪ್ ಚಾಲನೆ ತಪ್ಪಿಸಿ",
      prompt: "ನಾಳೆ ಮಳೆಯಾಗುತ್ತದೆಯೇ? ಹವಾಮಾನವು ನನ್ನ ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿಯ ಮೇಲೆ ಹೇಗೆ ಪರಿಣಾಮ ಬೀರುತ್ತದೆ?",
    },
  ],
  te: [
    {
      title: "🌾 నా పొలాల జాబితా",
      subtitle: "నమోదైన అన్ని పొలాల ప్రస్తుత నేల తేమ వివరాలు చూడండి",
      prompt: "నా పొలాల వివరాలు చూపించు మరియు వాటి నేల తేమ ఎంత ఉందో చెప్పు",
    },
    {
      title: "💧 నీటిపారుదల సిఫార్సు",
      subtitle: "నేల తేమ మరియు వాతావరణం ఆధారంగా నీటి అవసరాన్ని లెక్కించండి",
      prompt: "ఈ రోజు నా వరి పొలానికి నీరు పెట్టాలా?",
    },
    {
      title: "📊 పొలాల పోలిక",
      subtitle: "ఏ పంట పొలానికి తక్షణ నీటిపారుదల అవసరమో గుర్తించండి",
      prompt: "ఏ పొలానికి నీరు ఎక్కువ అవసరం? నా పొలాలను పోల్చండి.",
    },
    {
      title: "🌦️ వర్ష సూచన & ప్రభావం",
      subtitle: "రాబోయే వర్ష సూచనను బట్టి అనవసర మోటార్ వాడకాన్ని నివారించండి",
      prompt: "రేపు వర్షం పడుతుందా? వర్షం వల్ల నీటిపారుదలపై ఎలాంటి ప్రభావం ఉంటుంది?",
    },
  ],
};

const SUGGESTION_CHIPS: Record<string, string[]> = {
  en: [
    "Does my field need irrigation today?",
    "What is my soil moisture level?",
    "Will it rain tomorrow?",
    "Which field needs water the most?",
    "Explain my irrigation schedule.",
  ],
  hi: [
    "क्या मेरे खेत को आज पानी चाहिए?",
    "मेरी मिट्टी में नमी कितनी है?",
    "क्या कल बारिश होगी?",
    "किस खेत को सबसे ज्यादा पानी की जरूरत है?",
    "सिंचाई का शेड्यूल बताओ।",
  ],
  kn: [
    "ಇಂದು ನನ್ನ ಜಮೀನಿಗೆ ನೀರಾವರಿ ಅಗತ್ಯವಿದೆಯೇ?",
    "ನನ್ನ ಮಣ್ಣಿನ ತೇವಾಂಶ ಎಷ್ಟಿದೆ?",
    "ನಾಳೆ ಮಳೆಯಾಗುತ್ತದೆಯೇ?",
    "ಯಾವ ಜಮೀನಿಗೆ ಹೆಚ್ಚು ನೀರು ಬೇಕಾಗಿದೆ?",
    "ನನ್ನ ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿಯನ್ನು ವಿವರಿಸಿ.",
  ],
  te: [
    "ఈ రోజు నా పొలానికి నీరు పెట్టాలా?",
    "నా నేలలో తేమ ఎంత ఉంది?",
    "రేపు వర్షం పడుతుందా?",
    "ఏ పొలానికి నీరు ఎక్కువ అవసరం?",
    "నా నీటిపారుదల షెడ్యూల్ వివరించండి.",
  ],
};

function cleanMarkdownText(text: string): string {
  if (!text) return '';
  return text
    .replace(/\[(.*?)\]\(.*?\)/g, '$1')
    .replace(/\|.*\|/g, '')
    .replace(/[*_`~#]/g, '')
    .replace(/^\s*[-*•]\s+/gm, '')
    .replace(/^\s*\d+\.\s+/gm, '')
    .replace(/([\uD800-\uDBFF][\uDC00-\uDFFF])/g, '')
    .replace(/\n+/g, '. ')
    .replace(/\s+/g, ' ')
    .trim();
}

function encodeWAV(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);

  const writeString = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeString(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(8, 'WAVE');
  writeString(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // 1 = PCM
  view.setUint16(22, 1, true); // 1 = Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }

  return new Blob([buffer], { type: 'audio/wav' });
}

const STORAGE_KEY = 'krishijal_chat_sessions_v2';
const ACTIVE_SESSION_KEY = 'krishijal_active_session_id';

export default function AIAssistantPage() {
  const { user } = useAuth();
  const { lang: uiLang, setLanguage: setUiLanguage, t } = useTranslation();
  
  // Field and Backend State
  const [fields, setFields] = useState<Field[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string>('');
  const [health, setHealth] = useState<AIHealthStatus | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  // Chat Sessions State
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>('');
  const [isSidebarOpen, setIsSidebarOpen] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState<string>('');
  
  // Active Chat Message State
  const [inputMessage, setInputMessage] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorText, setErrorText] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  
  // Multilingual Voice & Audio State
  const [selectedLanguage, setSelectedLanguage] = useState<LanguageCode>('auto');
  const [isListening, setIsListening] = useState<boolean>(false);
  const [isRecordingAudio, setIsRecordingAudio] = useState<boolean>(false);
  const [isTranscribing, setIsTranscribing] = useState<boolean>(false);
  const [micError, setMicError] = useState<string | null>(null);
  const [speechSupported, setSpeechSupported] = useState<boolean>(true);
  const [playingMsgId, setPlayingMsgId] = useState<string | null>(null);
  const [isAudioPaused, setIsAudioPaused] = useState<boolean>(false);
  const [audioLoadingId, setAudioLoadingId] = useState<string | null>(null);
  const [activeVoiceName, setActiveVoiceName] = useState<string | null>(null);
  const [activeVoiceLang, setActiveVoiceLang] = useState<string | null>(null);
  const [audioSourceType, setAudioSourceType] = useState<'browser' | 'backend' | null>(null);
  const [availableVoices, setAvailableVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [autoSpeakNext, setAutoSpeakNext] = useState<boolean>(false);
  const [isLangMenuOpen, setIsLangMenuOpen] = useState<boolean>(false);
  const [recognizedTranscript, setRecognizedTranscript] = useState<string | null>(null);
  const [spokenMsgIds, setSpokenMsgIds] = useState<Record<string, boolean>>({});
  const audioCacheRef = useRef<Map<string, string>>(new Map());

  // Session Renaming State
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState<string>('');

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<any>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const activeAudioTokenRef = useRef<number>(0);
  const autoSpeakTimeoutRef = useRef<any>(null);
  const activeAudioUrlRef = useRef<string | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const audioProcessorRef = useRef<ScriptProcessorNode | null>(null);
  const audioChunksRef = useRef<Float32Array[]>([]);

  // 1. Initial Load of Fields and Health
  useEffect(() => {
    async function initEnvironment() {
      try {
        const remoteFields = await fieldDataService.syncFieldsFromBackend();
        if (remoteFields && remoteFields.length > 0) {
          setFields(remoteFields);
          setSelectedFieldId(remoteFields[0].id);
        } else {
          setFields([]);
          setSelectedFieldId('');
        }
      } catch {
        setFields([]);
        setSelectedFieldId('');
      }

      try {
        const healthStatus = await apiService.ai.getHealth();
        if (healthStatus) {
          setHealth(healthStatus);
          setBackendOnline(true);
        } else {
          setBackendOnline(false);
        }
      } catch {
        setBackendOnline(false);
      }
    }

    initEnvironment();
  }, [user?.id]);

  // 2. Load Sessions from localStorage & Sync with Backend
  useEffect(() => {
    function loadSavedSessions() {
      let loaded: ChatSession[] = [];
      try {
        const saved = localStorage.getItem(STORAGE_KEY);
        if (saved) {
          loaded = JSON.parse(saved);
        }
      } catch (e) {
        console.warn('Error reading saved sessions:', e);
      }

      if (loaded.length === 0) {
        const initialSession: ChatSession = {
          id: 'sesh-' + Date.now(),
          title: 'Farm Agronomic Overview',
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
          messages: [],
        };
        loaded = [initialSession];
      }

      setSessions(loaded);

      const savedActiveId = localStorage.getItem(ACTIVE_SESSION_KEY);
      const matched = loaded.find(s => s.id === savedActiveId);
      if (matched) {
        setActiveSessionId(matched.id);
      } else {
        setActiveSessionId(loaded[0].id);
      }
    }

    loadSavedSessions();
  }, []);

  // Save sessions to localStorage
  useEffect(() => {
    if (sessions.length > 0) {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
      } catch (e) {
        console.warn('Failed to persist sessions:', e);
      }
    }
  }, [sessions]);

  // Save active session ID
  useEffect(() => {
    if (activeSessionId) {
      localStorage.setItem(ACTIVE_SESSION_KEY, activeSessionId);
    }
  }, [activeSessionId]);

  // Clean up audio and recognition on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try { recognitionRef.current.abort(); } catch {}
      }
      if (audioPlayerRef.current) {
        audioPlayerRef.current.pause();
      }
      if (audioProcessorRef.current) {
        try { audioProcessorRef.current.disconnect(); } catch {}
      }
      if (audioContextRef.current) {
        try { audioContextRef.current.close(); } catch {}
      }
      if (mediaStreamRef.current) {
        try { mediaStreamRef.current.getTracks().forEach(t => t.stop()); } catch {}
      }
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  // Pre-load available SpeechSynthesis voices and register onvoiceschanged
  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    const loadVoices = () => {
      const v = window.speechSynthesis.getVoices();
      if (v && v.length > 0) {
        setAvailableVoices(v);
      }
    };
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.onvoiceschanged = null;
      }
    };
  }, []);

  // Auto-scroll on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [sessions, activeSessionId, isLoading]);

  // Active session & messages
  const activeSession = useMemo(() => {
    return sessions.find(s => s.id === activeSessionId) || sessions[0];
  }, [sessions, activeSessionId]);

  const currentMessages = activeSession ? activeSession.messages : [];
  const selectedField = fields.find((f) => f.id === selectedFieldId);

  // Sync local selector back to global header/settings language when global language changes
  useEffect(() => {
    setSelectedLanguage('auto');
  }, [uiLang]);

  // Determine current active prompt language (synced with global UI language when auto)
  const promptLang = selectedLanguage === 'auto' ? uiLang : selectedLanguage;
  const currentPrompts = MULTILINGUAL_PROMPTS[promptLang] || MULTILINGUAL_PROMPTS.en;
  const currentChips = SUGGESTION_CHIPS[promptLang] || SUGGESTION_CHIPS.en;

  // Group sessions by date for sidebar
  const groupedSessions = useMemo(() => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const sevenDaysAgo = new Date(today);
    sevenDaysAgo.setDate(today.getDate() - 7);

    const filtered = sessions.filter(s => 
      searchQuery.trim() === '' || s.title.toLowerCase().includes(searchQuery.toLowerCase())
    );

    const groups: { today: ChatSession[]; previous7Days: ChatSession[]; older: ChatSession[] } = {
      today: [],
      previous7Days: [],
      older: [],
    };

    filtered.forEach(session => {
      const sessionDate = new Date(session.updatedAt || session.createdAt);
      if (sessionDate >= today) {
        groups.today.push(session);
      } else if (sessionDate >= sevenDaysAgo) {
        groups.previous7Days.push(session);
      } else {
        groups.older.push(session);
      }
    });

    return groups;
  }, [sessions, searchQuery]);

  // Create a New Chat Session
  const handleCreateNewChat = () => {
    stopAnyAudio();
    const newSessionId = 'sesh-' + Date.now();
    const newSession: ChatSession = {
      id: newSessionId,
      title: 'New Chat',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      messages: [],
    };

    setSessions(prev => [newSession, ...prev]);
    setActiveSessionId(newSessionId);
    setErrorText(null);
    setInputMessage('');
    setTimeout(() => inputRef.current?.focus(), 100);
  };

  // Switch Active Session
  const handleSelectSession = (id: string) => {
    stopAnyAudio();
    setActiveSessionId(id);
    setErrorText(null);
  };

  // Delete a Chat Session
  const handleDeleteSession = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    stopAnyAudio();
    if (sessions.length <= 1) {
      const resetSession: ChatSession = {
        id: 'sesh-' + Date.now(),
        title: 'New Chat',
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        messages: [],
      };
      setSessions([resetSession]);
      setActiveSessionId(resetSession.id);
      return;
    }

    const nextSessions = sessions.filter(s => s.id !== id);
    setSessions(nextSessions);
    if (activeSessionId === id) {
      setActiveSessionId(nextSessions[0].id);
    }

    apiService.ai.deleteSession(id).catch(() => {});
  };

  // Start Session Rename
  const handleStartRename = (e: React.MouseEvent, session: ChatSession) => {
    e.stopPropagation();
    setEditingSessionId(session.id);
    setEditingTitle(session.title);
  };

  // Save Session Rename
  const handleSaveRename = (e: React.MouseEvent | React.KeyboardEvent, id: string) => {
    e.stopPropagation();
    if (editingTitle.trim()) {
      setSessions(prev => prev.map(s => s.id === id ? { ...s, title: editingTitle.trim() } : s));
    }
    setEditingSessionId(null);
  };

  // Copy Message to Clipboard
  const handleCopyMessage = async (messageId: string, content: string) => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(content);
      } else {
        const textArea = document.createElement('textarea');
        textArea.value = content;
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
      }
      setCopiedId(messageId);
      setTimeout(() => setCopiedId(null), 2000);
    } catch (err) {
      console.warn('Failed to copy message:', err);
    }
  };

  // =========================================================================
  // VOICE INPUT (Speech-to-Text Recognition & Direct Audio Fallback)
  // =========================================================================
  const startAudioRecordingFallback = async () => {
    stopAnyAudio();
    setMicError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      const audioCtx = new AudioCtx({ sampleRate: 16000 });
      audioContextRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      audioProcessorRef.current = processor;
      audioChunksRef.current = [];

      processor.onaudioprocess = (e) => {
        const input = e.inputBuffer.getChannelData(0);
        audioChunksRef.current.push(new Float32Array(input));
      };

      source.connect(processor);
      processor.connect(audioCtx.destination);
      setIsRecordingAudio(true);
      setIsListening(true);
    } catch (err: any) {
      console.error('Microphone fallback recording error:', err);
      setIsListening(false);
      setIsRecordingAudio(false);
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setMicError('Microphone permission was denied. Please allow microphone access in your browser site permissions.');
      } else {
        setMicError('Could not start microphone recording. Please check microphone permissions and try again.');
      }
    }
  };

  const stopAudioRecordingFallback = async (autoSend: boolean = false) => {
    if (!isRecordingAudio) return;
    setIsRecordingAudio(false);
    setIsListening(false);
    setIsTranscribing(true);

    try {
      if (audioProcessorRef.current) {
        try { audioProcessorRef.current.disconnect(); } catch {}
        audioProcessorRef.current = null;
      }
      if (audioContextRef.current) {
        try { await audioContextRef.current.close(); } catch {}
        audioContextRef.current = null;
      }
      if (mediaStreamRef.current) {
        try { mediaStreamRef.current.getTracks().forEach(t => t.stop()); } catch {}
        mediaStreamRef.current = null;
      }

      const chunks = audioChunksRef.current;
      if (chunks.length === 0) {
        setIsTranscribing(false);
        return;
      }

      let totalLen = 0;
      for (const c of chunks) totalLen += c.length;
      const merged = new Float32Array(totalLen);
      let offset = 0;
      for (const c of chunks) {
        merged.set(c, offset);
        offset += c.length;
      }

      const wavBlob = encodeWAV(merged, 16000);
      const res = await apiService.ai.transcribeAudio(wavBlob, promptLang || selectedLanguage);
      if (res && res.text) {
        setInputMessage(res.text);
        setRecognizedTranscript(res.text);
        if (autoSend && res.text.trim()) {
          handleSendMessage(res.text, true);
        }
      }
    } catch (err: any) {
      console.warn('Backend audio transcription error:', err);
      setMicError(err.message || 'Speech was not understood or audio was unclear. Please speak again.');
    } finally {
      setIsTranscribing(false);
    }
  };

  const cancelAudioRecordingFallback = () => {
    setIsRecordingAudio(false);
    setIsListening(false);
    setIsTranscribing(false);
    if (audioProcessorRef.current) {
      try { audioProcessorRef.current.disconnect(); } catch {}
      audioProcessorRef.current = null;
    }
    if (audioContextRef.current) {
      try { audioContextRef.current.close(); } catch {}
      audioContextRef.current = null;
    }
    if (mediaStreamRef.current) {
      try { mediaStreamRef.current.getTracks().forEach(t => t.stop()); } catch {}
      mediaStreamRef.current = null;
    }
    audioChunksRef.current = [];
  };

  const startVoiceRecognition = () => {
    stopAnyAudio();
    setMicError(null);
    setRecognizedTranscript(null);

    // Prefer Sarvam AI backend audio transcription whenever Sarvam is configured on server
    if (health?.sarvam_configured) {
      startAudioRecordingFallback();
      return;
    }

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      // If native SpeechRecognition isn't available, fall back directly to backend Sarvam recording
      startAudioRecordingFallback();
      return;
    }

    try {
      if (recognitionRef.current) {
        try { recognitionRef.current.abort(); } catch {}
      }

      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = true;

      // Select BCP-47 speech recognition language tag
      const effectiveVoiceLang = selectedLanguage === 'auto' ? uiLang : selectedLanguage;
      let langTag = 'en-IN';
      if (effectiveVoiceLang === 'kn') langTag = 'kn-IN';
      else if (effectiveVoiceLang === 'hi') langTag = 'hi-IN';
      else if (effectiveVoiceLang === 'te') langTag = 'te-IN';
      else langTag = 'en-IN';

      recognition.lang = langTag;

      recognition.onstart = () => {
        setIsListening(true);
        setMicError(null);
      };

      recognition.onresult = (event: any) => {
        let interim = '';
        let final = '';
        for (let i = event.resultIndex; i < event.results.length; ++i) {
          if (event.results[i].isFinal) {
            final += event.results[i][0].transcript;
          } else {
            interim += event.results[i][0].transcript;
          }
        }
        const combined = (final || interim).trim();
        if (combined) {
          setInputMessage(combined);
          if (final.trim()) {
            setRecognizedTranscript(final.trim());
          }
        }
      };

      recognition.onerror = (event: any) => {
        console.warn('Speech recognition error event:', event.error);
        setIsListening(false);
        if (event.error === 'not-allowed') {
          setMicError("Microphone permission was denied. Please allow microphone access in your browser site permissions.");
        } else if (event.error === 'no-speech') {
          setMicError("No speech detected. Please tap the mic and speak clearly.");
        } else if (event.error === 'network') {
          // In Brave Browser or when cloud speech is blocked, seamlessly transition to direct microphone recording
          console.log('Browser cloud speech API unreachable (common in Brave Browser). Falling back to direct microphone recording...');
          startAudioRecordingFallback();
        } else {
          setMicError(`Voice error: ${event.error}. Please try again.`);
        }
      };

      recognition.onend = () => {
        if (!isRecordingAudio) {
          setIsListening(false);
        }
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch (err: any) {
      console.warn('Falling back to microphone recording due to recognition start error:', err);
      startAudioRecordingFallback();
    }
  };

  const stopVoiceRecognition = () => {
    if (isRecordingAudio) {
      stopAudioRecordingFallback(false);
    } else {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch {}
      }
      setIsListening(false);
    }
  };

  const cancelVoiceRecognition = () => {
    if (isRecordingAudio) {
      cancelAudioRecordingFallback();
    } else {
      if (recognitionRef.current) {
        try { recognitionRef.current.abort(); } catch {}
      }
      setIsListening(false);
    }
    setInputMessage('');
  };

  // =========================================================================
  // VOICE OUTPUT (Text-to-Speech Playback)
  // =========================================================================
  const stopAnyAudio = () => {
    // Advance cancellation token so any in-flight synthesis is immediately discarded
    activeAudioTokenRef.current++;

    // Clear any pending auto-speak timeouts
    if (autoSpeakTimeoutRef.current) {
      clearTimeout(autoSpeakTimeoutRef.current);
      autoSpeakTimeoutRef.current = null;
    }

    // Stop and unload HTMLAudioElement immediately
    if (audioPlayerRef.current) {
      try {
        audioPlayerRef.current.pause();
        audioPlayerRef.current.currentTime = 0;
        audioPlayerRef.current.src = '';
      } catch {}
      audioPlayerRef.current = null;
    }

    // Revoke object URL
    if (activeAudioUrlRef.current) {
      try {
        URL.revokeObjectURL(activeAudioUrlRef.current);
      } catch {}
      activeAudioUrlRef.current = null;
    }

    // Stop browser SpeechSynthesis
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }

    // Reset UI state
    setPlayingMsgId(null);
    setAudioLoadingId(null);
    setIsAudioPaused(false);
    setActiveVoiceName(null);
    setActiveVoiceLang(null);
    setAudioSourceType(null);
  };

  const handleTogglePauseVoice = (messageId: string) => {
    if (playingMsgId !== messageId) return;
    if (isAudioPaused) {
      // Resume
      if (audioSourceType === 'browser' && typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.resume();
        setIsAudioPaused(false);
      } else if (audioSourceType === 'backend' && audioPlayerRef.current) {
        audioPlayerRef.current.play().then(() => setIsAudioPaused(false)).catch(() => {});
      }
    } else {
      // Pause
      if (audioSourceType === 'browser' && typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.pause();
        setIsAudioPaused(true);
      } else if (audioSourceType === 'backend' && audioPlayerRef.current) {
        audioPlayerRef.current.pause();
        setIsAudioPaused(true);
      }
    }
  };

  const handlePlayVoiceResponse = async (
    messageId: string,
    content: string,
    msgLang?: string,
    explicitLang?: 'kn' | 'te' | 'hi' | 'en',
    forceReplay: boolean = false
  ) => {
    // If clicking same message while already playing and loaded (and not forcing replay), toggle pause/resume
    if (!forceReplay && playingMsgId === messageId && !audioLoadingId) {
      handleTogglePauseVoice(messageId);
      return;
    }

    // Stop any existing audio and acquire a fresh atomic token
    stopAnyAudio();
    const token = ++activeAudioTokenRef.current;

    setAudioLoadingId(messageId);
    setPlayingMsgId(messageId);
    setIsAudioPaused(false);
    setMicError(null);

    // 1. Determine target language respecting farmer's selected language
    let targetLang: 'kn' | 'te' | 'hi' | 'en' = 'en';
    const effectiveSelected = selectedLanguage === 'auto' ? uiLang : selectedLanguage;
    if (explicitLang) {
      targetLang = explicitLang;
    } else if (effectiveSelected === 'kn' || effectiveSelected === 'hi' || effectiveSelected === 'te') {
      targetLang = effectiveSelected;
    } else if (msgLang === 'kn' || /[\u0C80-\u0CFF]/.test(content)) {
      targetLang = 'kn';
    } else if (msgLang === 'te' || /[\u0C00-\u0C7F]/.test(content)) {
      targetLang = 'te';
    } else if (msgLang === 'hi' || /[\u0900-\u097F]/.test(content)) {
      targetLang = 'hi';
    } else {
      targetLang = 'en';
    }

    const cleanSpeechText = cleanMarkdownText(content);
    if (!cleanSpeechText) {
      if (activeAudioTokenRef.current === token) stopAnyAudio();
      return;
    }

    const voiceLabelMap: Record<string, string> = {
      kn: 'Sarvam AI (ಕನ್ನಡ • kn-IN)',
      hi: 'Sarvam AI (हिन्दी • hi-IN)',
      te: 'Sarvam AI (తెలుగు • te-IN)',
      en: 'Sarvam AI (English • en-IN)',
    };
    const voiceLabel = voiceLabelMap[targetLang] || voiceLabelMap.en;

    try {
      setAudioSourceType('backend');
      setActiveVoiceName(voiceLabel);
      setActiveVoiceLang(targetLang);

      const cacheKey = `${messageId}:${targetLang}`;
      let audioUrl = audioCacheRef.current.get(cacheKey) || null;
      if (!audioUrl) {
        const audioBlob = await apiService.ai.synthesizeSpeech(cleanSpeechText.slice(0, 2300), targetLang);
        if (activeAudioTokenRef.current !== token) return;
        audioUrl = URL.createObjectURL(audioBlob);
        audioCacheRef.current.set(cacheKey, audioUrl);
      }

      // Note: Do NOT assign activeAudioUrlRef when cached so stopAnyAudio doesn't revoke cached replay URL
      const audio = new Audio();
      audioPlayerRef.current = audio;

      audio.onended = () => {
        setSpokenMsgIds(prev => ({ ...prev, [messageId]: true }));
        if (activeAudioTokenRef.current === token) {
          stopAnyAudio();
        }
      };

      audio.onerror = () => {
        if (activeAudioTokenRef.current === token) {
          stopAnyAudio();
          setMicError(`Audio playback failed for ${voiceLabel}. Written response remains available above.`);
        }
      };

      audio.src = audioUrl;
      setAudioLoadingId(null);

      if (activeAudioTokenRef.current !== token) {
        audio.pause();
        audio.src = '';
        return;
      }

      setSpokenMsgIds(prev => ({ ...prev, [messageId]: true }));
      await audio.play();
      return;
    } catch (err: any) {
      console.warn('Sarvam TTS unavailable:', err);
      if (activeAudioTokenRef.current === token) {
        stopAnyAudio();
        setMicError(
          `${err?.message || 'Sarvam audio synthesis unavailable.'} Text response remains available.`
        );
      }
      return;
    }
  };

  // =========================================================================
  // SEND MESSAGE
  // =========================================================================
  const handleSendMessage = async (queryText?: string, fromVoice: boolean = false) => {
    const textToSend = (queryText || inputMessage).trim();
    if (!textToSend || isLoading) return;

    if (isListening) {
      stopVoiceRecognition();
    }
    stopAnyAudio();

    setErrorText(null);
    setMicError(null);
    setRecognizedTranscript(null);
    setInputMessage('');

    const userMsg: AIChatMessage = {
      message_id: 'usr-' + Date.now(),
      role: 'user',
      content: textToSend,
      created_at: new Date().toISOString(),
    };

    const updatedMessages = [...currentMessages, userMsg];
    
    let sessionTitle = activeSession?.title || 'Agronomic Chat';
    if (sessionTitle === 'New Chat' || currentMessages.length === 0) {
      sessionTitle = textToSend.length > 35 ? textToSend.slice(0, 32) + '...' : textToSend;
    }

    setSessions(prev => prev.map(s => {
      if (s.id === (activeSession?.id || activeSessionId)) {
        return {
          ...s,
          title: sessionTitle,
          updatedAt: new Date().toISOString(),
          messages: updatedMessages,
        };
      }
      return s;
    }));

    setIsLoading(true);

    try {
      const response = await apiService.ai.sendMessage(
        textToSend, 
        selectedField?.id || undefined,
        undefined,
        activeSession?.id || activeSessionId,
        promptLang
      );

      setSessions(prev => prev.map(s => {
        if (s.id === (activeSession?.id || activeSessionId)) {
          return {
            ...s,
            updatedAt: new Date().toISOString(),
            messages: [...s.messages, response],
          };
        }
        return s;
      }));

      setBackendOnline(true);

      // Auto-read response if the farmer asked using voice input
      if (fromVoice || autoSpeakNext) {
        setAutoSpeakNext(false);
        if (autoSpeakTimeoutRef.current) {
          clearTimeout(autoSpeakTimeoutRef.current);
        }
        autoSpeakTimeoutRef.current = setTimeout(() => {
          handlePlayVoiceResponse(response.message_id, response.content, response.language);
        }, 300);
      }
    } catch (err: any) {
      console.error('AI chat error:', err);
      const msg = err.message || 'Unable to connect to the KrishiJal AI backend. Please verify that port 8000 is running.';
      setErrorText(msg);
      if (msg.includes('offline') || msg.includes('8000')) {
        setBackendOnline(false);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegenerateLast = () => {
    if (isLoading || currentMessages.length === 0) return;
    const lastUserMsg = [...currentMessages].reverse().find(m => m.role === 'user');
    if (lastUserMsg) {
      handleSendMessage(lastUserMsg.content);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const refreshHealth = async () => {
    try {
      const h = await apiService.ai.getHealth();
      setHealth(h);
      setBackendOnline(!!h);
      if (h) setErrorText(null);
    } catch {
      setBackendOnline(false);
    }
  };

  const activeLangOption = LANGUAGES.find(l => l.code === selectedLanguage) || LANGUAGES[0];

  return (
    <DashboardShell>
      {/* ChatGPT Layout Canvas */}
      <div className="flex h-[calc(100vh-6.5rem)] rounded-2xl overflow-hidden border border-slate-200/80 shadow-md bg-white">
        
        {/* ========================================================= */}
        {/* LEFT SIDEBAR: ChatGPT History, Sessions & Profile        */}
        {/* ========================================================= */}
        <aside 
          className={`${
            isSidebarOpen ? 'w-72 sm:w-80' : 'w-0'
          } shrink-0 bg-[#0f1f17] text-slate-200 transition-all duration-300 ease-in-out flex flex-col border-r border-emerald-950/60 overflow-hidden select-none z-20`}
        >
          {/* Top Action: New Chat & Close Sidebar */}
          <div className="p-3.5 border-b border-emerald-900/30 flex items-center justify-between gap-2 shrink-0">
            <button
              onClick={handleCreateNewChat}
              className="flex-1 flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl bg-emerald-800 hover:bg-emerald-700 text-white font-medium text-xs shadow-xs transition-all border border-emerald-600/40"
            >
              <Plus className="h-4 w-4 text-emerald-200 shrink-0" />
              <span>{t.aiPage.newChat}</span>
            </button>
            <button
              onClick={() => setIsSidebarOpen(false)}
              title="Close sidebar"
              className="p-2 rounded-xl hover:bg-emerald-900/50 text-slate-400 hover:text-white transition-colors"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          </div>

          {/* Search Bar */}
          <div className="px-3.5 pt-3 pb-2 shrink-0">
            <div className="relative flex items-center">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t.aiPage.searchChats}
                className="w-full pl-8 pr-7 py-1.5 rounded-lg bg-emerald-950/50 border border-emerald-800/40 text-xs text-slate-200 placeholder-slate-400 focus:outline-hidden focus:border-emerald-500"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery('')}
                  className="absolute right-2 text-slate-400 hover:text-white"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>
          </div>

          {/* Grouped Session History List */}
          <div className="flex-1 overflow-y-auto px-2 py-1 space-y-4 scrollbar-thin scrollbar-thumb-emerald-900">
            {groupedSessions.today.length > 0 && (
              <div>
                <div className="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-400/80">
                  Today
                </div>
                <div className="space-y-0.5 mt-0.5">
                  {groupedSessions.today.map((s) => (
                    <SessionItem
                      key={s.id}
                      session={s}
                      isActive={s.id === activeSessionId}
                      isEditing={editingSessionId === s.id}
                      editingTitle={editingTitle}
                      setEditingTitle={setEditingTitle}
                      onSelect={() => handleSelectSession(s.id)}
                      onStartRename={(e) => handleStartRename(e, s)}
                      onSaveRename={(e) => handleSaveRename(e, s.id)}
                      onDelete={(e) => handleDeleteSession(e, s.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {groupedSessions.previous7Days.length > 0 && (
              <div>
                <div className="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-400/80">
                  Previous 7 Days
                </div>
                <div className="space-y-0.5 mt-0.5">
                  {groupedSessions.previous7Days.map((s) => (
                    <SessionItem
                      key={s.id}
                      session={s}
                      isActive={s.id === activeSessionId}
                      isEditing={editingSessionId === s.id}
                      editingTitle={editingTitle}
                      setEditingTitle={setEditingTitle}
                      onSelect={() => handleSelectSession(s.id)}
                      onStartRename={(e) => handleStartRename(e, s)}
                      onSaveRename={(e) => handleSaveRename(e, s.id)}
                      onDelete={(e) => handleDeleteSession(e, s.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {groupedSessions.older.length > 0 && (
              <div>
                <div className="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-400/80">
                  Older
                </div>
                <div className="space-y-0.5 mt-0.5">
                  {groupedSessions.older.map((s) => (
                    <SessionItem
                      key={s.id}
                      session={s}
                      isActive={s.id === activeSessionId}
                      isEditing={editingSessionId === s.id}
                      editingTitle={editingTitle}
                      setEditingTitle={setEditingTitle}
                      onSelect={() => handleSelectSession(s.id)}
                      onStartRename={(e) => handleStartRename(e, s)}
                      onSaveRename={(e) => handleSaveRename(e, s.id)}
                      onDelete={(e) => handleDeleteSession(e, s.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {sessions.length === 0 && (
              <div className="text-center py-6 text-xs text-slate-400">
                No past conversations
              </div>
            )}
          </div>

          {/* Bottom Profile Bar */}
          <div className="p-3 border-t border-emerald-900/40 bg-[#0a1610] shrink-0">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="h-8 w-8 rounded-full bg-emerald-700 text-white flex items-center justify-center font-bold text-xs shrink-0 shadow-xs border border-emerald-500/30">
                  {user?.fullName ? user.fullName.slice(0, 2).toUpperCase() : 'RK'}
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-white truncate">
                    {user?.fullName || 'Rajesh Kumar'}
                  </p>
                  <p className="text-[10px] text-emerald-400/90 truncate flex items-center gap-1">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    Farmer • Navalgund
                  </p>
                </div>
              </div>
              <span className="text-[10px] px-2 py-0.5 rounded-md bg-emerald-900/80 border border-emerald-700/50 text-emerald-300 font-semibold shrink-0">
                Voice AI
              </span>
            </div>
          </div>
        </aside>

        {/* ========================================================= */}
        {/* MAIN CHAT CANVAS                                          */}
        {/* ========================================================= */}
        <main className="flex-1 flex flex-col min-w-0 bg-slate-50 relative">
          
          {/* Top Bar (Header) */}
          <header className="h-14 bg-white border-b border-slate-200/90 px-3 sm:px-4 flex items-center justify-between gap-2 shrink-0 shadow-2xs">
            <div className="flex items-center gap-2 min-w-0">
              {!isSidebarOpen && (
                <button
                  onClick={() => setIsSidebarOpen(true)}
                  title="Open sidebar"
                  className="p-2 rounded-xl hover:bg-slate-100 text-slate-600 hover:text-slate-900 transition-colors"
                >
                  <PanelLeft className="h-4 w-4" />
                </button>
              )}

              {/* Model & Voice Title */}
              <div className="flex items-center gap-1.5 bg-slate-100/90 hover:bg-slate-100 px-2.5 py-1.5 rounded-xl border border-slate-200/80 transition-colors cursor-pointer">
                <Bot className="h-4 w-4 text-emerald-700" />
                <span className="text-xs font-bold text-slate-900 truncate max-w-[160px]">
                  {t.aiPage.title}
                </span>
              </div>
            </div>

            {/* Right: Language Selector & Field Context */}
            <div className="flex items-center gap-1.5 sm:gap-2">
              
              {/* Language Selector Dropdown */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setIsLangMenuOpen(!isLangMenuOpen)}
                  className="flex items-center gap-1.5 bg-slate-100 hover:bg-emerald-50 text-slate-800 hover:text-emerald-900 px-2.5 py-1.5 rounded-xl border border-slate-300 text-xs font-semibold transition-all shadow-2xs"
                  title="Select voice and chat language"
                >
                  <Languages className="h-3.5 w-3.5 text-emerald-700" />
                  <span className="hidden sm:inline-block">{activeLangOption.nativeLabel}</span>
                  <span className="sm:hidden">{activeLangOption.code.toUpperCase()}</span>
                  <ChevronDown className="h-3 w-3 text-slate-500" />
                </button>

                {isLangMenuOpen && (
                  <div className="absolute right-0 mt-1.5 w-48 bg-white rounded-xl shadow-lg border border-slate-200 py-1 z-30 animate-in fade-in zoom-in-95">
                    <div className="px-3 py-1.5 text-[10px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-100">
                      Select Language / భాష / भाषा
                    </div>
                    {LANGUAGES.map((l) => (
                      <button
                        key={l.code}
                        type="button"
                        onClick={() => {
                          setSelectedLanguage(l.code);
                          if (l.code === 'en' || l.code === 'hi' || l.code === 'kn') {
                            setUiLanguage(l.code);
                          }
                          setIsLangMenuOpen(false);
                        }}
                        className={`w-full flex items-center justify-between px-3 py-2 text-xs text-left transition-colors ${
                          selectedLanguage === l.code
                            ? 'bg-emerald-50 text-emerald-900 font-bold'
                            : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        <span className="flex items-center gap-2">
                          <span>{l.flag}</span>
                          <span>{l.nativeLabel}</span>
                        </span>
                        {selectedLanguage === l.code && <Check className="h-3.5 w-3.5 text-emerald-600" />}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* Active Field Context Selector */}
              <div className="flex items-center gap-1 bg-emerald-50 border border-emerald-200/80 px-2 py-1 rounded-xl">
                <Sprout className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
                <select
                  value={selectedFieldId}
                  onChange={(e) => setSelectedFieldId(e.target.value)}
                  className="text-xs font-semibold bg-transparent text-emerald-950 focus:outline-hidden cursor-pointer max-w-[130px] sm:max-w-[190px] truncate"
                >
                  {fields.length === 0 ? (
                    <option value="">No fields registered</option>
                  ) : (
                    fields.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name} ({f.cropName || f.cropType} • {f.currentMoisture}%)
                      </option>
                    ))
                  )}
                </select>
              </div>

              {/* New Chat Quick Button in Header */}
              <button
                onClick={handleCreateNewChat}
                title="Start new conversation"
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600 hover:text-slate-900 transition-colors"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Backend Warning Banner */}
          {backendOnline === false && (
            <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-xs text-amber-800 flex items-center justify-between gap-3 shrink-0">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                <span>
                  <strong>KrishiJal Backend API is currently unreachable.</strong> Telemetry inference will resume once connected.
                </span>
              </div>
              <button
                onClick={refreshHealth}
                className="px-2 py-0.5 rounded bg-amber-200 hover:bg-amber-300 text-amber-900 text-xs font-bold flex items-center gap-1 transition-colors"
              >
                <RefreshCw className="h-3 w-3" />
                Retry
              </button>
            </div>
          )}

          {/* Microphone Permission / Status Warning */}
          {micError && (
            <div className="bg-red-50 border-b border-red-200 px-4 py-2 text-xs text-red-800 flex items-center justify-between gap-2 shrink-0 animate-in fade-in">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
                <span>{micError}</span>
              </div>
              <button
                onClick={() => setMicError(null)}
                className="text-red-500 hover:text-red-800 p-1"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {/* ========================================================= */}
          {/* CHAT STREAM / ZERO STATE WELCOME HERO                     */}
          {/* ========================================================= */}
          <div className="flex-1 overflow-y-auto px-4 py-6 scrollbar-thin scrollbar-thumb-slate-300">
            <div className="max-w-3xl mx-auto space-y-6">

              {/* ZERO STATE: ChatGPT Hero When Chat is Empty */}
              {currentMessages.length === 0 && (
                <div className="pt-6 pb-4 flex flex-col items-center text-center animate-in fade-in duration-300">
                  <div className="h-16 w-16 rounded-2xl bg-gradient-to-tr from-[#163826] to-emerald-700 text-emerald-300 flex items-center justify-center shadow-lg shadow-emerald-950/20 mb-4 border border-emerald-500/30 relative">
                    <Bot className="h-8 w-8 text-emerald-200" />
                    <span className="absolute -bottom-1 -right-1 h-5 w-5 bg-emerald-600 text-white rounded-full flex items-center justify-center text-[10px] font-bold shadow-xs">
                      <Mic className="h-3 w-3" />
                    </span>
                  </div>

                  <h2 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
                    {promptLang === 'te'
                      ? 'ఈ రోజు మీ పొలానికి ఎలా సహాయపడగలను?'
                      : promptLang === 'kn'
                      ? 'ಇಂದು ನಿಮ್ಮ ಜಮೀನಿಗೆ ನಾನು ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?'
                      : promptLang === 'hi'
                      ? 'आज मैं आपके खेत के लिए क्या सहायता कर सकता हूँ?'
                      : 'How can I help your farm today?'}
                  </h2>
                  <p className="text-xs sm:text-sm text-slate-500 max-w-md mt-1.5 mb-2">
                    {t.aiPage.subtitle}
                  </p>

                  {/* Big Voice Button in Hero */}
                  <div className="my-4">
                    <button
                      type="button"
                      onClick={() => {
                        setAutoSpeakNext(true);
                        startVoiceRecognition();
                      }}
                      className="inline-flex items-center gap-2.5 px-5 py-2.5 rounded-full bg-emerald-800 hover:bg-emerald-700 text-white font-semibold text-xs shadow-md hover:shadow-lg transition-all border border-emerald-600/40 transform hover:-translate-y-0.5"
                    >
                      <Mic className="h-4 w-4 text-emerald-300 animate-pulse" />
                      <span>{t.aiPage.voiceInputTitle}</span>
                    </button>
                  </div>

                  {/* 4 Clickable Quick Prompt Cards */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full text-left mt-2">
                    {currentPrompts.map((qp, idx) => (
                      <button
                        key={idx}
                        onClick={() => handleSendMessage(qp.prompt)}
                        className="p-3.5 rounded-2xl bg-white hover:bg-emerald-50/50 border border-slate-200 hover:border-emerald-300 transition-all text-left shadow-xs hover:shadow-sm group flex flex-col justify-between"
                      >
                        <div>
                          <p className="text-xs sm:text-sm font-bold text-slate-900 group-hover:text-emerald-900">
                            {qp.title}
                          </p>
                          <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">
                            {qp.subtitle}
                          </p>
                        </div>
                        <span className="text-[10px] font-semibold text-emerald-700 mt-2.5 opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1">
                          {t.aiPage.sendBtn} →
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Message Stream */}
              {currentMessages.map((msg) => {
                const isUser = msg.role === 'user';
                const isAudioPlaying = playingMsgId === msg.message_id;
                const isAudioLoading = audioLoadingId === msg.message_id;

                return (
                  <div
                    key={msg.message_id}
                    className={`flex items-start gap-3.5 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}
                  >
                    {/* Avatar Icon */}
                    <div
                      className={`h-8 w-8 rounded-xl flex items-center justify-center shrink-0 shadow-xs ${
                        isUser
                          ? 'bg-slate-900 text-white font-bold text-xs'
                          : 'bg-gradient-to-tr from-[#163826] to-emerald-800 text-emerald-300 border border-emerald-600/30'
                      }`}
                    >
                      {isUser ? 'You' : <Bot className="h-4 w-4" />}
                    </div>

                    {/* Message Card */}
                    <div
                      className={`max-w-[85%] sm:max-w-[80%] rounded-2xl px-4 py-3.5 text-sm leading-relaxed shadow-xs ${
                        isUser
                          ? 'bg-slate-900 text-white rounded-tr-xs'
                          : 'bg-white text-slate-800 border border-slate-200/90 rounded-tl-xs'
                      }`}
                    >
                      {/* Model & Source Tag for Assistant */}
                      {!isUser && (
                        <div className="flex flex-wrap items-center justify-between gap-2 mb-2 pb-1.5 border-b border-slate-100 text-[11px] text-slate-500">
                          <div className="flex items-center gap-1.5 font-semibold text-emerald-800">
                            <Sparkles className="h-3 w-3 text-emerald-600" />
                            <span>{msg.explanation_source || msg.model_used || 'KrishiJal AI Assistant'}</span>
                          </div>
                          <span className="text-[10px] bg-slate-100 text-slate-600 font-medium px-1.5 py-0.2 rounded">
                            {msg.language === 'kn' ? 'ಕನ್ನಡ' : msg.language === 'te' ? 'తెలుగు' : msg.language === 'hi' ? 'हिन्दी' : 'English'}
                          </span>
                        </div>
                      )}

                      {/* Render Content */}
                      <MarkdownRenderer content={msg.content} isUser={isUser} />

                      {/* Distinct ML Prediction vs AI Explanation & Telemetry Grounding Stamp */}
                      {!isUser && msg.context_grounding?.ml_prediction && (
                        <div className="mt-3 p-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 text-[11px] text-emerald-950 space-y-1">
                          <div className="font-bold flex items-center justify-between gap-2">
                            <span>ML Model Prediction ({msg.context_grounding.ml_prediction.model_used || 'RandomForest'})</span>
                            <span className="px-2 py-0.5 rounded-full bg-white border border-emerald-200 text-[10px] font-semibold">
                              {msg.context_grounding.ml_prediction.requires_irrigation ? 'Irrigation Required' : 'No Irrigation Needed'}
                            </span>
                          </div>
                          <div className="text-slate-700 flex flex-wrap gap-x-3 gap-y-0.5">
                            {msg.context_grounding.ml_prediction.recommended_volume_liters !== undefined && (
                              <span>Water Volume: <strong>{msg.context_grounding.ml_prediction.recommended_volume_liters} L</strong></span>
                            )}
                            {msg.context_grounding.ml_prediction.confidence_pct !== undefined && (
                              <span>Confidence: <strong>{msg.context_grounding.ml_prediction.confidence_pct}%</strong></span>
                            )}
                            {msg.context_grounding.ml_prediction.recommended_start_time && (
                              <span>Window: <strong>{msg.context_grounding.ml_prediction.recommended_start_time}</strong></span>
                            )}
                          </div>
                        </div>
                      )}

                      {!isUser && msg.context_grounding?.field_name && (
                        <div className={`mt-2.5 pt-2 border-t border-slate-100 text-[11px] flex items-center gap-1.5 p-2 rounded-xl ${msg.context_grounding.is_stale ? 'bg-amber-50 text-amber-900 border border-amber-200' : 'bg-slate-50/70 text-slate-600'}`}>
                          <Radio className={`h-3.5 w-3.5 shrink-0 ${msg.context_grounding.is_stale ? 'text-amber-600' : 'text-emerald-600'}`} />
                          <span>
                            Grounded in: <strong className="text-slate-800">{msg.context_grounding.field_name}</strong>
                            {msg.context_grounding.latest_soil_moisture !== null && msg.context_grounding.latest_soil_moisture !== undefined && (
                              <> • Soil Moisture: <strong>{msg.context_grounding.latest_soil_moisture}%</strong></>
                            )}
                            {msg.context_grounding.staleness_note && (
                              <> • {msg.context_grounding.staleness_note}</>
                            )}
                            {msg.context_grounding.active_alerts_count ? (
                              <> • Alerts: <strong>{msg.context_grounding.active_alerts_count}</strong></>
                            ) : null}
                          </span>
                        </div>
                      )}

                      {/* Message Actions Bar (Voice Playback & Copy) */}
                      {!isUser && (
                        <div className="mt-2.5 pt-2 border-t border-slate-100 flex items-center justify-between text-slate-400 text-xs">
                          <div className="flex items-center gap-2">
                            
                            {/* Voice Read Aloud Controls */}
                            {isAudioPlaying ? (
                              <div className="flex items-center gap-1.5 animate-in fade-in flex-wrap">
                                {!isAudioLoading && (
                                  <button
                                    type="button"
                                    onClick={() => handleTogglePauseVoice(msg.message_id)}
                                    className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs flex items-center gap-1 shadow-xs transition-colors"
                                    title={isAudioPaused ? "Resume voice" : "Pause voice"}
                                  >
                                    {isAudioPaused ? (
                                      <>
                                        <Play className="h-3 w-3 fill-white" />
                                        <span>Resume</span>
                                      </>
                                    ) : (
                                      <>
                                        <Pause className="h-3 w-3 fill-white" />
                                        <span>Pause</span>
                                      </>
                                    )}
                                  </button>
                                )}
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    stopAnyAudio();
                                  }}
                                  className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs flex items-center gap-1.5 transition-colors shadow-xs"
                                  title="Stop speaking immediately"
                                >
                                  <Square className="h-3 w-3 fill-white" />
                                  <span>Stop (ఆపండి / रोकें)</span>
                                </button>
                                {isAudioLoading && (
                                  <span className="text-[11px] font-medium text-emerald-800 bg-emerald-50 border border-emerald-300 px-2.5 py-0.5 rounded-full flex items-center gap-1.5">
                                    <Loader2 className="h-3 w-3 animate-spin text-emerald-600 shrink-0" />
                                    <span>Generating audio...</span>
                                  </span>
                                )}
                                {!isAudioLoading && activeVoiceName && (
                                  <span className="text-[11px] font-medium text-emerald-800 bg-emerald-100/90 border border-emerald-300 px-2 py-0.5 rounded-full flex items-center gap-1">
                                    <Volume2 className="h-3 w-3 text-emerald-700 shrink-0" />
                                    <span className="truncate max-w-[200px]">{activeVoiceName}</span>
                                  </span>
                                )}
                              </div>
                            ) : (
                              <div className="flex items-center gap-1.5 flex-wrap">
                                <button
                                  type="button"
                                  onClick={() => handlePlayVoiceResponse(msg.message_id, msg.content, msg.language)}
                                  className="px-2.5 py-1.5 rounded-lg transition-colors flex items-center gap-1.5 text-xs font-semibold bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-200/80 shadow-xs"
                                  title="Listen to response"
                                  data-testid="play-audio-btn"
                                >
                                  <Volume2 className="h-3.5 w-3.5 text-emerald-700" />
                                  <span>
                                    {msg.language === 'kn'
                                      ? '🌾 ಕೇಳಿ (ಕನ್ನಡ)'
                                      : msg.language === 'te'
                                      ? '🌾 వినండి (Telugu)'
                                      : msg.language === 'hi'
                                      ? '🇮🇳 सुनें (हिन्दी)'
                                      : '🔊 Listen (English)'}
                                  </span>
                                </button>
                                {spokenMsgIds[msg.message_id] && (
                                  <button
                                    type="button"
                                    onClick={() => handlePlayVoiceResponse(msg.message_id, msg.content, msg.language, undefined, true)}
                                    className="px-2 py-1.5 rounded-lg text-[11px] font-semibold bg-emerald-800 hover:bg-emerald-900 text-white flex items-center gap-1 transition-colors"
                                    title="Replay voice response"
                                    data-testid="replay-audio-btn"
                                  >
                                    <RotateCcw className="h-3 w-3" />
                                    <span>Replay</span>
                                  </button>
                                )}
                                {msg.language !== 'kn' && (
                                  <button
                                    type="button"
                                    onClick={() => handlePlayVoiceResponse(msg.message_id, msg.content, 'kn', 'kn', true)}
                                    className="px-2 py-1 rounded-lg text-[11px] font-medium bg-slate-50 hover:bg-emerald-50 text-slate-700 hover:text-emerald-800 border border-slate-200 hover:border-emerald-300 transition-colors"
                                    title="Listen in Kannada voice"
                                  >
                                    🌾 ಕನ್ನಡ
                                  </button>
                                )}
                                {msg.language !== 'hi' && (
                                  <button
                                    type="button"
                                    onClick={() => handlePlayVoiceResponse(msg.message_id, msg.content, 'hi', 'hi', true)}
                                    className="px-2 py-1 rounded-lg text-[11px] font-medium bg-slate-50 hover:bg-emerald-50 text-slate-700 hover:text-emerald-800 border border-slate-200 hover:border-emerald-300 transition-colors"
                                    title="Listen in Hindi voice"
                                  >
                                    🇮🇳 हिन्दी
                                  </button>
                                )}
                                {msg.language !== 'en' && (
                                  <button
                                    type="button"
                                    onClick={() => handlePlayVoiceResponse(msg.message_id, msg.content, 'en', 'en', true)}
                                    className="px-2 py-1 rounded-lg text-[11px] font-medium bg-slate-50 hover:bg-emerald-50 text-slate-700 hover:text-emerald-800 border border-slate-200 hover:border-emerald-300 transition-colors"
                                    title="Listen in English voice"
                                  >
                                    🔊 English
                                  </button>
                                )}
                              </div>
                            )}

                            {/* Copy button */}
                            <button
                              onClick={() => handleCopyMessage(msg.message_id, msg.content)}
                              className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-700 transition-colors flex items-center gap-1 text-[11px]"
                              title="Copy response to clipboard"
                            >
                              {copiedId === msg.message_id ? (
                                <>
                                  <Check className="h-3 w-3 text-emerald-600" />
                                  <span className="text-emerald-700 font-medium">Copied!</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="h-3 w-3" />
                                  <span>Copy</span>
                                </>
                              )}
                            </button>

                            {/* Regenerate button */}
                            <button
                              onClick={handleRegenerateLast}
                              disabled={isLoading}
                              className="p-1 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-700 transition-colors flex items-center gap-1 text-[11px]"
                              title="Regenerate this response"
                            >
                              <RotateCcw className="h-3 w-3" />
                              <span>Regenerate</span>
                            </button>
                          </div>

                          <span className="text-[10px] text-slate-400">
                            {new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                        </div>
                      )}

                      {isUser && (
                        <div className="text-[10px] mt-1 text-slate-400 text-right">
                          {new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {/* Loading State */}
              {isLoading && (
                <div className="flex items-start gap-3.5">
                  <div className="h-8 w-8 rounded-xl bg-gradient-to-tr from-[#163826] to-emerald-800 text-emerald-300 flex items-center justify-center shrink-0 border border-emerald-600/30">
                    <Bot className="h-4 w-4 animate-pulse" />
                  </div>
                  <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-xs px-4 py-3 text-xs text-slate-600 flex items-center gap-2.5 shadow-xs">
                    <div className="flex gap-1">
                      <span className="h-2 w-2 rounded-full bg-emerald-600 animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="h-2 w-2 rounded-full bg-emerald-600 animate-bounce" style={{ animationDelay: '150ms' }} />
                      <span className="h-2 w-2 rounded-full bg-emerald-600 animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                    <span>
                      {promptLang === 'kn'
                        ? 'ಜಮೀನಿನ ಸೆನ್ಸರ್ ಮತ್ತು ML ಮಾದರಿಯನ್ನು ವಿಶ್ಲೇಷಿಸಲಾಗುತ್ತಿದೆ...'
                        : promptLang === 'te'
                        ? 'నేల తేమ రీడింగ్‌లను విశ్లేషిస్తోంది...'
                        : promptLang === 'hi'
                        ? 'खेत के सेंसर डेटा का विश्लेषण हो रहा है...'
                        : 'Analyzing field telemetry & evaluating irrigation physics...'}
                    </span>
                  </div>
                </div>
              )}

              {/* Error Message */}
              {errorText && (
                <div className="p-3.5 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-700 flex items-start justify-between gap-3 shadow-xs">
                  <div className="flex items-start gap-2.5">
                    <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                    <div>
                      <strong className="block font-bold">Error Generating Response:</strong>
                      <span>{errorText}</span>
                    </div>
                  </div>
                  <button
                    onClick={() => handleSendMessage()}
                    className="px-2.5 py-1 rounded-lg bg-red-600 hover:bg-red-700 text-white font-bold text-xs shrink-0 self-center transition-all shadow-xs"
                  >
                    Retry
                  </button>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          </div>

          {/* ========================================================= */}
          {/* BOTTOM FLOATING INPUT CAPSULE WITH MICROPHONE BUTTON      */}
          {/* ========================================================= */}
          <div className="p-4 bg-gradient-to-t from-slate-50 via-slate-50 to-transparent shrink-0">
            <div className="max-w-3xl mx-auto space-y-2.5">
              
              {/* Suggestion Chips Row */}
              <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
                {currentChips.map((chip, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => handleSendMessage(chip)}
                    disabled={isLoading}
                    className="shrink-0 text-[11px] bg-white hover:bg-emerald-50 hover:border-emerald-300 border border-slate-200 text-slate-700 hover:text-emerald-900 px-3 py-1 rounded-full font-medium transition-all shadow-2xs disabled:opacity-50"
                  >
                    {chip}
                  </button>
                ))}
              </div>

              {/* Active Voice Listening / Recording / Transcribing Animation Overlay */}
              {(isListening || isRecordingAudio || isTranscribing) && (
                <div className="bg-emerald-900 text-white p-3 rounded-2xl shadow-lg border border-emerald-600 flex items-center justify-between gap-3 animate-in fade-in slide-in-from-bottom-2">
                  <div className="flex items-center gap-3">
                    <div className={`relative flex items-center justify-center h-8 w-8 rounded-full ${isTranscribing ? 'bg-amber-600' : isRecordingAudio ? 'bg-red-600' : 'bg-emerald-600'}`}>
                      {!isTranscribing && <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>}
                      {isTranscribing ? (
                        <Loader2 className="h-4 w-4 text-white animate-spin relative z-10" />
                      ) : (
                        <Mic className="h-4 w-4 text-white relative z-10" />
                      )}
                    </div>
                    <div>
                      <p className="text-xs font-bold text-emerald-200 flex items-center gap-1.5">
                        <span>
                          {isTranscribing
                            ? 'Processing Voice...'
                            : isRecordingAudio
                            ? 'Recording Microphone...'
                            : 'Listening...'}
                        </span>
                        <span className="text-[10px] font-normal px-1.5 py-0.2 bg-emerald-800 rounded">
                          {promptLang === 'kn' ? 'ಕನ್ನಡ' : promptLang === 'te' ? 'తెలుగు' : promptLang === 'hi' ? 'हिन्दी' : 'English'}
                        </span>
                      </p>
                      <p className="text-[11px] text-slate-200 mt-0.5">
                        {isTranscribing
                          ? 'Transcribing your speech in real-time...'
                          : inputMessage
                          ? `"${inputMessage}"`
                          : "Speak your question now (e.g. 'Does my rice field need water today?')..."}
                      </p>
                    </div>
                  </div>

                  {!isTranscribing && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          if (isRecordingAudio) {
                            stopAudioRecordingFallback(false);
                          } else {
                            stopVoiceRecognition();
                          }
                        }}
                        className="px-3 py-1.5 bg-emerald-500 hover:bg-emerald-400 text-slate-950 rounded-xl font-bold text-xs flex items-center gap-1 shadow-xs transition-colors"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>Finish &amp; Review</span>
                      </button>
                      <button
                        type="button"
                        onClick={cancelVoiceRecognition}
                        className="p-1.5 bg-emerald-950/80 hover:bg-emerald-950 text-slate-300 hover:text-white rounded-xl transition-colors"
                        title="Cancel recording"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* Recognized Transcript Review Banner (before submitting) */}
              {!isListening && !isRecordingAudio && !isTranscribing && recognizedTranscript && (
                <div
                  data-testid="recognized-transcript-banner"
                  className="bg-emerald-50 border border-emerald-200 rounded-2xl p-2.5 px-3.5 flex flex-wrap items-center justify-between gap-2 text-xs text-emerald-950"
                >
                  <div className="flex-1 min-w-[200px]">
                    <span className="font-bold text-emerald-800">Recognized Transcript: </span>
                    <span className="italic">&ldquo;{recognizedTranscript}&rdquo;</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => handleSendMessage(inputMessage, true)}
                      disabled={!inputMessage.trim() || isLoading}
                      className="px-3 py-1 bg-emerald-800 hover:bg-emerald-900 text-white rounded-lg font-bold text-xs"
                    >
                      {t.aiPage.sendBtn}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRecognizedTranscript(null);
                        setInputMessage('');
                      }}
                      className="px-2 py-1 text-slate-600 hover:text-slate-900 rounded-lg text-xs"
                    >
                      {t.actions.cancel}
                    </button>
                  </div>
                </div>
              )}

              {/* Main Rounded Input Bar with Mic & Send */}
              <div className="relative flex items-center bg-white rounded-2xl border border-slate-300 shadow-sm focus-within:border-emerald-600 focus-within:ring-2 focus-within:ring-emerald-600/20 transition-all p-1.5 pl-3">
                
                {/* Voice Input Microphone Button */}
                <button
                  type="button"
                  data-testid="voice-mic-btn"
                  disabled={isTranscribing}
                  onClick={() => {
                    if (isTranscribing) return;
                    if (isListening || isRecordingAudio) {
                      stopVoiceRecognition();
                    } else {
                      startVoiceRecognition();
                    }
                  }}
                  className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 transition-all mr-1.5 ${
                    isTranscribing
                      ? 'bg-amber-100 text-amber-700 border border-amber-300 cursor-wait'
                      : isListening || isRecordingAudio
                      ? 'bg-red-500 text-white animate-pulse shadow-md'
                      : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-300'
                  }`}
                  title={
                    isTranscribing
                      ? "Transcribing..."
                      : isListening || isRecordingAudio
                      ? "Stop listening & transcribe"
                      : `Speak in ${activeLangOption.label}`
                  }
                >
                  {isTranscribing ? (
                    <Loader2 className="h-4 w-4 animate-spin text-amber-700" />
                  ) : isListening || isRecordingAudio ? (
                    <MicOff className="h-4 w-4" />
                  ) : (
                    <Mic className="h-4 w-4 text-emerald-700" />
                  )}
                </button>

                {/* Text input */}
                <input
                  ref={inputRef}
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={t.aiPage.inputPlaceholder}
                  disabled={isLoading}
                  className="w-full py-2.5 text-xs sm:text-sm font-medium text-slate-900 bg-transparent placeholder-slate-400 focus:outline-hidden disabled:opacity-60 pr-12"
                />

                {/* Round Up-Arrow Send Button */}
                <button
                  type="button"
                  onClick={() => handleSendMessage()}
                  disabled={!inputMessage.trim() || isLoading}
                  className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 transition-all ${
                    inputMessage.trim() && !isLoading
                      ? 'bg-slate-900 hover:bg-emerald-800 text-white shadow-xs'
                      : 'bg-slate-100 text-slate-400 cursor-not-allowed'
                  }`}
                  title={t.aiPage.sendBtn}
                >
                  <ArrowUp className="h-4 w-4 stroke-[2.5]" />
                </button>
              </div>

              {/* Disclaimer & Voice Info Footer */}
              <div className="flex items-center justify-between text-[10px] text-slate-400 px-1">
                <span>
                  🎙️ Sarvam AI Voice Engine (English • हिन्दी • ಕನ್ನಡ) • ML &amp; IoT Grounded
                </span>
                <span>KrishiJal Smart Irrigation</span>
              </div>
            </div>
          </div>

        </main>
      </div>
    </DashboardShell>
  );
}

// ---------------------------------------------------------------------
// Subcomponent: Session Item in Sidebar
// ---------------------------------------------------------------------
interface SessionItemProps {
  session: ChatSession;
  isActive: boolean;
  isEditing: boolean;
  editingTitle: string;
  setEditingTitle: (val: string) => void;
  onSelect: () => void;
  onStartRename: (e: React.MouseEvent) => void;
  onSaveRename: (e: React.MouseEvent | React.KeyboardEvent) => void;
  onDelete: (e: React.MouseEvent) => void;
}

function SessionItem({
  session,
  isActive,
  isEditing,
  editingTitle,
  setEditingTitle,
  onSelect,
  onStartRename,
  onSaveRename,
  onDelete,
}: SessionItemProps) {
  if (isEditing) {
    return (
      <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-emerald-900/60 border border-emerald-600/50">
        <input
          type="text"
          value={editingTitle}
          onChange={(e) => setEditingTitle(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onSaveRename(e)}
          autoFocus
          className="flex-1 bg-transparent text-xs text-white focus:outline-hidden"
        />
        <button
          onClick={onSaveRename}
          className="p-1 text-emerald-400 hover:text-white"
        >
          <Check className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div
      onClick={onSelect}
      className={`group flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs cursor-pointer transition-colors ${
        isActive
          ? 'bg-emerald-900/80 text-white font-medium border border-emerald-700/50'
          : 'text-slate-300 hover:bg-emerald-950/60 hover:text-white'
      }`}
    >
      <div className="flex items-center gap-2.5 min-w-0">
        <MessageSquare className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
        <span className="truncate">{session.title}</span>
      </div>

      {/* Action Icons on Hover */}
      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
        <button
          onClick={onStartRename}
          title="Rename chat"
          className="p-1 rounded hover:bg-emerald-800 text-slate-400 hover:text-white"
        >
          <Edit3 className="h-3 w-3" />
        </button>
        <button
          onClick={onDelete}
          title="Delete chat"
          className="p-1 rounded hover:bg-red-900/70 text-slate-400 hover:text-red-300"
        >
          <Trash2 className="h-3 w-3" />
        </button>
      </div>
    </div>
  );
}

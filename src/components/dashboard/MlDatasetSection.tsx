'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Cpu,
  Database,
  Download,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Layers,
  Play,
  Award,
  Droplets,
  Clock,
  Sliders,
  Activity,
  GitBranch,
  FileCheck2,
  Eye,
  X,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { Field } from '@/types';
import { fieldDataService } from '@/lib/fieldDataService';
import { MlflowTrackingSection } from '@/components/dashboard/MlflowTrackingSection';
import { useTranslation } from '@/lib/languageContext';

const _RAW_ML_API = process.env.NEXT_PUBLIC_API_BASE_URL;
const BACKEND_API_URL =
  _RAW_ML_API !== undefined && _RAW_ML_API.trim() === ''
    ? '/backend-api'
    : (_RAW_ML_API === undefined ? 'http://localhost:8000/api' : `${_RAW_ML_API.replace(/\/+$/, '')}/api`);

const CATEGORY_LABELS: Record<string, { title: string; badgeClass: string }> = {
  soil_moisture: {
    title: 'Soil Moisture Features',
    badgeClass: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  weather_forecast: {
    title: 'Weather Forecast Features',
    badgeClass: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  crop_growth_stage: {
    title: 'Crop & Growth Stage Features',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  historical_water_usage: {
    title: 'Historical Water Usage Features',
    badgeClass: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  },
};

export const MlDatasetSection: React.FC = () => {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState<'models' | 'dataset' | 'inference' | 'mlflow'>('models');
  const [summary, setSummary] = useState<any | null>(null);
  const [modelMetrics, setModelMetrics] = useState<any | null>(null);
  const [modelInfo, setModelInfo] = useState<any | null>(null);
  const [fields, setFields] = useState<Field[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string>('');
  const [previewRows, setPreviewRows] = useState<any[]>([]);

  // Loading & Error States
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Interactive Field Inference States (No fabricated initial prediction)
  const [fieldPrediction, setFieldPrediction] = useState<any | null>(null);
  const [predictingField, setPredictingField] = useState(false);
  const [predictionError, setPredictionError] = useState<string | null>(null);

  // Engineered Feature Details Inspector Modal
  const [engineeredModalData, setEngineeredModalData] = useState<any | null>(null);
  const [loadingEngineered, setLoadingEngineered] = useState(false);

  // Interactive Agronomic Simulator States
  const [simMoisture, setSimMoisture] = useState<number>(31.5);
  const [simCrop, setSimCrop] = useState<string>('Rice');
  const [simStage, setSimStage] = useState<string>('Tillering');
  const [simRainProb, setSimRainProb] = useState<number>(15.0);
  const [simPrediction, setSimPrediction] = useState<any | null>(null);
  const [simulating, setSimulating] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);

  // Training / Rebuild Action States
  const [training, setTraining] = useState(false);
  const [rebuilding, setRebuilding] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadAllMlData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [sumData, metricsData, previewData, remoteFields, infoData] = await Promise.all([
        fieldDataService.fetchMlDatasetSummary(),
        fieldDataService.fetchMlModelMetrics(),
        fieldDataService.fetchMlDatasetPreview(10),
        fieldDataService.syncFieldsFromBackend(),
        fieldDataService.fetchMlModelInfo(),
      ]);

      setSummary(sumData);
      setModelMetrics(metricsData);
      setModelInfo(infoData);
      setPreviewRows(Array.isArray(previewData) ? previewData : []);

      if (remoteFields && remoteFields.length > 0) {
        setFields(remoteFields);
        setSelectedFieldId((prev) => prev || remoteFields[0].id);
      } else {
        setFields([]);
      }
    } catch (err: any) {
      console.error('Failed to load ML pipeline data:', err);
      setLoadError(err?.message || 'Unable to connect to FastAPI ML service.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAllMlData();
  }, [loadAllMlData]);

  // Run live ML prediction for selected field
  const runFieldPrediction = async (fieldId: string) => {
    if (!fieldId) return;
    setPredictingField(true);
    setPredictionError(null);
    try {
      const res = await fieldDataService.predictIrrigation({ field_id: fieldId });
      setFieldPrediction(res);
    } catch (err: any) {
      setFieldPrediction(null);
      setPredictionError(err?.message || 'Prediction request failed.');
    } finally {
      setPredictingField(false);
    }
  };

  useEffect(() => {
    if (selectedFieldId) {
      runFieldPrediction(selectedFieldId);
    }
  }, [selectedFieldId]);

  // Inspect computed engineered features for selected field
  const handleViewEngineeredFeatures = async (fieldId: string) => {
    if (!fieldId) return;
    setLoadingEngineered(true);
    setFeedbackMsg(null);
    try {
      const res = await fieldDataService.fetchEngineeredFeatures(fieldId);
      setEngineeredModalData(res);
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.message || 'Could not compute engineered features for this field.',
      });
    } finally {
      setLoadingEngineered(false);
    }
  };

  // Run What-If simulation through real FastAPI ML inference endpoint
  const runSimulationPrediction = async () => {
    setSimulating(true);
    setSimError(null);
    try {
      const res = await fieldDataService.predictIrrigation({
        crop_type: simCrop,
        crop_growth_stage: simStage,
        soil_moisture_pct: simMoisture,
        weather_rainfall_prob_pct: simRainProb,
      });
      setSimPrediction(res);
    } catch (err: any) {
      setSimPrediction(null);
      setSimError(err?.message || 'Simulation inference failed.');
    } finally {
      setSimulating(false);
    }
  };

  useEffect(() => {
    runSimulationPrediction();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [simMoisture, simCrop, simStage, simRainProb]);

  // Train ML Models & log to MLflow
  const handleTrainModels = async () => {
    setTraining(true);
    setFeedbackMsg(null);
    try {
      const res = await fieldDataService.triggerMlTraining(true);
      await loadAllMlData();
      if (selectedFieldId) {
        await runFieldPrediction(selectedFieldId);
      }
      setFeedbackMsg({
        type: 'success',
        text: `Training complete: ${res?.best_model || 'Classifier'} (Volume: ${res?.best_volume_model || 'Regressor'}) in ${res?.duration_seconds ?? '—'}s. MLflow runs updated.`,
      });
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.message || 'Model training failed on backend. Verify you are signed in and backend is running.',
      });
    } finally {
      setTraining(false);
    }
  };

  // Rebuild Engineered Dataset
  const handleRebuildDataset = async () => {
    setRebuilding(true);
    setFeedbackMsg(null);
    try {
      const response = await fetch(`${BACKEND_API_URL}/ml/dataset/build`, { method: 'POST' });
      if (!response.ok) {
        const errPayload = await response.json().catch(() => ({}));
        throw new Error(errPayload.detail || `Dataset build failed (${response.status})`);
      }
      const data = await response.json();
      await loadAllMlData();
      setFeedbackMsg({
        type: 'success',
        text: `Dataset built: ${data?.metadata?.total_records ?? 0} records, ${data?.metadata?.total_features ?? 0} engineered features (${data?.metadata?.validation_status || 'validated'}).`,
      });
    } catch (err: any) {
      setFeedbackMsg({
        type: 'error',
        text: err?.message || 'Dataset engineering failed on backend.',
      });
    } finally {
      setRebuilding(false);
    }
  };

  const bestModel = modelMetrics?.best_model;
  const bestVolumeModel = modelMetrics?.best_volume_model;
  const comparisonList: any[] = Array.isArray(modelMetrics?.model_comparison)
    ? modelMetrics.model_comparison
    : [];
  const regressorList: any[] = Array.isArray(modelMetrics?.regressor_comparison)
    ? modelMetrics.regressor_comparison
    : [];
  const confusionMatrix = modelMetrics?.best_model_metrics?.confusion_matrix;
  const featureImportance: any[] = Array.isArray(modelMetrics?.feature_importance)
    ? modelMetrics.feature_importance
    : [];
  const trainingHistory: any[] = Array.isArray(modelMetrics?.training_history)
    ? modelMetrics.training_history
    : [];
  const artifactAvailability: Record<string, boolean> =
    modelMetrics?.artifact_availability || modelInfo?.artifacts || {};

  const chartData = comparisonList.map((m) => ({
    name: m.model_name,
    Accuracy: Number(((m.accuracy || 0) * 100).toFixed(1)),
    F1: Number(((m.f1_score || 0) * 100).toFixed(1)),
    ROC_AUC: Number(((m.roc_auc || 0) * 100).toFixed(1)),
  }));

  const featureGroups: Record<string, string[]> =
    summary?.feature_groups || modelInfo?.feature_groups || {};

  const formatTimestamp = (ts?: string | null) => {
    if (!ts) return '—';
    try {
      return new Date(ts).toLocaleString();
    } catch {
      return ts;
    }
  };

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft space-y-6">
      {/* 1. Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-slate-100">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="h-8 w-8 rounded-lg bg-emerald-800 text-white flex items-center justify-center font-bold">
              <Cpu className="h-4 w-4 text-emerald-300" />
            </div>
            <h2 className="text-base sm:text-lg font-bold text-slate-900">
              {t.mlSection.title}
            </h2>
            {modelMetrics?.production_registry?.version && (
              <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                Production v{modelMetrics.production_registry.version} ({bestModel})
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {t.mlSection.subtitle}
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleTrainModels}
            disabled={training}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold transition-all shadow-xs disabled:opacity-50"
          >
            <Play className={`h-3.5 w-3.5 ${training ? 'animate-spin' : ''}`} />
            <span>{training ? t.common.loading : t.mlSection.retrainBtn}</span>
          </button>

          <button
            onClick={handleRebuildDataset}
            disabled={rebuilding}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-emerald-700/30 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 text-xs font-bold transition-all shadow-xs disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${rebuilding ? 'animate-spin text-emerald-700' : ''}`} />
            <span>{rebuilding ? 'Engineering...' : 'Rebuild Dataset'}</span>
          </button>

          <a
            href="/backend-api/ml/dataset/download"
            download="krishijal_ml_irrigation_dataset.csv"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-bold transition-all shadow-xs"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download CSV</span>
          </a>
        </div>
      </div>

      {/* Feedback Banner */}
      {feedbackMsg && (
        <div
          className={`p-3 rounded-xl text-xs flex items-center justify-between gap-2.5 ${
            feedbackMsg.type === 'success'
              ? 'bg-emerald-50 border border-emerald-200 text-emerald-800'
              : 'bg-rose-50 border border-rose-200 text-rose-800'
          }`}
        >
          <div className="flex items-center gap-2">
            {feedbackMsg.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            )}
            <span className="font-medium">{feedbackMsg.text}</span>
          </div>
          <button onClick={() => setFeedbackMsg(null)} className="text-slate-500 hover:text-slate-800">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Backend Offline / Error State */}
      {loadError && (
        <div className="p-4 rounded-xl border border-rose-200 bg-rose-50 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-xs text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{loadError}</span>
          </div>
          <button
            onClick={loadAllMlData}
            className="px-3 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-800 text-white text-xs font-bold"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* 2. Navigation Tabs */}
      <div className="flex flex-wrap border-b border-slate-200 gap-1 sm:gap-3 text-xs font-bold">
        <button
          onClick={() => setActiveTab('models')}
          className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-all ${
            activeTab === 'models'
              ? 'border-emerald-800 text-emerald-900 font-extrabold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Award className="h-4 w-4 text-emerald-700" />
          <span>{t.mlSection.tabModels}</span>
          <span className="text-[10px] bg-emerald-100 text-emerald-800 px-1.5 py-0.5 rounded font-mono">
            {comparisonList.length || 0}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('dataset')}
          className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-all ${
            activeTab === 'dataset'
              ? 'border-emerald-800 text-emerald-900 font-extrabold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Database className="h-4 w-4 text-emerald-700" />
          <span>{t.mlSection.tabDataset}</span>
          <span className="text-[10px] bg-slate-100 text-slate-700 px-1.5 py-0.5 rounded font-mono">
            {summary?.total_features ?? modelInfo?.all_features?.length ?? 0} Features
          </span>
        </button>

        <button
          onClick={() => setActiveTab('inference')}
          className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-all ${
            activeTab === 'inference'
              ? 'border-emerald-800 text-emerald-900 font-extrabold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <Sparkles className="h-4 w-4 text-emerald-700" />
          <span>{t.mlSection.tabInference}</span>
        </button>

        <button
          onClick={() => setActiveTab('mlflow')}
          className={`pb-2.5 px-3 border-b-2 flex items-center gap-1.5 transition-all ${
            activeTab === 'mlflow'
              ? 'border-emerald-800 text-emerald-900 font-extrabold'
              : 'border-transparent text-slate-500 hover:text-slate-800'
          }`}
        >
          <GitBranch className="h-4 w-4 text-emerald-700" />
          <span>{t.mlSection.tabMlflow}</span>
        </button>
      </div>

      {/* Loading Indicator */}
      {loading && activeTab !== 'mlflow' && (
        <div className="py-10 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
          <RefreshCw className="h-4 w-4 animate-spin text-emerald-700" />
          <span>Loading live ML evaluation and dataset telemetry...</span>
        </div>
      )}

      {/* TAB 1: MODEL TRAINING & EVALUATION */}
      {!loading && !loadError && activeTab === 'models' && (
        <>
          {!modelMetrics || comparisonList.length === 0 ? (
            <div className="p-6 rounded-xl border border-amber-200 bg-amber-50 text-center space-y-2">
              <p className="text-sm font-bold text-amber-900">Models Have Not Been Trained Yet</p>
              <p className="text-xs text-amber-800">
                Click &quot;Train &amp; Evaluate Models&quot; above to engineer features, train Random Forest, Gradient Boosting, Decision Tree, Logistic Regression &amp; PyTorch LSTM, and log runs to MLflow.
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              {/* Top KPI Summary Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-emerald-900 text-white space-y-1.5">
                  <p className="text-[11px] uppercase tracking-wider text-emerald-300 font-bold">
                    Selected Production Classifier
                  </p>
                  <p className="text-lg font-extrabold">{bestModel}</p>
                  <p className="text-[11px] text-emerald-200">
                    Accuracy: {((modelMetrics.best_model_metrics?.accuracy || 0) * 100).toFixed(1)}% | ROC-AUC: {(modelMetrics.best_model_metrics?.roc_auc || 0).toFixed(3)}
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 font-bold">
                    Selected Volume Regressor
                  </p>
                  <p className="text-base font-extrabold text-slate-900">{bestVolumeModel || '—'}</p>
                  <p className="text-[11px] text-slate-600 font-mono">
                    MAE: {modelMetrics.best_volume_metrics?.volume_mae_liters != null ? `${Number(modelMetrics.best_volume_metrics.volume_mae_liters).toLocaleString()} L` : '—'} | R²: {modelMetrics.best_volume_metrics?.volume_r2 ?? '—'}
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 font-bold">
                    Dataset Train / Test Split
                  </p>
                  <p className="text-base font-extrabold text-slate-900">
                    {modelMetrics.dataset_summary?.train_records ?? '—'} Train / {modelMetrics.dataset_summary?.test_records ?? '—'} Test
                  </p>
                  <p className="text-[11px] text-slate-600">
                    Total: {modelMetrics.dataset_summary?.total_records ?? '—'} records (
                    {Array.isArray(modelMetrics.features)
                      ? modelMetrics.features.length
                      : modelMetrics.features?.all_features?.length ?? 0}{' '}
                    features)
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                  <p className="text-[11px] uppercase tracking-wider text-slate-500 font-bold">
                    Last Training Run
                  </p>
                  <p className="text-xs font-bold text-slate-800 flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-emerald-700" />
                    <span>{formatTimestamp(modelMetrics.training_completed_at || modelMetrics.trained_at)}</span>
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Duration: {modelMetrics.duration_seconds ?? '—'}s
                  </p>
                </div>
              </div>

              {/* Model Selection Explanation */}
              {modelMetrics.model_selection_explanation && (
                <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200 text-xs text-emerald-900">
                  <span className="font-bold">Model Selection Rationale: </span>
                  <span>{modelMetrics.model_selection_explanation}</span>
                </div>
              )}

              {/* Comparison Chart + Confusion Matrix */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                <div className="lg:col-span-2 p-4 rounded-xl border border-slate-200 bg-slate-50/40">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-3">
                    Classifier Comparison (% Held-Out Test Performance)
                  </h3>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="Accuracy" fill="#065f46" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="F1" fill="#0d9488" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="ROC_AUC" fill="#0284c7" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                {/* Confusion Matrix & Classification Metrics */}
                <div className="p-4 rounded-xl border border-slate-200 bg-white space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Best Model Confusion Matrix
                  </h3>
                  {confusionMatrix ? (
                    <div className="grid grid-cols-2 gap-2 text-center text-xs">
                      <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
                        <p className="text-[10px] font-bold text-emerald-700">True Negative (TN)</p>
                        <p className="text-xl font-extrabold text-emerald-950 font-mono">{confusionMatrix.tn}</p>
                      </div>
                      <div className="p-3 rounded-lg bg-amber-50 border border-amber-200">
                        <p className="text-[10px] font-bold text-amber-700">False Positive (FP)</p>
                        <p className="text-xl font-extrabold text-amber-950 font-mono">{confusionMatrix.fp}</p>
                      </div>
                      <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
                        <p className="text-[10px] font-bold text-rose-700">False Negative (FN)</p>
                        <p className="text-xl font-extrabold text-rose-950 font-mono">{confusionMatrix.fn}</p>
                      </div>
                      <div className="p-3 rounded-lg bg-emerald-100 border border-emerald-300">
                        <p className="text-[10px] font-bold text-emerald-800">True Positive (TP)</p>
                        <p className="text-xl font-extrabold text-emerald-950 font-mono">{confusionMatrix.tp}</p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-slate-500">Confusion matrix unavailable for current run.</p>
                  )}

                  <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 text-xs">
                    <div>
                      <span className="text-slate-500">Precision:</span>{' '}
                      <span className="font-mono font-bold text-slate-900">
                        {((modelMetrics.best_model_metrics?.precision || 0) * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500">Recall:</span>{' '}
                      <span className="font-mono font-bold text-slate-900">
                        {((modelMetrics.best_model_metrics?.recall || 0) * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500">F1-Score:</span>{' '}
                      <span className="font-mono font-bold text-slate-900">
                        {((modelMetrics.best_model_metrics?.f1_score || 0) * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500">RMSE (Vol):</span>{' '}
                      <span className="font-mono font-bold text-slate-900">
                        {modelMetrics.best_volume_metrics?.volume_rmse_liters != null
                          ? `${Number(modelMetrics.best_volume_metrics.volume_rmse_liters).toLocaleString()} L`
                          : '—'}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Classification & Regression Evaluation Tables */}
              <div className="space-y-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Evaluated Models Benchmark (Held-Out Test Metrics)
                </h3>
                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                      <tr>
                        <th className="py-2.5 px-3">Model</th>
                        <th className="py-2.5 px-3">Architecture Type</th>
                        <th className="py-2.5 px-3">Accuracy</th>
                        <th className="py-2.5 px-3">Precision</th>
                        <th className="py-2.5 px-3">Recall</th>
                        <th className="py-2.5 px-3">F1-Score</th>
                        <th className="py-2.5 px-3">ROC-AUC</th>
                        <th className="py-2.5 px-3">Vol MAE (L)</th>
                        <th className="py-2.5 px-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {comparisonList.map((row) => (
                        <tr key={row.model_name} className={row.is_best ? 'bg-emerald-50/50' : ''}>
                          <td className="py-2.5 px-3 font-bold text-slate-900">{row.model_name}</td>
                          <td className="py-2.5 px-3 text-slate-600">{row.type}</td>
                          <td className="py-2.5 px-3 font-mono">{((row.accuracy || 0) * 100).toFixed(1)}%</td>
                          <td className="py-2.5 px-3 font-mono">{((row.precision || 0) * 100).toFixed(1)}%</td>
                          <td className="py-2.5 px-3 font-mono">{((row.recall || 0) * 100).toFixed(1)}%</td>
                          <td className="py-2.5 px-3 font-mono">{((row.f1_score || 0) * 100).toFixed(1)}%</td>
                          <td className="py-2.5 px-3 font-mono">{row.roc_auc != null ? row.roc_auc.toFixed(4) : '—'}</td>
                          <td className="py-2.5 px-3 font-mono">
                            {row.volume_mae_liters != null ? Number(row.volume_mae_liters).toLocaleString() : '—'}
                          </td>
                          <td className="py-2.5 px-3">
                            {row.is_best ? (
                              <span className="px-2 py-0.5 rounded-full bg-emerald-800 text-white text-[10px] font-bold">
                                Production
                              </span>
                            ) : (
                              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-bold">
                                Evaluated
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Regression Volume Models Table */}
              {regressorList.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Irrigation Volume Regressors
                  </h3>
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3">Regressor Model</th>
                          <th className="py-2 px-3">MAE (Liters)</th>
                          <th className="py-2 px-3">RMSE (Liters)</th>
                          <th className="py-2 px-3">R² Score</th>
                          <th className="py-2 px-3">Selected</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {regressorList.map((reg) => (
                          <tr key={reg.model_name} className={reg.is_best ? 'bg-emerald-50/40' : ''}>
                            <td className="py-2 px-3 font-bold text-slate-900">{reg.model_name}</td>
                            <td className="py-2 px-3 font-mono">{Number(reg.volume_mae_liters).toLocaleString()} L</td>
                            <td className="py-2 px-3 font-mono">{Number(reg.volume_rmse_liters).toLocaleString()} L</td>
                            <td className="py-2 px-3 font-mono">{reg.volume_r2}</td>
                            <td className="py-2 px-3">
                              {reg.is_best ? (
                                <span className="px-2 py-0.5 rounded-full bg-emerald-700 text-white text-[10px] font-bold">
                                  Active Volume Model
                                </span>
                              ) : (
                                'Candidate'
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Feature Importance & Artifact Availability */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                {featureImportance.length > 0 && (
                  <div className="p-4 rounded-xl border border-slate-200 space-y-3">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                      Top Agronomic Feature Importances
                    </h3>
                    <div className="space-y-2">
                      {featureImportance.slice(0, 8).map((item) => (
                        <div key={item.feature} className="space-y-1 text-xs">
                          <div className="flex justify-between font-mono text-[11px]">
                            <span className="text-slate-800 font-semibold">{item.feature}</span>
                            <span className="text-emerald-800 font-bold">{(item.importance * 100).toFixed(1)}%</span>
                          </div>
                          <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className="h-full bg-emerald-700 rounded-full"
                              style={{ width: `${Math.min(100, item.importance * 100)}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="p-4 rounded-xl border border-slate-200 space-y-4">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                    <FileCheck2 className="h-4 w-4 text-emerald-700" />
                    <span>Persisted Model Artifacts & Diagnostics</span>
                  </h3>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    {Object.entries(artifactAvailability).map(([name, present]) => (
                      <div
                        key={name}
                        className={`p-2 rounded-lg border flex items-center justify-between ${
                          present ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-rose-50 border-rose-200 text-rose-800'
                        }`}
                      >
                        <span className="font-mono text-[11px] truncate">{name}</span>
                        <span className="text-[10px] font-bold">{present ? 'Loaded' : 'Missing'}</span>
                      </div>
                    ))}
                  </div>

                  {modelMetrics.lstm_limitations && (
                    <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-[11px] text-slate-600 space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <span className="font-bold text-slate-800">
                          LSTM Evaluation Note:{' '}
                          {typeof modelMetrics.lstm_limitations === 'object'
                            ? modelMetrics.lstm_limitations.status
                            : ''}
                        </span>
                        {typeof modelMetrics.lstm_limitations === 'object' && (
                          <span className="font-mono text-[10px] text-slate-500">
                            Seq split: {modelMetrics.lstm_limitations.train_sequences}/
                            {modelMetrics.lstm_limitations.val_sequences}/
                            {modelMetrics.lstm_limitations.test_sequences}
                          </span>
                        )}
                      </div>
                      <p>
                        {typeof modelMetrics.lstm_limitations === 'string'
                          ? modelMetrics.lstm_limitations
                          : modelMetrics.lstm_limitations.limitation_note}
                      </p>
                    </div>
                  )}
                </div>
              </div>

              {/* Training History */}
              {trainingHistory.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Recent Training History
                  </h3>
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3">Completed At</th>
                          <th className="py-2 px-3">Classifier</th>
                          <th className="py-2 px-3">Volume Model</th>
                          <th className="py-2 px-3">Accuracy</th>
                          <th className="py-2 px-3">F1 / Vol R²</th>
                          <th className="py-2 px-3">Records</th>
                          <th className="py-2 px-3">Duration</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {trainingHistory.slice(0, 6).map((h, i) => (
                          <tr key={`${h.trained_at}-${i}`}>
                            <td className="py-2 px-3 text-slate-600">{formatTimestamp(h.trained_at)}</td>
                            <td className="py-2 px-3 font-bold text-slate-900">{h.best_model}</td>
                            <td className="py-2 px-3 text-slate-700">{h.best_volume_model}</td>
                            <td className="py-2 px-3 font-mono">{(((h.best_accuracy ?? h.accuracy) || 0) * 100).toFixed(1)}%</td>
                            <td className="py-2 px-3 font-mono">
                              {h.best_f1_score != null
                                ? `${(h.best_f1_score * 100).toFixed(1)}% / R² ${h.best_volume_r2 ?? '—'}`
                                : h.roc_auc != null
                                ? h.roc_auc.toFixed(4)
                                : '—'}
                            </td>
                            <td className="py-2 px-3 font-mono">{h.dataset_records ?? h.records ?? '—'}</td>
                            <td className="py-2 px-3 font-mono">{h.duration_seconds}s</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}

      {/* TAB 2: DATASET & FEATURE ENGINEERING */}
      {!loading && activeTab === 'dataset' && (
        <div className="space-y-6">
          {!summary ? (
            <div className="p-6 rounded-xl border border-amber-200 bg-amber-50 text-center space-y-2">
              <p className="text-sm font-bold text-amber-900">ML Dataset Not Yet Prepared</p>
              <p className="text-xs text-amber-800">
                Click &quot;Rebuild Dataset&quot; above to engineer features across soil moisture, weather forecasts, crop growth stage, and historical water usage.
              </p>
            </div>
          ) : (
            <>
              {/* Dataset Statistics Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Total Records</p>
                  <p className="text-lg font-extrabold text-slate-900 font-mono">{summary.total_records}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Train / Test</p>
                  <p className="text-base font-extrabold text-emerald-900 font-mono">
                    {summary.train_records ?? '—'} / {summary.test_records ?? '—'}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Features (Num / Cat)</p>
                  <p className="text-base font-extrabold text-slate-900 font-mono">
                    {summary.total_features} ({summary.numeric_features_count ?? 0} / {summary.categorical_features_count ?? 0})
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Missing Values</p>
                  <p className="text-lg font-extrabold text-slate-900 font-mono">{summary.missing_values_count ?? 0}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Outliers / Dupes</p>
                  <p className="text-base font-extrabold text-slate-900 font-mono">
                    {summary.outliers_rejected ?? 0} / {summary.duplicates_removed ?? 0}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200">
                  <p className="text-[10px] font-bold uppercase text-emerald-700">Validation Status</p>
                  <p className="text-xs font-extrabold text-emerald-900 mt-1">
                    {summary.validation_status || summary.feature_engineering_status || 'Validated'}
                  </p>
                </div>
              </div>

              {/* 4 Agronomic Feature Engineering Categories */}
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                    <Layers className="h-4 w-4 text-emerald-700" />
                    <span>Engineered Feature Categories (4 Required Domains)</span>
                  </h3>
                  <div className="flex items-center gap-2">
                    <select
                      value={selectedFieldId}
                      onChange={(e) => setSelectedFieldId(e.target.value)}
                      className="text-xs rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
                    >
                      {fields.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.name} ({f.cropType || f.cropName})
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => handleViewEngineeredFeatures(selectedFieldId)}
                      disabled={loadingEngineered || !selectedFieldId}
                      className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-emerald-300 bg-emerald-50 hover:bg-emerald-100 text-emerald-900 text-xs font-bold disabled:opacity-50"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      <span>{loadingEngineered ? 'Computing...' : 'Inspect Field Features'}</span>
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {Object.entries(featureGroups).map(([key, cols]) => {
                    const meta = CATEGORY_LABELS[key] || {
                      title: key,
                      badgeClass: 'bg-slate-50 text-slate-800 border-slate-200',
                    };
                    return (
                      <div key={key} className="p-4 rounded-xl border border-slate-200 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-slate-900">{meta.title}</span>
                          <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-full border ${meta.badgeClass}`}>
                            {cols.length} features
                          </span>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {cols.map((col) => (
                            <span
                              key={col}
                              className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]"
                            >
                              {col}
                            </span>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Dataset Preview Table */}
              <div className="space-y-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Live Dataset Preview (Latest {previewRows.length} Engineered Rows)
                </h3>
                {previewRows.length === 0 ? (
                  <p className="text-xs text-slate-500 p-4 rounded-xl border border-slate-200 bg-slate-50">
                    No preview rows returned from backend dataset endpoint.
                  </p>
                ) : (
                  <div className="overflow-x-auto rounded-xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3">Timestamp</th>
                          <th className="py-2 px-3">Field</th>
                          <th className="py-2 px-3">Crop / Stage</th>
                          <th className="py-2 px-3">Moisture</th>
                          <th className="py-2 px-3">ET₀ / VPD</th>
                          <th className="py-2 px-3">Rain Prob</th>
                          <th className="py-2 px-3">Target Label</th>
                          <th className="py-2 px-3">Volume (L)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {previewRows.map((row, idx) => (
                          <tr key={idx}>
                            <td className="py-2 px-3 font-mono text-[11px] text-slate-600">
                              {String(row.reading_timestamp_utc || row.timestamp || '').slice(0, 16)}
                            </td>
                            <td className="py-2 px-3 font-semibold text-slate-900">
                              {row.field_name || row.field_id}
                            </td>
                            <td className="py-2 px-3 text-slate-700">
                              {row.crop_type} ({row.crop_growth_stage})
                            </td>
                            <td className="py-2 px-3 font-mono">{Number(row.soil_moisture_pct || 0).toFixed(1)}%</td>
                            <td className="py-2 px-3 font-mono text-[11px]">
                              {Number(row.reference_evapotranspiration_et0_mm ?? row.et0_mm_day ?? 0).toFixed(2)} / {Number(row.vapor_pressure_deficit_kpa || 0).toFixed(2)}
                            </td>
                            <td className="py-2 px-3 font-mono">{Number(row.weather_rainfall_prob_pct || 0).toFixed(0)}%</td>
                            <td className="py-2 px-3">
                              {Number(row.requires_irrigation ?? row.irrigation_required) === 1 ? (
                                <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-bold">
                                  Irrigate (1)
                                </span>
                              ) : (
                                <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-900 text-[10px] font-bold">
                                  Skip (0)
                                </span>
                              )}
                            </td>
                            <td className="py-2 px-3 font-mono">
                              {Number(row.recommended_water_liters || 0).toLocaleString()} L
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 3: LIVE FIELD ML INFERENCE & AGRONOMIC SIMULATOR */}
      {!loading && activeTab === 'inference' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Left: Real Field Inference */}
          <div className="p-4 sm:p-5 rounded-xl border border-emerald-900/15 bg-slate-50/50 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Droplets className="h-4 w-4 text-emerald-700" />
                <h3 className="text-sm font-bold text-slate-900">Real-Time Field Recommendation</h3>
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={selectedFieldId}
                  onChange={(e) => setSelectedFieldId(e.target.value)}
                  className="text-xs rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium"
                >
                  {fields.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name} ({f.cropType || f.cropName})
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => runFieldPrediction(selectedFieldId)}
                  disabled={predictingField || !selectedFieldId}
                  className="px-2.5 py-1.5 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold disabled:opacity-50"
                >
                  {predictingField ? 'Predicting...' : 'Predict'}
                </button>
              </div>
            </div>

            {predictionError && (
              <div className="p-3 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-800">
                {predictionError}
              </div>
            )}

            {predictingField && (
              <div className="py-8 text-center text-xs text-slate-500">
                Running live feature engineering and model inference...
              </div>
            )}

            {!predictingField && fieldPrediction && (
              <div className="space-y-4">
                <div
                  className={`p-4 rounded-xl border ${
                    fieldPrediction.prediction === 1
                      ? 'bg-amber-50 border-amber-200 text-amber-950'
                      : 'bg-emerald-50 border-emerald-200 text-emerald-950'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs uppercase tracking-wider font-bold">Decision</span>
                    <span className="font-mono text-xs font-bold">
                      {fieldPrediction.confidence_pct}% Confidence
                    </span>
                  </div>
                  <p className="text-lg font-extrabold mt-1">{fieldPrediction.label}</p>
                  <div className="grid grid-cols-3 gap-2 mt-3 pt-3 border-t border-black/10 text-xs">
                    <div>
                      <p className="text-[10px] opacity-75">Recommended Vol</p>
                      <p className="font-mono font-bold">
                        {Number(fieldPrediction.recommended_volume_liters || 0).toLocaleString()} L
                      </p>
                    </div>
                    <div>
                      <p className="text-[10px] opacity-75">Duration</p>
                      <p className="font-mono font-bold">
                        {fieldPrediction.estimated_duration_minutes ??
                          fieldPrediction.optimized_schedule?.duration_minutes ??
                          fieldPrediction.recommended_duration_minutes ??
                          0}{' '}
                        mins
                      </p>
                    </div>
                    <div>
                      <p className="text-[10px] opacity-75">Best Slot</p>
                      <p className="font-bold">
                        {fieldPrediction.optimized_schedule?.time_slot ||
                          fieldPrediction.optimized_schedule?.recommended_slot ||
                          fieldPrediction.recommended_start_time ||
                          fieldPrediction.timing_window ||
                          '—'}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Provenance Metadata */}
                <div className="grid grid-cols-2 gap-2 text-[11px] bg-white p-3 rounded-lg border border-slate-200">
                  <div>
                    <span className="text-slate-500">Classifier:</span>{' '}
                    <span className="font-mono font-bold text-slate-900">
                      {fieldPrediction.model_used || '—'} v{fieldPrediction.model_version || '1.0'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Timestamp:</span>{' '}
                    <span className="font-mono text-slate-700">
                      {formatTimestamp(fieldPrediction.prediction_timestamp)}
                    </span>
                  </div>
                  {fieldPrediction.mlflow_run_id && (
                    <div className="col-span-2">
                      <span className="text-slate-500">MLflow Run ID:</span>{' '}
                      <span className="font-mono text-slate-700">{fieldPrediction.mlflow_run_id}</span>
                    </div>
                  )}
                </div>

                {/* Explanation */}
                {fieldPrediction.explanation && (
                  <div className="p-3.5 rounded-xl bg-white border border-slate-200 text-xs space-y-1.5 text-slate-700">
                    {fieldPrediction.explanation.reason && (
                      <p><span className="font-bold text-slate-900">Agronomic Reason:</span> {fieldPrediction.explanation.reason}</p>
                    )}
                    {fieldPrediction.explanation.action && (
                      <p><span className="font-bold text-slate-900">Action Plan:</span> {fieldPrediction.explanation.action}</p>
                    )}
                    {fieldPrediction.explanation.weather_note && (
                      <p><span className="font-bold text-slate-900">Weather Context:</span> {fieldPrediction.explanation.weather_note}</p>
                    )}
                  </div>
                )}

                {/* Input Feature Snapshot */}
                {(fieldPrediction.engineered_features || fieldPrediction.input_features) && (() => {
                  const snap = fieldPrediction.engineered_features || fieldPrediction.input_features;
                  return (
                    <div className="p-3 rounded-xl bg-white border border-slate-200 text-[11px] space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-700 uppercase">Computed Input Features</span>
                        <button
                          onClick={() => handleViewEngineeredFeatures(selectedFieldId)}
                          className="text-emerald-800 hover:underline font-bold"
                        >
                          View All {Object.keys(snap).length} Features
                        </button>
                      </div>
                      <div className="grid grid-cols-3 gap-2 font-mono">
                        <div>Moisture: {snap.soil_moisture_pct}%</div>
                        <div>Temp: {snap.weather_temperature_c ?? snap.weather_temp_c}°C</div>
                        <div>ETc: {snap.crop_evapotranspiration_etc_mm ?? snap.etc_mm_day} mm</div>
                      </div>
                    </div>
                  );
                })()}
              </div>
            )}
          </div>

          {/* Right: Interactive Parameter Simulator */}
          <div className="p-4 sm:p-5 rounded-xl border border-slate-200 bg-white space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sliders className="h-4 w-4 text-emerald-700" />
                <h3 className="text-sm font-bold text-slate-900">Interactive Threshold Simulator</h3>
              </div>
              <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                Live FastAPI Call
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-[11px] font-bold text-slate-600 block mb-1">Crop Type</label>
                <select
                  value={simCrop}
                  onChange={(e) => setSimCrop(e.target.value)}
                  className="w-full text-xs rounded-lg border border-slate-300 bg-white p-2"
                >
                  <option value="Rice">Rice (Paddy)</option>
                  <option value="Wheat">Wheat</option>
                  <option value="Cotton">Cotton</option>
                  <option value="Maize">Maize (Corn)</option>
                  <option value="Sugarcane">Sugarcane</option>
                </select>
              </div>
              <div>
                <label className="text-[11px] font-bold text-slate-600 block mb-1">Growth Stage</label>
                <select
                  value={simStage}
                  onChange={(e) => setSimStage(e.target.value)}
                  className="w-full text-xs rounded-lg border border-slate-300 bg-white p-2"
                >
                  <option value="Seedling">Seedling</option>
                  <option value="Vegetative">Vegetative</option>
                  <option value="Tillering">Tillering</option>
                  <option value="Flowering">Flowering</option>
                  <option value="Yield Formation">Yield Formation</option>
                  <option value="Maturity">Maturity</option>
                </select>
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-bold text-slate-700">Soil Moisture (% VWC)</span>
                <span className="font-mono font-bold text-emerald-900">{simMoisture.toFixed(1)}%</span>
              </div>
              <input
                type="range"
                min="15"
                max="85"
                step="0.5"
                value={simMoisture}
                onChange={(e) => setSimMoisture(parseFloat(e.target.value))}
                className="w-full accent-emerald-800 cursor-pointer"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="font-bold text-slate-700">Forecast Rainfall Probability</span>
                <span className="font-mono font-bold text-slate-800">{simRainProb.toFixed(0)}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                value={simRainProb}
                onChange={(e) => setSimRainProb(parseFloat(e.target.value))}
                className="w-full accent-emerald-800 cursor-pointer"
              />
            </div>

            {simError && (
              <div className="p-3 rounded-lg border border-rose-200 bg-rose-50 text-xs text-rose-800">
                {simError}
              </div>
            )}

            {simulating && (
              <div className="text-xs text-slate-500 flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5 animate-pulse text-emerald-700" />
                <span>Evaluating scenario...</span>
              </div>
            )}

            {!simulating && simPrediction && (
              <div
                className={`p-3.5 rounded-xl border text-xs space-y-2 ${
                  simPrediction.prediction === 1
                    ? 'bg-amber-50 border-amber-200 text-amber-950'
                    : 'bg-emerald-50 border-emerald-200 text-emerald-950'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-extrabold text-sm">{simPrediction.label}</span>
                  <span className="font-mono font-bold">{simPrediction.confidence_pct}% Confidence</span>
                </div>
                <p className="font-mono text-[11px]">
                  Estimated Volume: {Number(simPrediction.recommended_volume_liters || 0).toLocaleString()} L (
                  {simPrediction.estimated_duration_minutes ??
                    simPrediction.recommended_duration_minutes ??
                    Math.max(0, Math.round(Number(simPrediction.recommended_volume_liters || 0) / 100))}{' '}
                  mins)
                </p>
                {simPrediction.explanation?.action && (
                  <p className="text-[11px] opacity-90">{simPrediction.explanation.action}</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: MLFLOW TRACKING & MODEL REGISTRY */}
      {activeTab === 'mlflow' && <MlflowTrackingSection />}

      {/* Engineered Feature Values Modal */}
      {engineeredModalData && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Engineered Feature Vector — {engineeredModalData.field_name}
                </h3>
                <p className="text-xs text-slate-500">
                  {engineeredModalData.crop_type} ({engineeredModalData.crop_growth_stage}) | Computed at{' '}
                  {formatTimestamp(engineeredModalData.computed_at)}
                </p>
              </div>
              <button
                onClick={() => setEngineeredModalData(null)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {Object.entries(engineeredModalData.feature_groups || featureGroups).map(([groupKey, cols]) => {
                const featValues = engineeredModalData.engineered_features || engineeredModalData;
                const colList = Array.isArray(cols) ? (cols as string[]) : [];
                return (
                  <div key={groupKey} className="p-3 rounded-xl border border-slate-200 space-y-2">
                    <p className="font-bold text-emerald-900">
                      {CATEGORY_LABELS[groupKey]?.title || groupKey}
                    </p>
                    <div className="space-y-1 font-mono text-[11px]">
                      {colList.map((col) => (
                        <div key={col} className="flex justify-between gap-2 border-b border-slate-50 pb-0.5">
                          <span className="text-slate-600 truncate">{col}</span>
                          <span className="font-bold text-slate-900">{String(featValues[col] ?? '—')}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </section>
  );
};

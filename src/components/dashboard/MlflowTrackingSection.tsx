'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity,
  Archive,
  ArrowUpCircle,
  CheckCircle2,
  AlertCircle,
  Eye,
  GitCompare,
  Layers,
  RefreshCw,
  ShieldCheck,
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
import { fieldDataService } from '@/lib/fieldDataService';

export const MlflowTrackingSection: React.FC = () => {
  const [experiments, setExperiments] = useState<any[]>([]);
  const [selectedExperiment, setSelectedExperiment] = useState<string>('ALL');
  const [runs, setRuns] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [productionMap, setProductionMap] = useState<Record<string, any>>({});
  const [trackingUri, setTrackingUri] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Interactive modals & comparison state
  const [selectedRunIds, setSelectedRunIds] = useState<string[]>([]);
  const [runDetail, setRunDetail] = useState<any | null>(null);
  const [compareResult, setCompareResult] = useState<any | null>(null);
  const [versionsModalModel, setVersionsModalModel] = useState<any | null>(null);
  const [confirmAction, setConfirmAction] = useState<{
    type: 'promote' | 'archive';
    modelName: string;
    version: string;
    architecture: string;
  } | null>(null);
  const [acting, setActing] = useState<boolean>(false);

  const loadMlflowData = useCallback(async (expFilter: string = selectedExperiment) => {
    setLoading(true);
    setError(null);
    try {
      const [runsData, modelsData] = await Promise.all([
        fieldDataService.fetchMlflowRuns(expFilter, 30),
        fieldDataService.fetchMlflowModels(),
      ]);
      setExperiments(runsData.experiments || []);
      setRuns(runsData.runs || []);
      setTrackingUri(runsData.tracking_uri || modelsData.tracking_uri || '');
      setModels(modelsData.models || []);
      setProductionMap(modelsData.production?.production_models || {});
    } catch (err: any) {
      setError(err?.message || 'Failed to load MLflow experiment tracking data.');
    } finally {
      setLoading(false);
    }
  }, [selectedExperiment]);

  useEffect(() => {
    loadMlflowData(selectedExperiment);
  }, [selectedExperiment, loadMlflowData]);

  const toggleRunSelect = (runId: string) => {
    setSelectedRunIds((prev) =>
      prev.includes(runId) ? prev.filter((id) => id !== runId) : [...prev, runId].slice(-4)
    );
  };

  const handleViewRun = async (runId: string) => {
    try {
      const detail = await fieldDataService.fetchMlflowRunDetail(runId);
      setRunDetail(detail);
    } catch (err: any) {
      setActionMsg({ type: 'error', text: err?.message || 'Could not fetch run details.' });
    }
  };

  const handleCompareRuns = async () => {
    if (selectedRunIds.length < 2) return;
    try {
      const res = await fieldDataService.compareMlflowRuns(selectedRunIds);
      setCompareResult(res);
    } catch (err: any) {
      setActionMsg({ type: 'error', text: err?.message || 'Failed to compare selected runs.' });
    }
  };

  const executeLifecycleAction = async () => {
    if (!confirmAction) return;
    setActing(true);
    setActionMsg(null);
    try {
      const res =
        confirmAction.type === 'promote'
          ? await fieldDataService.promoteMlflowModel(confirmAction.modelName, confirmAction.version, true)
          : await fieldDataService.archiveMlflowModel(confirmAction.modelName, confirmAction.version);
      setActionMsg({ type: 'success', text: res.message || 'Model lifecycle updated.' });
      setConfirmAction(null);
      await loadMlflowData();
    } catch (err: any) {
      setActionMsg({
        type: 'error',
        text: err?.message || 'Authorization or lifecycle guard error. Ensure you are signed in.',
      });
      setConfirmAction(null);
    } finally {
      setActing(false);
    }
  };

  // Build chart data from classification runs
  const chartData = runs
    .filter((r) => r.metrics && (r.metrics.f1_score !== undefined || r.metrics.accuracy !== undefined))
    .slice(0, 8)
    .reverse()
    .map((r) => ({
      name: `${r.parameters?.algorithm || r.tags?.model_architecture || 'Model'} (${r.run_id.slice(0, 6)})`,
      Accuracy: Number(((r.metrics.accuracy || 0) * 100).toFixed(1)),
      F1: Number(((r.metrics.f1_score || 0) * 100).toFixed(1)),
      ROC_AUC: Number(((r.metrics.roc_auc || 0) * 100).toFixed(1)),
    }));

  return (
    <div className="space-y-5 animate-in fade-in duration-200">
      {/* Header & Experiment Filter */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-emerald-700" />
            <h3 className="text-xs sm:text-sm font-bold text-slate-900 uppercase">
              MLflow Experiment Tracking &amp; Model Registry
            </h3>
          </div>
          <p className="text-[11px] text-slate-500 mt-0.5 font-mono">
            Persistent Store: {trackingUri || 'sqlite:///backend/data/mlflow.db'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedExperiment}
            onChange={(e) => setSelectedExperiment(e.target.value)}
            className="text-xs rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-semibold text-slate-800"
          >
            <option value="ALL">All Experiments ({experiments.reduce((s, e) => s + (e.run_count || 0), 0)} runs)</option>
            {experiments.map((exp) => (
              <option key={exp.experiment_id} value={exp.name}>
                {exp.name} ({exp.run_count})
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={handleCompareRuns}
            disabled={selectedRunIds.length < 2}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold disabled:opacity-40 transition-colors"
          >
            <GitCompare className="h-3.5 w-3.5" />
            <span>Compare Runs ({selectedRunIds.length})</span>
          </button>

          <button
            type="button"
            onClick={() => loadMlflowData()}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-700 text-xs font-bold"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {actionMsg && (
        <div
          className={`p-3 rounded-xl text-xs flex items-center gap-2 ${
            actionMsg.type === 'success'
              ? 'bg-emerald-50 border border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border border-rose-200 text-rose-900'
          }`}
        >
          {actionMsg.type === 'success' ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          ) : (
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
          )}
          <span>{actionMsg.text}</span>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => loadMlflowData()}
            className="px-3 py-1 rounded bg-rose-700 text-white font-bold"
          >
            Retry
          </button>
        </div>
      )}

      {/* Registered Models & Production / Candidate Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {models.map((rm) => {
          const prod = productionMap[rm.name];
          const candidates = (rm.versions || []).filter((v: any) => v.lifecycle_stage === 'Candidate');
          return (
            <div key={rm.name} className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[10px] font-bold uppercase text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                    Registered Model
                  </span>
                  <h4 className="text-xs font-extrabold text-slate-900 mt-1 break-all">{rm.name}</h4>
                </div>
                <button
                  type="button"
                  onClick={() => setVersionsModalModel(rm)}
                  className="text-[11px] font-bold text-emerald-800 hover:underline shrink-0 flex items-center gap-1"
                >
                  <Layers className="h-3.5 w-3.5" />
                  Versions ({rm.versions?.length || 0})
                </button>
              </div>

              {prod ? (
                <div className="p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-emerald-950 flex items-center gap-1">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                      Production v{prod.version}
                    </span>
                    <span className="font-mono text-[10px] text-emerald-800">{prod.architecture}</span>
                  </div>
                  <div className="text-[10px] text-slate-600 mt-1 font-mono truncate">
                    Run: {prod.run_id}
                  </div>
                </div>
              ) : (
                <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-[11px] text-amber-900 font-semibold">
                  Candidate Stage Only ({candidates.length} candidate version{candidates.length === 1 ? '' : 's'})
                </div>
              )}

              {/* Quick Version Actions */}
              <div className="space-y-1.5 max-h-36 overflow-y-auto pt-1">
                {(rm.versions || []).slice(0, 3).map((v: any) => (
                  <div
                    key={v.version}
                    className="flex items-center justify-between text-[11px] p-1.5 rounded bg-slate-50 border border-slate-100"
                  >
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span className="font-mono font-bold text-slate-800">v{v.version}</span>
                      <span className="truncate text-slate-600">{v.architecture}</span>
                      <span
                        className={`px-1.5 py-0.2 rounded text-[9px] font-bold ${
                          v.lifecycle_stage === 'Production'
                            ? 'bg-emerald-200 text-emerald-900'
                            : v.lifecycle_stage === 'Archived'
                              ? 'bg-slate-200 text-slate-600'
                              : 'bg-amber-100 text-amber-900'
                        }`}
                      >
                        {v.lifecycle_stage}
                      </span>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {v.lifecycle_stage !== 'Production' && (
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmAction({
                              type: 'promote',
                              modelName: rm.name,
                              version: v.version,
                              architecture: v.architecture,
                            })
                          }
                          className="px-1.5 py-0.5 rounded bg-emerald-700 hover:bg-emerald-800 text-white text-[10px] font-bold flex items-center gap-0.5"
                          title="Promote to Production"
                        >
                          <ArrowUpCircle className="h-3 w-3" />
                          Promote
                        </button>
                      )}
                      {v.lifecycle_stage !== 'Production' && v.lifecycle_stage !== 'Archived' && (
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmAction({
                              type: 'archive',
                              modelName: rm.name,
                              version: v.version,
                              architecture: v.architecture,
                            })
                          }
                          className="px-1.5 py-0.5 rounded bg-slate-200 hover:bg-slate-300 text-slate-700 text-[10px] font-bold flex items-center gap-0.5"
                          title="Archive Version"
                        >
                          <Archive className="h-3 w-3" />
                          Archive
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Run Performance Comparison Chart */}
      {chartData.length > 0 && (
        <div className="bg-slate-50/70 p-4 rounded-xl border border-slate-200">
          <h4 className="text-xs font-bold text-slate-900 uppercase mb-3">
            MLflow Classification Run Performance History (%)
          </h4>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="Accuracy" fill="#065f46" radius={[4, 4, 0, 0]} />
                <Bar dataKey="F1" fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="ROC_AUC" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Training Run History Table */}
      <div className="bg-slate-50/70 rounded-xl p-4 border border-slate-200">
        <div className="flex items-center justify-between pb-3 mb-2 border-b border-slate-200">
          <h4 className="text-xs font-bold text-slate-900 uppercase">
            Tracked MLflow Runs ({runs.length})
          </h4>
          <span className="text-[11px] text-slate-500">Select 2+ runs to compare metrics &amp; parameters</span>
        </div>

        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 text-[11px]">
                <th className="pb-2 font-bold">Compare</th>
                <th className="pb-2 font-bold">Run ID</th>
                <th className="pb-2 font-bold">Experiment</th>
                <th className="pb-2 font-bold">Algorithm</th>
                <th className="pb-2 font-bold">Timestamp</th>
                <th className="pb-2 font-bold">Metrics</th>
                <th className="pb-2 font-bold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => {
                const algo = r.parameters?.algorithm || r.tags?.model_architecture || r.run_name;
                const ts = r.start_time ? new Date(r.start_time).toLocaleString() : '—';
                const metricSummary =
                  r.metrics?.f1_score !== undefined
                    ? `Acc ${(r.metrics.accuracy * 100).toFixed(1)}% • F1 ${(r.metrics.f1_score * 100).toFixed(1)}%`
                    : r.metrics?.volume_r2 !== undefined
                      ? `R² ${r.metrics.volume_r2} • MAE ${Number(r.metrics.volume_mae_liters).toLocaleString()} L`
                      : 'Logged';
                return (
                  <tr key={r.run_id} className="hover:bg-white">
                    <td className="py-2">
                      <input
                        type="checkbox"
                        checked={selectedRunIds.includes(r.run_id)}
                        onChange={() => toggleRunSelect(r.run_id)}
                        className="accent-emerald-700 cursor-pointer"
                      />
                    </td>
                    <td className="py-2 font-mono text-[11px] text-slate-700">{r.run_id.slice(0, 12)}</td>
                    <td className="py-2 text-[11px] text-slate-600">{r.experiment_name}</td>
                    <td className="py-2 font-bold text-slate-900">{algo}</td>
                    <td className="py-2 text-[11px] text-slate-500">{ts}</td>
                    <td className="py-2 font-mono text-[11px] text-emerald-900">{metricSummary}</td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => handleViewRun(r.run_id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white hover:bg-emerald-50 border border-slate-200 text-emerald-800 text-[11px] font-bold"
                      >
                        <Eye className="h-3 w-3" />
                        Details
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Run Detail Modal */}
      {runDetail && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full p-5 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h4 className="text-sm font-bold text-slate-900">MLflow Run Details — {runDetail.run_id.slice(0, 12)}</h4>
              <button type="button" onClick={() => setRunDetail(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="text-xs space-y-3">
              <div>
                <span className="font-bold text-slate-700 block mb-1">Parameters</span>
                <pre className="bg-slate-50 p-2.5 rounded-lg border border-slate-200 text-[11px] overflow-x-auto">
                  {JSON.stringify(runDetail.parameters, null, 2)}
                </pre>
              </div>
              <div>
                <span className="font-bold text-slate-700 block mb-1">Metrics</span>
                <pre className="bg-emerald-50/50 p-2.5 rounded-lg border border-emerald-200 text-[11px] overflow-x-auto">
                  {JSON.stringify(runDetail.metrics, null, 2)}
                </pre>
              </div>
              <div>
                <span className="font-bold text-slate-700 block mb-1">Logged Artifacts</span>
                <ul className="list-disc pl-5 text-[11px] text-slate-600">
                  {(runDetail.artifacts || []).length > 0
                    ? runDetail.artifacts.map((a: any, idx: number) => <li key={idx}>{a.path}</li>)
                    : <li>No artifacts recorded on this run</li>}
                </ul>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Compare Runs Modal */}
      {compareResult && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full p-5 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h4 className="text-sm font-bold text-slate-900">Side-by-Side Run Comparison</h4>
              <button type="button" onClick={() => setCompareResult(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {(compareResult.runs || []).map((r: any) => (
                <div key={r.run_id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div className="font-bold text-slate-900">{r.parameters?.algorithm || r.run_name}</div>
                  <div className="font-mono text-[10px] text-slate-500">{r.run_id}</div>
                  <div className="text-[11px] text-emerald-900 font-mono">
                    {Object.entries(r.metrics || {}).map(([k, v]) => (
                      <div key={k}>{k}: {String(v)}</div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Versions History Modal */}
      {versionsModalModel && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full p-5 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h4 className="text-sm font-bold text-slate-900">Model Versions — {versionsModalModel.name}</h4>
              <button type="button" onClick={() => setVersionsModalModel(null)} className="p-1 rounded hover:bg-slate-100">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-2 text-xs">
              {(versionsModalModel.versions || []).map((v: any) => (
                <div key={v.version} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
                  <div>
                    <div className="font-bold text-slate-900">
                      v{v.version} • {v.architecture}{' '}
                      <span className="ml-1 px-1.5 py-0.5 rounded text-[10px] bg-emerald-100 text-emerald-900">
                        {v.lifecycle_stage}
                      </span>
                    </div>
                    <div className="text-[10px] font-mono text-slate-500 mt-0.5">Run: {v.run_id}</div>
                  </div>
                  <div className="flex gap-1.5">
                    {v.lifecycle_stage !== 'Production' && (
                      <button
                        type="button"
                        onClick={() => {
                          setVersionsModalModel(null);
                          setConfirmAction({
                            type: 'promote',
                            modelName: versionsModalModel.name,
                            version: v.version,
                            architecture: v.architecture,
                          });
                        }}
                        className="px-2.5 py-1 rounded bg-emerald-700 text-white text-[11px] font-bold"
                      >
                        Promote
                      </button>
                    )}
                    {v.lifecycle_stage !== 'Production' && v.lifecycle_stage !== 'Archived' && (
                      <button
                        type="button"
                        onClick={() => {
                          setVersionsModalModel(null);
                          setConfirmAction({
                            type: 'archive',
                            modelName: versionsModalModel.name,
                            version: v.version,
                            architecture: v.architecture,
                          });
                        }}
                        className="px-2.5 py-1 rounded bg-slate-200 text-slate-700 text-[11px] font-bold"
                      >
                        Archive
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Confirm Promote / Archive Dialog */}
      {confirmAction && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl space-y-4">
            <h4 className="text-sm font-bold text-slate-900">
              Confirm {confirmAction.type === 'promote' ? 'Promote to Production' : 'Archive Model Version'}
            </h4>
            <p className="text-xs text-slate-600 leading-relaxed">
              Are you sure you want to {confirmAction.type}{' '}
              <strong>
                {confirmAction.modelName} v{confirmAction.version}
              </strong>{' '}
              ({confirmAction.architecture})?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmAction(null)}
                className="px-4 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={executeLifecycleAction}
                disabled={acting}
                className="px-4 py-1.5 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold disabled:opacity-50"
              >
                {acting ? 'Processing...' : 'Confirm'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

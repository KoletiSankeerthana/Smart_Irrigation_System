"""Automatic Background Alert Monitoring Worker for KrishiJal.

Periodically evaluates persisted telemetry, field thresholds, sensor health,
weather advisories, and valid ML predictions across all eligible registered
farmer fields independently of dashboard HTTP requests, persists cycle summaries
strictly scoped per farmer, and dispatches Web Push notifications ONLY for newly
created eligible alerts.
"""
import atexit
from datetime import datetime, timedelta, timezone
import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.alert import MonitorCycleRun, MonitorFarmerCycleSummary
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import ValveCommandRecord
from app.models.notification import NotificationDelivery
from app.services.alert_service import reconcile_single_field_alerts
from app.services.email_service import dispatch_email_for_alerts
from app.services.irrigation_scheduler_service import sync_field_schedule_in_monitor
from app.services.telegram_service import dispatch_telegram_for_alerts
from app.services.valve_control_service import (
    check_mid_execution_offline_devices,
    issue_valve_command,
    reconcile_expired_valve_commands,
)
from app.services.webpush_service import dispatch_webpush_for_alerts

logger = logging.getLogger("krishijal.alert_monitor")

_SECRET_RE = re.compile(
    r"(Bearer\s+\S+|SG\.[A-Za-z0-9._-]+|re_[A-Za-z0-9_-]{8,}|postgresql://\S+|[A-Za-z]:\\[^\s]+)",
    re.IGNORECASE,
)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sanitize_error(exc: Exception, label: Optional[str] = None) -> str:
    """Produce a safe summary string without credentials, filesystem paths, or internal stack traces."""
    raw = str(exc or "").strip()
    cleaned = _SECRET_RE.sub("[REDACTED]", raw)
    # Strip multi-line SQL/trace fragments
    first_line = cleaned.splitlines()[0] if cleaned else ""
    type_name = type(exc).__name__
    prefix = f"{label}: " if label else ""
    summary = f"{prefix}{type_name}"
    if first_line and len(first_line) <= 120 and "SELECT " not in first_line.upper() and "INSERT " not in first_line.upper():
        summary = f"{prefix}{type_name} ({first_line})"
    return summary[:280]


class AlertMonitorWorker:
    """Thread-safe periodic background alert monitor with overlap, lifecycle, and DB persistence guards."""

    def __init__(
        self,
        session_factory: Optional[Callable[[], Any]] = None,
        interval_seconds: Optional[float] = None,
        initial_delay_seconds: Optional[float] = None,
        webpush_dispatcher: Optional[Callable[..., Any]] = None,
        email_dispatcher: Optional[Callable[..., Any]] = None,
        telegram_dispatcher: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._session_factory = session_factory
        self._interval_override = interval_seconds
        self._initial_delay_override = initial_delay_seconds
        self._webpush_dispatcher = webpush_dispatcher
        self._email_dispatcher = email_dispatcher
        self._telegram_dispatcher = telegram_dispatcher

        self._lifecycle_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._cycle_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._stopping: bool = False
        self._thread: Optional[threading.Thread] = None

        self._running: bool = False
        self._cycle_in_progress: bool = False
        self._cycles_completed: int = 0
        self._started_at: Optional[datetime] = None
        self._stopped_at: Optional[datetime] = None
        self._last_cycle_started_at: Optional[datetime] = None
        self._last_cycle_finished_at: Optional[datetime] = None
        self._last_cycle_duration_ms: Optional[float] = None
        self._last_cycle_fields_checked: int = 0
        self._last_cycle_alerts_created: int = 0
        self._last_cycle_alerts_updated: int = 0
        self._last_cycle_alerts_resolved: int = 0
        self._last_cycle_pushes_sent: int = 0
        self._last_cycle_emails_sent: int = 0
        self._last_cycle_telegram_sent: int = 0
        self._last_cycle_errors: int = 0
        self._last_error: Optional[str] = None
        self._last_fatal_error: Optional[str] = None

    def _get_interval_seconds(self) -> float:
        raw = self._interval_override if self._interval_override is not None else settings.ALERT_MONITOR_INTERVAL_SECONDS
        return max(0.05, float(raw))

    def _get_initial_delay_seconds(self) -> float:
        raw = (
            self._initial_delay_override
            if self._initial_delay_override is not None
            else settings.ALERT_MONITOR_INITIAL_DELAY_SECONDS
        )
        return max(0.0, float(raw))

    def _make_session(self) -> Session:
        factory = self._session_factory or SessionLocal
        return factory()

    def _dispatch_push(self, db: Session, farmer: Farmer, created_alerts: List[Any]):
        fn = self._webpush_dispatcher or dispatch_webpush_for_alerts
        return fn(db, farmer, created_alerts)

    def _dispatch_email(self, db: Session, farmer: Farmer, created_alerts: List[Any]):
        fn = self._email_dispatcher or dispatch_email_for_alerts
        return fn(db, farmer, created_alerts)

    def _dispatch_telegram(self, db: Session, farmer: Farmer, created_alerts: List[Any]):
        fn = self._telegram_dispatcher or dispatch_telegram_for_alerts
        return fn(db, farmer, created_alerts)

    def _reconcile_orphaned_running_cycles(self) -> int:
        """Mark leftover 'running' cycle rows from prior crashed runs as 'aborted'."""
        db = self._make_session()
        try:
            now = datetime.now(timezone.utc)
            stale_runs = (
                db.query(MonitorCycleRun)
                .filter(MonitorCycleRun.status == "running")
                .all()
            )
            if not stale_runs:
                return 0
            for r in stale_runs:
                r.status = "aborted"
                r.finished_at = now
                if not r.error_summary:
                    r.error_summary = "Worker restarted before previous cycle completed."
            db.commit()
            return len(stale_runs)
        except Exception as exc:
            logger.warning("Orphaned monitor cycle reconciliation skipped: %s", _sanitize_error(exc))
            try:
                db.rollback()
            except Exception:
                pass
            return 0
        finally:
            db.close()

    def _prune_old_cycle_history(self, retention_days: int = 14) -> None:
        """Keep monitor_cycle_runs and monitor_farmer_cycles bounded without touching alert history."""
        db = self._make_session()
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
            db.query(MonitorFarmerCycleSummary).filter(
                MonitorFarmerCycleSummary.started_at < cutoff
            ).delete(synchronize_session=False)
            db.query(MonitorCycleRun).filter(
                MonitorCycleRun.started_at < cutoff
            ).delete(synchronize_session=False)
            db.commit()
        except Exception as exc:
            logger.warning("Monitor history retention pruning notice: %s", _sanitize_error(exc))
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            db.close()

    def start(self, enabled: Optional[bool] = None) -> bool:
        """Start the background monitoring thread idempotently. Prevents duplicate workers."""
        is_enabled = settings.ALERT_MONITOR_ENABLED if enabled is None else bool(enabled)
        with self._lifecycle_lock:
            if not is_enabled:
                logger.info("Automatic background alert monitor is disabled via configuration.")
                with self._state_lock:
                    self._running = False
                return False

            if self._thread is not None and self._thread.is_alive():
                logger.debug("Background alert monitor already running; skipping duplicate start.")
                return False

            self._reconcile_orphaned_running_cycles()
            self._prune_old_cycle_history()
            self._stop_event.clear()
            self._stopping = False
            now = datetime.now(timezone.utc)
            with self._state_lock:
                self._running = True
                self._started_at = now
                self._stopped_at = None
                self._last_fatal_error = None

            thread = threading.Thread(
                target=self._run_loop,
                name="krishijal-alert-monitor",
                daemon=True,
            )
            self._thread = thread
            thread.start()
            logger.info(
                "Automatic background alert monitor started (interval=%.2fs, initial_delay=%.2fs).",
                self._get_interval_seconds(),
                self._get_initial_delay_seconds(),
            )
            return True

    def stop(self, timeout: float = 5.0) -> bool:
        """Signal the background worker to stop and wait up to `timeout` seconds."""
        with self._lifecycle_lock:
            thread = self._thread
            self._stopping = True
            self._stop_event.set()
            if thread is not None and thread.is_alive() and thread is not threading.current_thread():
                thread.join(timeout=timeout)
            stopped_cleanly = thread is None or not thread.is_alive()
            if stopped_cleanly:
                self._thread = None
                self._stopping = False
            with self._state_lock:
                self._running = False if stopped_cleanly else True
                self._stopped_at = datetime.now(timezone.utc)
                self._last_fatal_error = None
            logger.info("Automatic background alert monitor stopped (clean=%s).", stopped_cleanly)
            return stopped_cleanly

    def _run_loop(self) -> None:
        try:
            delay = self._get_initial_delay_seconds()
            if delay > 0.0 and self._stop_event.wait(delay):
                return

            while not self._stop_event.is_set():
                try:
                    self.run_cycle()
                except Exception as exc:
                    err_msg = _sanitize_error(exc, "Cycle loop error")
                    logger.error("Unexpected alert monitor loop failure: %s", err_msg)
                    with self._state_lock:
                        self._last_error = err_msg
                        self._last_fatal_error = err_msg

                if self._stop_event.wait(self._get_interval_seconds()):
                    break
        except Exception as crash_exc:
            err_msg = _sanitize_error(crash_exc, "Monitor worker crashed")
            logger.error("Background monitor thread exited abnormally: %s", err_msg)
            with self._state_lock:
                self._running = False
                self._last_error = err_msg
                self._last_fatal_error = err_msg

    def _fetch_eligible_field_targets(self) -> List[Tuple[str, str, Optional[str]]]:
        """Query (field_id, farmer_id, field_name) pairs in a short-lived DB session."""
        db = self._make_session()
        try:
            rows = (
                db.query(Field.field_id, Field.farmer_id, Field.field_name)
                .join(Farmer, Farmer.farmer_id == Field.farmer_id)
                .order_by(Field.farmer_id.asc(), Field.field_id.asc())
                .all()
            )
            return [(row[0], row[1], row[2]) for row in rows]
        finally:
            db.close()

    def _record_cycle_start(self, cycle_id: str, interval_sec: float, started_at: datetime) -> None:
        db = self._make_session()
        try:
            run = MonitorCycleRun(
                id=cycle_id,
                status="running",
                interval_seconds=interval_sec,
                started_at=started_at,
                errors_count=0,
            )
            db.add(run)
            db.commit()
        except Exception as exc:
            logger.warning("Failed to record monitor cycle start: %s", _sanitize_error(exc))
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            db.close()

    def _persist_cycle_completion(
        self,
        cycle_id: str,
        status_val: str,
        finished_at: datetime,
        duration_ms: float,
        errors_count: int,
        error_summary: Optional[str],
        farmer_stats: Dict[str, Dict[str, Any]],
    ) -> None:
        db = self._make_session()
        try:
            run = db.query(MonitorCycleRun).filter(MonitorCycleRun.id == cycle_id).first()
            if run is not None:
                run.status = status_val
                run.finished_at = finished_at
                run.duration_ms = duration_ms
                run.errors_count = errors_count
                run.error_summary = error_summary[:300] if error_summary else None

            for f_id, st in farmer_stats.items():
                farmer_exists = db.query(Farmer.farmer_id).filter(Farmer.farmer_id == f_id).first()
                if not farmer_exists:
                    continue
                err_txt = "; ".join(st["errors"])[:280] if st["errors"] else None
                db.add(
                    MonitorFarmerCycleSummary(
                        id=f"mfc-{uuid.uuid4().hex[:12]}",
                        cycle_id=cycle_id,
                        farmer_id=f_id,
                        status="error" if st["errors_count"] > 0 else "success",
                        fields_checked=st["fields_checked"],
                        alerts_created=st["alerts_created"],
                        alerts_updated=st["alerts_updated"],
                        alerts_resolved=st["alerts_resolved"],
                        pushes_sent=st["pushes_sent"],
                        pushes_failed=st["pushes_failed"],
                        pushes_removed_invalid=st["pushes_removed_invalid"],
                        pushes_skipped_duplicate=st["pushes_skipped_duplicate"],
                        emails_sent=st["emails_sent"],
                        emails_failed=st["emails_failed"],
                        emails_skipped=st["emails_skipped"],
                        telegram_sent=st["telegram_sent"],
                        telegram_failed=st["telegram_failed"],
                        telegram_skipped=st["telegram_skipped"],
                        errors_count=st["errors_count"],
                        error_message=err_txt,
                        started_at=st["started_at"],
                        finished_at=finished_at,
                    )
                )
            db.commit()
        except Exception as exc:
            logger.warning("Failed to persist monitor cycle summary: %s", _sanitize_error(exc))
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            db.close()

    def run_cycle(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """Execute one non-overlapping evaluation sweep across all registered farmer fields."""
        if not self._cycle_lock.acquire(blocking=False):
            return {
                "skipped_overlap": True,
                "fields_checked": 0,
                "alerts_created": 0,
                "alerts_updated": 0,
                "alerts_resolved": 0,
                "pushes_sent": 0,
                "errors": 0,
            }

        started_at = datetime.now(timezone.utc)
        cycle_id = f"mon-{uuid.uuid4().hex[:10]}"
        interval_sec = self._get_interval_seconds()
        t0 = time.monotonic()

        fields_checked = 0
        alerts_created = 0
        alerts_updated = 0
        alerts_resolved = 0
        pushes_sent = 0
        emails_sent = 0
        telegram_sent = 0
        errors_count = 0
        cycle_last_err: Optional[str] = None
        farmer_stats: Dict[str, Dict[str, Any]] = {}

        with self._state_lock:
            self._cycle_in_progress = True
            self._last_cycle_started_at = started_at

        self._record_cycle_start(cycle_id, interval_sec, started_at)

        try:
            targets = self._fetch_eligible_field_targets()
            eval_time = _ensure_utc(now) or started_at

            for field_id, farmer_id, field_name in targets:
                if self._stopping:
                    break

                f_stat = farmer_stats.setdefault(
                    farmer_id,
                    {
                        "fields_checked": 0,
                        "alerts_created": 0,
                        "alerts_updated": 0,
                        "alerts_resolved": 0,
                        "pushes_sent": 0,
                        "pushes_failed": 0,
                        "pushes_removed_invalid": 0,
                        "pushes_skipped_duplicate": 0,
                        "emails_sent": 0,
                        "emails_failed": 0,
                        "emails_skipped": 0,
                        "telegram_sent": 0,
                        "telegram_failed": 0,
                        "telegram_skipped": 0,
                        "errors_count": 0,
                        "errors": [],
                        "started_at": datetime.now(timezone.utc),
                    },
                )

                db = self._make_session()
                try:
                    field_reconcile_stats: Dict[str, int] = {}
                    try:
                        farmer, created = reconcile_single_field_alerts(
                            db=db,
                            farmer_id=farmer_id,
                            field_id=field_id,
                            now=eval_time,
                            stats_out=field_reconcile_stats,
                        )
                    except TypeError:
                        # Compatibility fallback if external/test mock defines 4-arg signature without stats_out
                        farmer, created = reconcile_single_field_alerts(
                            db=db,
                            farmer_id=farmer_id,
                            field_id=field_id,
                            now=eval_time,
                        )
                        field_reconcile_stats = {
                            "created": len(created or []),
                            "updated": 0,
                            "resolved": 0,
                        }

                    created = list(created or [])
                    if farmer is not None:
                        try:
                            sched_alerts = sync_field_schedule_in_monitor(
                                db=db,
                                farmer_id=farmer_id,
                                field_id=field_id,
                                now=eval_time,
                            )
                            if sched_alerts:
                                created.extend(sched_alerts)
                                f_row = db.query(Field).filter(Field.field_id == field_id, Field.farmer_id == farmer_id).first()
                                if f_row and bool(getattr(f_row, "automation_enabled", False)):
                                    try:
                                        urgent = sched_alerts[0]
                                        issue_valve_command(
                                            db=db,
                                            farmer=farmer,
                                            field_id=field_id,
                                            command_type="OPEN",
                                            duration_minutes=min(int(getattr(f_row, "max_irrigation_duration_minutes", 60) or 60), 20),
                                            confirmed=True,
                                            trigger_mode="automatic",
                                            reason=f"Auto-irrigation triggered by background monitor ({urgent.title})",
                                        )
                                    except Exception:
                                        pass
                        except Exception as sched_exc:
                            logger.warning("Schedule sync skipped for field %s: %s", field_id, _sanitize_error(sched_exc))

                    fields_checked += 1
                    f_stat["fields_checked"] += 1
                    c_cnt = len(created)
                    u_cnt = int(field_reconcile_stats.get("updated", 0) or 0)
                    r_cnt = int(field_reconcile_stats.get("resolved", 0) or 0)
                    alerts_created += c_cnt
                    alerts_updated += u_cnt
                    alerts_resolved += r_cnt
                    f_stat["alerts_created"] += c_cnt
                    f_stat["alerts_updated"] += u_cnt
                    f_stat["alerts_resolved"] += r_cnt

                    if created and farmer is not None:
                        try:
                            push_summary = self._dispatch_push(db, farmer, created)
                            p_sent = int(getattr(push_summary, "sent", 0) or 0)
                            p_fail = int(getattr(push_summary, "failed", 0) or 0)
                            p_rem = int(getattr(push_summary, "removed_invalid", 0) or 0)
                            p_dup = int(getattr(push_summary, "skipped_duplicate", 0) or 0)
                            pushes_sent += p_sent
                            f_stat["pushes_sent"] += p_sent
                            f_stat["pushes_failed"] += p_fail
                            f_stat["pushes_removed_invalid"] += p_rem
                            f_stat["pushes_skipped_duplicate"] += p_dup
                        except Exception as push_exc:
                            errors_count += 1
                            f_stat["errors_count"] += 1
                            safe_err = _sanitize_error(push_exc, f"Web Push failed ({field_name or field_id})")
                            f_stat["errors"].append(safe_err)
                            cycle_last_err = safe_err
                            logger.warning("Background alert Web Push failed for field %s: %s", field_id, safe_err)
                            try:
                                db.rollback()
                            except Exception:
                                pass

                        try:
                            email_summary = self._dispatch_email(db, farmer, created)
                            e_sent = int(getattr(email_summary, "sent", 0) or 0)
                            e_fail = int(getattr(email_summary, "failed", 0) or 0)
                            e_skip = (
                                int(getattr(email_summary, "skipped_duplicate", 0) or 0)
                                + int(getattr(email_summary, "skipped_ineligible", 0) or 0)
                                + int(getattr(email_summary, "skipped_simulated", 0) or 0)
                            )
                            emails_sent += e_sent
                            f_stat["emails_sent"] += e_sent
                            f_stat["emails_failed"] += e_fail
                            f_stat["emails_skipped"] += e_skip
                        except Exception as email_exc:
                            errors_count += 1
                            f_stat["errors_count"] += 1
                            safe_err = _sanitize_error(email_exc, f"Resend email failed ({field_name or field_id})")
                            f_stat["errors"].append(safe_err)
                            cycle_last_err = safe_err
                            logger.warning("Background alert email failed for field %s: %s", field_id, safe_err)
                            try:
                                db.rollback()
                            except Exception:
                                pass

                        try:
                            tg_summary = self._dispatch_telegram(db, farmer, created)
                            t_sent = int(getattr(tg_summary, "sent", 0) or 0)
                            t_fail = int(getattr(tg_summary, "failed", 0) or 0)
                            t_skip = (
                                int(getattr(tg_summary, "skipped_duplicate", 0) or 0)
                                + int(getattr(tg_summary, "skipped_unlinked_or_disabled", 0) or 0)
                            )
                            telegram_sent += t_sent
                            f_stat["telegram_sent"] += t_sent
                            f_stat["telegram_failed"] += t_fail
                            f_stat["telegram_skipped"] += t_skip
                        except Exception as tg_exc:
                            errors_count += 1
                            f_stat["errors_count"] += 1
                            safe_err = _sanitize_error(tg_exc, f"Telegram failed ({field_name or field_id})")
                            f_stat["errors"].append(safe_err)
                            cycle_last_err = safe_err
                            logger.warning("Background alert Telegram failed for field %s: %s", field_id, safe_err)
                            try:
                                db.rollback()
                            except Exception:
                                pass
                except Exception as field_exc:
                    errors_count += 1
                    f_stat["errors_count"] += 1
                    safe_err = _sanitize_error(field_exc, f"Field evaluation error ({field_name or field_id})")
                    f_stat["errors"].append(safe_err)
                    cycle_last_err = safe_err
                    logger.warning("Background alert evaluation failed for field %s: %s", field_id, safe_err)
                    try:
                        db.rollback()
                    except Exception:
                        pass
                finally:
                    db.close()

            reconcile_db = self._make_session()
            try:
                reconcile_expired_valve_commands(reconcile_db, now=eval_time)
                check_mid_execution_offline_devices(reconcile_db, now=eval_time)
            except Exception as v_exc:
                logger.warning("Valve fail-safe sweep error: %s", _sanitize_error(v_exc))
            finally:
                reconcile_db.close()

            finished_at = datetime.now(timezone.utc)
            duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
            cycle_status = "partial_error" if errors_count > 0 else "success"
            cycle_err_summary = (
                f"{errors_count} field/dispatch error(s) occurred during cycle." if errors_count > 0 else None
            )

            self._persist_cycle_completion(
                cycle_id=cycle_id,
                status_val=cycle_status,
                finished_at=finished_at,
                duration_ms=duration_ms,
                errors_count=errors_count,
                error_summary=cycle_err_summary,
                farmer_stats=farmer_stats,
            )

            with self._state_lock:
                self._cycles_completed += 1
                self._last_cycle_finished_at = finished_at
                self._last_cycle_duration_ms = duration_ms
                self._last_cycle_fields_checked = fields_checked
                self._last_cycle_alerts_created = alerts_created
                self._last_cycle_alerts_updated = alerts_updated
                self._last_cycle_alerts_resolved = alerts_resolved
                self._last_cycle_pushes_sent = pushes_sent
                self._last_cycle_emails_sent = emails_sent
                self._last_cycle_telegram_sent = telegram_sent
                self._last_cycle_errors = errors_count
                self._last_error = cycle_last_err
                if errors_count == 0:
                    self._last_fatal_error = None
                cycles_now = self._cycles_completed

            if cycles_now % 60 == 0:
                self._prune_old_cycle_history()

            return {
                "cycle_id": cycle_id,
                "status": cycle_status,
                "skipped_overlap": False,
                "fields_checked": fields_checked,
                "alerts_created": alerts_created,
                "alerts_updated": alerts_updated,
                "alerts_resolved": alerts_resolved,
                "pushes_sent": pushes_sent,
                "emails_sent": emails_sent,
                "telegram_sent": telegram_sent,
                "errors": errors_count,
                "duration_ms": duration_ms,
                "finished_at": finished_at.isoformat(),
            }
        except Exception as cycle_exc:
            reconcile_db = self._make_session()
            try:
                reconcile_expired_valve_commands(reconcile_db, now=eval_time)
                check_mid_execution_offline_devices(reconcile_db, now=eval_time)
            except Exception as v_exc:
                logger.warning("Valve fail-safe sweep error: %s", _sanitize_error(v_exc))
            finally:
                reconcile_db.close()

            finished_at = datetime.now(timezone.utc)
            duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
            safe_err = _sanitize_error(cycle_exc, "Monitoring cycle failed")
            logger.error("Background alert monitor cycle aborted safely: %s", safe_err)

            self._persist_cycle_completion(
                cycle_id=cycle_id,
                status_val="failed",
                finished_at=finished_at,
                duration_ms=duration_ms,
                errors_count=errors_count + 1,
                error_summary=safe_err,
                farmer_stats=farmer_stats,
            )

            with self._state_lock:
                self._cycles_completed += 1
                self._last_cycle_finished_at = finished_at
                self._last_cycle_duration_ms = duration_ms
                self._last_cycle_errors = errors_count + 1
                self._last_error = safe_err
                self._last_fatal_error = safe_err

            return {
                "cycle_id": cycle_id,
                "status": "failed",
                "skipped_overlap": False,
                "fields_checked": fields_checked,
                "alerts_created": alerts_created,
                "alerts_updated": alerts_updated,
                "alerts_resolved": alerts_resolved,
                "pushes_sent": pushes_sent,
                "errors": errors_count + 1,
                "error": safe_err,
            }
        finally:
            with self._state_lock:
                self._cycle_in_progress = False
            self._cycle_lock.release()

    def _compute_runtime_flags(self) -> Dict[str, Any]:
        with self._state_lock:
            alive = bool(self._thread is not None and self._thread.is_alive() and self._running)
            return {
                "enabled": bool(settings.ALERT_MONITOR_ENABLED),
                "alive": alive,
                "cycle_in_progress": self._cycle_in_progress,
                "interval_seconds": self._get_interval_seconds(),
                "initial_delay_seconds": self._get_initial_delay_seconds(),
                "cycles_completed": self._cycles_completed,
                "started_at": self._started_at,
                "stopped_at": self._stopped_at,
                "last_cycle_started_at": self._last_cycle_started_at,
                "last_cycle_finished_at": self._last_cycle_finished_at,
                "last_cycle_duration_ms": self._last_cycle_duration_ms,
                "last_fatal_error": self._last_fatal_error,
            }

    def get_status(self) -> Dict[str, Any]:
        """Safe non-farmer operational health summary (used for /health without exposing farmer data)."""
        rt = self._compute_runtime_flags()
        worker_status = "error" if rt["last_fatal_error"] else ("running" if rt["alive"] else "stopped")
        return {
            "enabled": rt["enabled"],
            "running": rt["alive"],
            "worker_status": worker_status,
            "cycle_in_progress": rt["cycle_in_progress"],
            "interval_seconds": rt["interval_seconds"],
            "initial_delay_seconds": rt["initial_delay_seconds"],
            "cycles_completed": rt["cycles_completed"],
            "started_at": rt["started_at"].isoformat() if rt["started_at"] else None,
            "stopped_at": rt["stopped_at"].isoformat() if rt["stopped_at"] else None,
            "last_cycle_started_at": rt["last_cycle_started_at"].isoformat() if rt["last_cycle_started_at"] else None,
            "last_cycle_finished_at": rt["last_cycle_finished_at"].isoformat() if rt["last_cycle_finished_at"] else None,
            "last_cycle_duration_ms": rt["last_cycle_duration_ms"],
        }

    def get_farmer_status(
        self,
        db: Session,
        farmer_id: str,
        history_limit: int = 10,
    ) -> Dict[str, Any]:
        """Authenticated, farmer-isolated monitoring status + persisted execution history."""
        rt = self._compute_runtime_flags()

        latest_run = (
            db.query(MonitorCycleRun)
            .order_by(MonitorCycleRun.started_at.desc())
            .first()
        )
        farmer_last_success = (
            db.query(MonitorFarmerCycleSummary)
            .filter(
                MonitorFarmerCycleSummary.farmer_id == farmer_id,
                MonitorFarmerCycleSummary.status == "success",
            )
            .order_by(MonitorFarmerCycleSummary.finished_at.desc())
            .first()
        )
        last_success_run = (
            db.query(MonitorCycleRun)
            .filter(MonitorCycleRun.status == "success")
            .order_by(MonitorCycleRun.finished_at.desc())
            .first()
        )
        farmer_history = (
            db.query(MonitorFarmerCycleSummary)
            .filter(MonitorFarmerCycleSummary.farmer_id == farmer_id)
            .order_by(MonitorFarmerCycleSummary.started_at.desc())
            .limit(max(1, min(20, history_limit)))
            .all()
        )
        latest_farmer_summary = farmer_history[0] if farmer_history else None

        if farmer_last_success and farmer_last_success.finished_at:
            last_successful_ts = _ensure_utc(farmer_last_success.finished_at)
        elif not farmer_history and last_success_run and last_success_run.finished_at:
            last_successful_ts = _ensure_utc(last_success_run.finished_at)
        else:
            last_successful_ts = None

        # Reliable next_scheduled_at ONLY when thread is genuinely alive
        next_scheduled_dt: Optional[datetime] = None
        if rt["alive"]:
            if rt["last_cycle_finished_at"] is not None:
                next_scheduled_dt = rt["last_cycle_finished_at"] + timedelta(seconds=rt["interval_seconds"])
            elif rt["started_at"] is not None:
                next_scheduled_dt = rt["started_at"] + timedelta(seconds=rt["initial_delay_seconds"])

        # Determine truthful status: running | stopped | error
        stopped_at = _ensure_utc(rt["stopped_at"])
        latest_run_started = _ensure_utc(latest_run.started_at) if latest_run else None
        cycle_failed_unrecovered = (
            latest_run is not None
            and latest_run.status == "failed"
            and (stopped_at is None or (latest_run_started is not None and latest_run_started >= stopped_at))
        )
        farmer_cycle_had_error = (
            latest_farmer_summary is not None
            and latest_run is not None
            and latest_farmer_summary.cycle_id == latest_run.id
            and latest_farmer_summary.status == "error"
            and (stopped_at is None or (latest_run_started is not None and latest_run_started >= stopped_at))
        )

        exposed_error: Optional[str] = None
        if rt["last_fatal_error"]:
            worker_status = "error"
            exposed_error = rt["last_fatal_error"]
        elif cycle_failed_unrecovered:
            worker_status = "error"
            exposed_error = latest_run.error_summary or "Monitoring cycle failed."
        elif farmer_cycle_had_error:
            worker_status = "error"
            exposed_error = latest_farmer_summary.error_message or "Field monitoring cycle encountered an error."
        elif rt["alive"]:
            worker_status = "running"
        else:
            worker_status = "stopped"

        history_items = []
        for row in farmer_history:
            st_dt = _ensure_utc(row.started_at)
            fn_dt = _ensure_utc(row.finished_at)
            history_items.append({
                "id": row.id,
                "cycle_id": row.cycle_id,
                "status": row.status,
                "fields_checked": int(row.fields_checked or 0),
                "alerts_created": int(row.alerts_created or 0),
                "alerts_updated": int(row.alerts_updated or 0),
                "alerts_resolved": int(row.alerts_resolved or 0),
                "pushes_sent": int(row.pushes_sent or 0),
                "pushes_failed": int(row.pushes_failed or 0),
                "pushes_removed_invalid": int(row.pushes_removed_invalid or 0),
                "pushes_skipped_duplicate": int(row.pushes_skipped_duplicate or 0),
                "emails_sent": int(getattr(row, "emails_sent", 0) or 0),
                "emails_failed": int(getattr(row, "emails_failed", 0) or 0),
                "emails_skipped": int(getattr(row, "emails_skipped", 0) or 0),
                "telegram_sent": int(getattr(row, "telegram_sent", 0) or 0),
                "telegram_failed": int(getattr(row, "telegram_failed", 0) or 0),
                "telegram_skipped": int(getattr(row, "telegram_skipped", 0) or 0),
                "errors_count": int(row.errors_count or 0),
                "error_message": row.error_message,
                "started_at": st_dt.isoformat() if st_dt else None,
                "finished_at": fn_dt.isoformat() if fn_dt else None,
            })

        farmer_valve_cmds = (
            db.query(ValveCommandRecord)
            .filter(ValveCommandRecord.farmer_id == farmer_id)
            .all()
        )
        tg_deliveries = (
            db.query(NotificationDelivery)
            .filter(
                NotificationDelivery.farmer_id == farmer_id,
                NotificationDelivery.channel == "telegram",
            )
            .order_by(NotificationDelivery.created_at.desc())
            .all()
        )
        tg_last_ok = next((d for d in tg_deliveries if d.status == "sent"), None)
        last_farmer_cycle = history_items[0] if history_items else None
        return {
            "enabled": rt["enabled"],
            "running": rt["alive"],
            "worker_status": worker_status,
            "cycle_in_progress": rt["cycle_in_progress"],
            "interval_seconds": rt["interval_seconds"],
            "initial_delay_seconds": rt["initial_delay_seconds"],
            "cycles_completed": rt["cycles_completed"],
            "started_at": rt["started_at"].isoformat() if rt["started_at"] else None,
            "stopped_at": rt["stopped_at"].isoformat() if rt["stopped_at"] else None,
            "last_successful_at": last_successful_ts.isoformat() if last_successful_ts else None,
            "last_cycle_started_at": (
                _ensure_utc(latest_run.started_at).isoformat()
                if latest_run and latest_run.started_at
                else (rt["last_cycle_started_at"].isoformat() if rt["last_cycle_started_at"] else None)
            ),
            "last_cycle_finished_at": (
                _ensure_utc(latest_run.finished_at).isoformat()
                if latest_run and latest_run.finished_at
                else (rt["last_cycle_finished_at"].isoformat() if rt["last_cycle_finished_at"] else None)
            ),
            "next_scheduled_at": next_scheduled_dt.isoformat() if next_scheduled_dt else None,
            "last_error": exposed_error,
            "has_farmer_history": last_farmer_cycle is not None,
            "last_cycle_fields_checked": last_farmer_cycle["fields_checked"] if last_farmer_cycle else 0,
            "last_cycle_alerts_created": last_farmer_cycle["alerts_created"] if last_farmer_cycle else 0,
            "last_cycle_alerts_updated": last_farmer_cycle["alerts_updated"] if last_farmer_cycle else 0,
            "last_cycle_alerts_resolved": last_farmer_cycle["alerts_resolved"] if last_farmer_cycle else 0,
            "last_cycle_pushes_sent": last_farmer_cycle["pushes_sent"] if last_farmer_cycle else 0,
            "last_cycle_pushes_failed": last_farmer_cycle["pushes_failed"] if last_farmer_cycle else 0,
            "last_cycle_pushes_removed_invalid": last_farmer_cycle["pushes_removed_invalid"] if last_farmer_cycle else 0,
            "last_cycle_pushes_skipped_duplicate": last_farmer_cycle["pushes_skipped_duplicate"] if last_farmer_cycle else 0,
            "last_cycle_emails_sent": last_farmer_cycle["emails_sent"] if last_farmer_cycle else 0,
            "last_cycle_emails_failed": last_farmer_cycle["emails_failed"] if last_farmer_cycle else 0,
            "last_cycle_emails_skipped": last_farmer_cycle["emails_skipped"] if last_farmer_cycle else 0,
            "last_cycle_telegram_sent": last_farmer_cycle["telegram_sent"] if last_farmer_cycle else 0,
            "last_cycle_telegram_failed": last_farmer_cycle["telegram_failed"] if last_farmer_cycle else 0,
            "last_cycle_telegram_skipped": last_farmer_cycle["telegram_skipped"] if last_farmer_cycle else 0,
            "telegram_total_sent": sum(1 for d in tg_deliveries if d.status == "sent"),
            "telegram_total_failed": sum(1 for d in tg_deliveries if d.status == "failed"),
            "telegram_total_skipped": sum(int(getattr(row, "telegram_skipped", 0) or 0) for row in farmer_history),
            "telegram_last_successful_at": (
                _ensure_utc(tg_last_ok.last_attempt_at or tg_last_ok.created_at).isoformat()
                if tg_last_ok and (tg_last_ok.last_attempt_at or tg_last_ok.created_at)
                else None
            ),
            "last_cycle_errors": (
                last_farmer_cycle["errors_count"]
                if last_farmer_cycle
                else (1 if worker_status == "error" else 0)
            ),
            "valve_commands_sent": sum(1 for c in farmer_valve_cmds if c.sent_at is not None),
            "valve_commands_acknowledged": sum(1 for c in farmer_valve_cmds if c.acknowledged_at is not None),
            "valve_commands_completed": sum(1 for c in farmer_valve_cmds if c.status == "COMPLETED"),
            "valve_commands_failed": sum(1 for c in farmer_valve_cmds if c.status == "FAILED"),
            "valve_commands_timeout": sum(1 for c in farmer_valve_cmds if c.status == "TIMEOUT"),
            "recent_history": history_items,
        }


_monitor_worker = AlertMonitorWorker()


def get_alert_monitor() -> AlertMonitorWorker:
    return _monitor_worker


def start_alert_monitor(enabled: Optional[bool] = None) -> bool:
    return _monitor_worker.start(enabled=enabled)


def stop_alert_monitor(timeout: float = 5.0) -> bool:
    return _monitor_worker.stop(timeout=timeout)


def run_monitoring_cycle_once(now: Optional[datetime] = None) -> Dict[str, Any]:
    return _monitor_worker.run_cycle(now=now)


def get_alert_monitor_status() -> Dict[str, Any]:
    return _monitor_worker.get_status()


def get_farmer_alert_monitor_status(
    db: Session,
    farmer_id: str,
    history_limit: int = 10,
) -> Dict[str, Any]:
    return _monitor_worker.get_farmer_status(db=db, farmer_id=farmer_id, history_limit=history_limit)


atexit.register(stop_alert_monitor)

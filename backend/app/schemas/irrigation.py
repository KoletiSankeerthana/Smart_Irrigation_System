from datetime import datetime
from typing import Any, Optional, List, Dict
from pydantic import BaseModel, Field as PydanticField, field_validator


class ValveTriggerRequest(BaseModel):
    field_id: str = PydanticField(..., description="Target field ID")
    action: str = PydanticField(default="start", description="Action: 'start' or 'stop'")
    duration_minutes: Optional[int] = PydanticField(default=30, ge=1, le=240, description="Run duration in minutes")
    valve_zone: Optional[str] = PydanticField(default=None, description="Valve zone or drip line descriptor")
    target_liters: Optional[float] = PydanticField(default=None, description="Target volume in liters")
    trigger_reason: Optional[str] = PydanticField(default="Smart Alert Trigger", description="Reason for triggering valve")


class ValveTriggerResponse(BaseModel):
    success: bool
    activity_id: str
    field_id: str
    field_name: str
    crop_name: Optional[str] = None
    valve_zone: str
    status: str  # Starting, Running, Completed, Failed, Stopped
    mode: str    # "physical_iot" or "simulation"
    hardware_connected: bool
    hardware_controller_id: Optional[str] = None
    duration_minutes: int
    water_volume_liters: Optional[float] = None
    soil_moisture_before: Optional[float] = None
    started_at: datetime
    message: str


class ValveStatusResponse(BaseModel):
    field_id: str
    field_name: str
    valve_status: str  # idle, Starting, Running, Completed, Failed
    mode: str          # "physical_iot" or "simulation"
    hardware_connected: bool
    active_activity_id: Optional[str] = None
    duration_minutes: Optional[int] = None
    water_volume_liters: Optional[float] = None
    started_at: Optional[datetime] = None


class IrrigationHistoryItem(BaseModel):
    id: str
    field_id: str
    field_name: Optional[str] = None
    crop_name: Optional[str] = None
    valve_zone: str
    status: str
    mode: str
    hardware_connected: bool
    duration_minutes: int
    water_volume_liters: Optional[float] = None
    soil_moisture_before: Optional[float] = None
    soil_moisture_after: Optional[float] = None
    trigger_type: str
    source_label: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class WaterUsagePeriodBucket(BaseModel):
    period_key: str
    label: str
    total_liters: float
    irrigation_count: int
    completed_count: int
    physical_iot_liters: float
    simulation_liters: float


class FieldWaterUsageSummary(BaseModel):
    field_id: str
    field_name: str
    crop_type: Optional[str] = None
    total_liters: float
    irrigation_count: int
    total_duration_minutes: int
    last_irrigated_at: Optional[datetime] = None


class WaterUsageAnalyticsResponse(BaseModel):
    period: str
    total_water_liters: float
    recorded_cycles_count: int
    actual_iot_cycles_count: int
    simulated_cycles_count: int
    has_recorded_water_data: bool
    data_availability_note: str
    buckets: List[WaterUsagePeriodBucket]
    field_breakdown: List[FieldWaterUsageSummary]
    available_fields: List[dict]


class ScheduleOptimizeRequest(BaseModel):
    field_id: Optional[str] = PydanticField(default=None, description="Optional specific farmer field ID")
    refresh_weather: bool = PydanticField(default=True, description="Refresh live weather forecast before optimization")
    force_refresh: bool = PydanticField(default=True, description="Re-evaluate schedules even when unchanged")


class ScheduleStatusUpdateRequest(BaseModel):
    status: str = PydanticField(..., description="New lifecycle status: completed, postponed, cancelled")
    reason: Optional[str] = PydanticField(default=None, max_length=250)
    postpone_hours: int = PydanticField(default=24, ge=1, le=168)
    postponed_until: Optional[datetime] = PydanticField(default=None, description="Explicit UTC target timestamp for postponement")

    @field_validator("status")
    @classmethod
    def validate_schedule_status(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if clean not in ("completed", "postponed", "cancelled"):
            raise ValueError("Invalid schedule status. Allowed values: completed, postponed, cancelled.")
        return clean


class IrrigationScheduleItemResponse(BaseModel):
    schedule_id: str
    field_id: str
    field_name: str
    crop_type: Optional[str] = None
    growth_stage: Optional[str] = None
    soil_type: Optional[str] = None
    area_acres: Optional[float] = None
    scheduled_date: str
    time_slot: str
    recommended_start_time: str
    duration_minutes: int
    irrigation_method: str
    flow_rate_liters_per_min: Optional[float] = None
    status: str
    action: str
    action_labels_i18n: Dict[str, str] = {}
    status_indicator: str
    urgency: str
    irrigation_required: bool
    current_soil_moisture: Optional[float] = None
    threshold_min: Optional[float] = None
    threshold_max: Optional[float] = None
    is_stale_sensor: bool = False
    is_simulated_sensor: Optional[bool] = None
    insufficient_data: bool = False
    weather_deferral: bool = False
    weather_available: bool = False
    weather_summary: Optional[str] = None
    expected_precipitation_mm: Optional[float] = None
    rain_probability_pct: Optional[float] = None
    etc_mm: Optional[float] = None
    actual_recorded_water_liters: Optional[float] = None
    estimated_requirement_liters: Optional[float] = None
    ml_predicted_volume_liters: Optional[float] = None
    recommended_volume_liters: Optional[float] = None
    water_conserved_liters: float = 0.0
    decision_source: str
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    prediction_timestamp: Optional[str] = None
    input_freshness: str
    ml_confidence_pct: Optional[float] = None
    fallback_reason: Optional[str] = None
    explanation: str
    explanations_i18n: Dict[str, str] = {}
    duplicate_prevented: bool = False
    overwatering_prevented: bool = False
    valve_active: bool = False
    source_reading_timestamp: Optional[str] = None
    completed_at: Optional[str] = None
    postponed_until: Optional[str] = None
    cancelled_at: Optional[str] = None
    status_reason: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class IrrigationScheduleListResponse(BaseModel):
    scheduled_date: str
    generated_at: str
    total_fields_evaluated: int
    fields_requiring_water: int
    total_water_volume_liters: float
    water_conserved_via_weather_liters: float
    schedules: List[IrrigationScheduleItemResponse]


# ============================================================================
# Stage 15: IoT Valve Control & Execution Management Schemas
# ============================================================================

class FieldAutomationConfigRequest(BaseModel):
    automation_enabled: bool = PydanticField(default=False, description="Explicit farmer opt-in for automated valve execution")
    max_irrigation_duration_minutes: int = PydanticField(default=60, ge=5, le=180)
    max_water_volume_liters: Optional[float] = PydanticField(default=None, gt=0, le=500000)


class ValveCommandCreateRequest(BaseModel):
    field_id: str = PydanticField(..., min_length=2, max_length=64)
    device_id: Optional[str] = PydanticField(default=None, max_length=64)
    schedule_id: Optional[str] = PydanticField(default=None, max_length=64)
    command_type: str = PydanticField(..., description="OPEN, CLOSE, or EMERGENCY_STOP")
    duration_minutes: int = PydanticField(default=20, ge=1, le=180)
    target_volume_liters: Optional[float] = PydanticField(default=None, gt=0, le=500000)
    confirmed: bool = PydanticField(default=False, description="Must be True for manual farmer activation")
    trigger_mode: str = PydanticField(default="manual", description="manual or scheduled_manual")
    idempotency_key: Optional[str] = PydanticField(default=None, max_length=128)
    reason: Optional[str] = PydanticField(default=None, max_length=350)

    @field_validator("command_type")
    @classmethod
    def validate_cmd_type(cls, v: str) -> str:
        clean = (v or "").strip().upper()
        if clean not in ("OPEN", "CLOSE", "EMERGENCY_STOP"):
            raise ValueError("command_type must be OPEN, CLOSE, or EMERGENCY_STOP.")
        return clean


class EmergencyStopRequest(BaseModel):
    field_id: Optional[str] = PydanticField(default=None, max_length=64)
    reason: Optional[str] = PydanticField(default=None, max_length=350)


class DeviceValveAckRequest(BaseModel):
    device_id: Optional[str] = PydanticField(default=None, max_length=64)
    accepted: bool = PydanticField(default=True)
    valve_state: Optional[str] = PydanticField(default=None, max_length=24)
    message: Optional[str] = PydanticField(default=None, max_length=300)


class DeviceValveExecutionReportRequest(BaseModel):
    device_id: Optional[str] = PydanticField(default=None, max_length=64)
    command_id: Optional[str] = PydanticField(default=None, max_length=64)
    event: str = PydanticField(..., description="RUNNING, COMPLETED, FAILED, TIMEOUT, EMERGENCY_STOPPED, or STATE_SYNC")
    valve_state: str = PydanticField(..., description="ON, OFF, or ERROR")
    actual_duration_seconds: Optional[int] = PydanticField(default=None, ge=0, le=86400)
    actual_water_liters: Optional[float] = PydanticField(default=None, ge=0, le=500000)
    source: Optional[str] = PydanticField(default=None, max_length=32)
    message: Optional[str] = PydanticField(default=None, max_length=300)
    reported_at: Optional[datetime] = None

    @field_validator("event")
    @classmethod
    def validate_event(cls, v: str) -> str:
        clean = (v or "").strip().upper()
        allowed = {"RUNNING", "COMPLETED", "FAILED", "TIMEOUT", "EMERGENCY_STOPPED", "STATE_SYNC"}
        if clean not in allowed:
            raise ValueError(f"Unsupported event '{v}'. Allowed: {sorted(allowed)}")
        return clean

    @field_validator("valve_state")
    @classmethod
    def validate_valve_state(cls, v: str) -> str:
        clean = (v or "").strip().upper()
        if clean not in {"ON", "OFF", "ERROR"}:
            raise ValueError("valve_state must be ON, OFF, or ERROR.")
        return clean


class ValveCommandResponse(BaseModel):
    command_id: str
    field_id: str
    field_name: str
    device_id: str
    device_name: Optional[str] = None
    schedule_id: Optional[str] = None
    command_type: str
    trigger_mode: str
    execution_source: str  # wokwi or physical
    status: str
    requested_duration_seconds: int
    max_duration_seconds: int
    target_volume_liters: Optional[float] = None
    actual_duration_seconds: Optional[int] = None
    actual_water_liters: Optional[float] = None
    confirmed_by_farmer: bool
    safety_checks: Dict[str, Any] = {}
    reason: Optional[str] = None
    failure_reason: Optional[str] = None
    acknowledged_valve_state: Optional[str] = None
    device_message: Optional[str] = None
    created_at: Optional[str] = None
    sent_at: Optional[str] = None
    acknowledged_at: Optional[str] = None
    started_at: Optional[str] = None
    expires_at: Optional[str] = None
    completed_at: Optional[str] = None
    updated_at: Optional[str] = None


class FieldValveStatusSummary(BaseModel):
    field_id: str
    field_name: str
    crop_type: Optional[str] = None
    automation_enabled: bool
    max_irrigation_duration_minutes: int
    max_water_volume_liters: Optional[float] = None
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    device_source: Optional[str] = None
    connection_status: str
    is_stale_sensor: bool
    valve_state: str
    last_valve_state_at: Optional[str] = None
    active_command: Optional[ValveCommandResponse] = None
    last_execution: Optional[ValveCommandResponse] = None


class ValveControlOverviewResponse(BaseModel):
    fields: List[FieldValveStatusSummary]
    commands: List[ValveCommandResponse]
    stats: Dict[str, int]


# ============================================================================
# Stage 17: Water Conservation & Sustainability Analytics Schemas
# ============================================================================

class SustainabilityTimeBucket(BaseModel):
    period_key: str
    label: str
    actual_water_liters: Optional[float] = None
    metered_cycles: int
    unmetered_cycles: int
    total_cycles: int
    expected_rainfall_mm: Optional[float] = None
    avg_soil_moisture_pct: Optional[float] = None
    physical_iot_liters: float = 0.0
    simulated_liters: float = 0.0


class SustainabilityFieldComparison(BaseModel):
    field_id: str
    field_name: str
    crop_type: Optional[str] = None
    area_acres: Optional[float] = None
    actual_recorded_water_liters: Optional[float] = None
    estimated_requirement_liters: Optional[float] = None
    ml_predicted_volume_liters: Optional[float] = None
    recommended_volume_liters: Optional[float] = None
    actual_vs_estimated_diff_liters: Optional[float] = None
    potential_savings_opportunity_liters: Optional[float] = None
    efficiency_indicator_pct: Optional[float] = None
    irrigation_frequency: int
    metered_cycles: int
    unmetered_cycles: int
    avg_soil_moisture_pct: Optional[float] = None
    sensor_status: str
    is_stale_sensor: bool
    has_missing_data: bool
    data_source_note: str


class SustainabilityCropSummary(BaseModel):
    crop_type: str
    fields_count: int
    actual_water_liters: Optional[float] = None
    estimated_requirement_liters: Optional[float] = None
    seasonal_requirement_liters: Optional[float] = None
    irrigation_frequency: int
    metered_cycles: int
    unmetered_cycles: int
    avg_soil_moisture_pct: Optional[float] = None


class SustainabilityRecommendation(BaseModel):
    key: str
    severity: str  # info, warning, high
    field_id: Optional[str] = None
    field_name: Optional[str] = None
    limitation_note: Optional[str] = None
    title_i18n: Dict[str, str]
    description_i18n: Dict[str, str]


class SustainabilityAnalyticsResponse(BaseModel):
    period: str
    date_range: str
    generated_at: str
    actual_recorded_water_liters: Optional[float] = None
    estimated_requirement_liters: Optional[float] = None
    ml_predicted_volume_liters: Optional[float] = None
    recommended_volume_liters: Optional[float] = None
    actual_vs_estimated_diff_liters: Optional[float] = None
    potential_savings_opportunity_liters: Optional[float] = None
    is_verified_measured_savings: bool = False
    efficiency_indicator_pct: Optional[float] = None
    total_irrigation_cycles: int
    metered_cycles_count: int
    unmetered_cycles_count: int
    physical_iot_cycles_count: int
    simulated_cycles_count: int
    water_completeness_pct: Optional[float] = None
    fresh_telemetry_fields_count: int
    stale_or_missing_fields_count: int
    total_fields_count: int
    availability_status: str  # metered, partial_metered, unmetered, no_records
    calculation_methodology: Dict[str, str]
    limitations: List[Dict[str, str]]
    time_series: List[SustainabilityTimeBucket]
    field_comparisons: List[SustainabilityFieldComparison]
    crop_breakdown: List[SustainabilityCropSummary]
    recommendations: List[SustainabilityRecommendation]
    available_fields: List[Dict[str, Any]]
    available_crops: List[str]




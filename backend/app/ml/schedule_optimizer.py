"""KrishiJal Agronomic Schedule Optimizer.

Converts ML model predictions (irrigation need, volume in Liters, moisture deficit)
into actionable, time-slotted irrigation plans per field.

Features:
1. Low-Evaporation Diurnal Time-Slotting (Morning 06:00-08:30 or Evening 17:30-20:00).
2. Pump Flow-Rate & Duration Hydraulics Calibration.
3. Automated Weather & Rainfall Deferral Protection.
4. Multi-Field Staging to avoid pump overload.
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
import math

from app.models.field import Field


# Standard pump discharge rates by irrigation application system (Liters per hour per acre)
IRRIGATION_SYSTEM_FLOW_RATES = {
    "drip": {"liters_per_hour_acre": 7500.0, "method_name": "Precision Drip Irrigation"},
    "sprinkler": {"liters_per_hour_acre": 14000.0, "method_name": "Micro-Sprinkler Overhead"},
    "furrow": {"liters_per_hour_acre": 25000.0, "method_name": "Controlled Furrow / Basin"},
    "default": {"liters_per_hour_acre": 8000.0, "method_name": "Drip Irrigation System"},
}


class FieldSchedulePlan:
    """Represents an optimized time-slotted irrigation recommendation for a field."""

    def __init__(
        self,
        field_id: str,
        field_name: str,
        crop_type: str,
        area_acres: float,
        action: str,
        recommended_date: str,
        time_slot: str,
        duration_minutes: int,
        volume_liters: float,
        irrigation_method: str,
        urgency: str,
        reasoning: str,
        flow_rate_liters_per_min: float,
        weather_deferral: bool = False,
    ):
        self.field_id = field_id
        self.field_name = field_name
        self.crop_type = crop_type
        self.area_acres = area_acres
        self.action = action
        self.recommended_date = recommended_date
        self.time_slot = time_slot
        self.duration_minutes = duration_minutes
        self.volume_liters = volume_liters
        self.irrigation_method = irrigation_method
        self.urgency = urgency
        self.reasoning = reasoning
        self.flow_rate_liters_per_min = flow_rate_liters_per_min
        self.weather_deferral = weather_deferral

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_id": self.field_id,
            "field_name": self.field_name,
            "crop_type": self.crop_type,
            "area_acres": self.area_acres,
            "action": self.action,
            "recommended_date": self.recommended_date,
            "time_slot": self.time_slot,
            "duration_minutes": self.duration_minutes,
            "volume_liters": self.volume_liters,
            "irrigation_method": self.irrigation_method,
            "urgency": self.urgency,
            "reasoning": self.reasoning,
            "flow_rate_liters_per_min": self.flow_rate_liters_per_min,
            "weather_deferral": self.weather_deferral,
        }


def optimize_irrigation_schedule(
    field_predictions: List[Dict[str, Any]],
    target_date: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Optimizes time slots across multiple fields for an authenticated farmer.

    Args:
        field_predictions: List of dicts containing:
          - field: Field object or dict (field_id, field_name, crop_type, area_acres)
          - requires_irrigation: bool (from ML model)
          - recommended_volume_liters: float (from ML model or agronomic calculation)
          - soil_moisture_pct: float
          - rain_prob_pct: float
          - crop_growth_stage: str
    """
    if not target_date:
        target_date = datetime.now(timezone.utc)

    # Sort fields by urgency (lowest soil moisture first)
    sorted_items = sorted(
        field_predictions,
        key=lambda x: (
            not x.get("requires_irrigation", False),
            x.get("soil_moisture_pct", 50.0),
        ),
    )

    plans: List[FieldSchedulePlan] = []
    # Staging time slots: Morning Slot 1 (06:00 - 07:15), Morning Slot 2 (07:20 - 08:35), Evening Slot 1 (17:30 - 18:45)
    slot_templates = [
        {"name": "Slot 1 (Early Morning)", "start_h": 6, "start_m": 0},
        {"name": "Slot 2 (Mid Morning)", "start_h": 7, "start_m": 20},
        {"name": "Slot 3 (Late Afternoon)", "start_h": 17, "start_m": 30},
        {"name": "Slot 4 (Twilight)", "start_h": 18, "start_m": 45},
    ]
    slot_idx = 0
    total_volume_scheduled = 0.0

    for item in sorted_items:
        f = item.get("field")
        f_id = f.field_id if hasattr(f, "field_id") else item.get("field_id", "fld-01")
        f_name = f.field_name if hasattr(f, "field_name") else item.get("field_name", "Field")
        crop = f.crop_type if hasattr(f, "crop_type") else item.get("crop_type", "Crop")
        area = float(f.area_acres if hasattr(f, "area_acres") else item.get("area_acres", 3.0))

        requires_irr = bool(item.get("requires_irrigation", False))
        vol_liters = float(item.get("recommended_volume_liters", 0.0))
        sm_pct = float(item.get("soil_moisture_pct", 45.0))
        rain_prob = float(item.get("rain_prob_pct", 15.0))
        stage = str(item.get("crop_growth_stage", "Vegetative"))

        # Determine irrigation system
        c_low = crop.lower()
        if "rice" in c_low or "paddy" in c_low:
            sys_profile = IRRIGATION_SYSTEM_FLOW_RATES["furrow"]
        elif "wheat" in c_low:
            sys_profile = IRRIGATION_SYSTEM_FLOW_RATES["sprinkler"]
        else:
            sys_profile = IRRIGATION_SYSTEM_FLOW_RATES["drip"]

        pump_flow_per_hour = sys_profile["liters_per_hour_acre"] * area
        flow_per_minute = round(pump_flow_per_hour / 60.0, 1)

        # 1. Weather Postponement Check
        if rain_prob >= 50.0:
            plan = FieldSchedulePlan(
                field_id=f_id,
                field_name=f_name,
                crop_type=crop,
                area_acres=area,
                action="POSTPONED_RAIN_EXPECTED",
                recommended_date=(target_date + timedelta(days=2)).strftime("%Y-%m-%d"),
                time_slot="Postponed (Rain Forecast)",
                duration_minutes=0,
                volume_liters=0.0,
                irrigation_method=sys_profile["method_name"],
                urgency="INFO",
                reasoning=f"High precipitation probability ({rain_prob:.0f}%) detected within 24–48 hours. Postponing irrigation to conserve ~{vol_liters:,.0f} L and prevent root hypoxia.",
                flow_rate_liters_per_min=flow_per_minute,
                weather_deferral=True,
            )
            plans.append(plan)
            continue

        # 2. No Irrigation Needed
        if not requires_irr or vol_liters < 100.0:
            plan = FieldSchedulePlan(
                field_id=f_id,
                field_name=f_name,
                crop_type=crop,
                area_acres=area,
                action="MAINTAIN_CURRENT_SCHEDULE",
                recommended_date=(target_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                time_slot="Next evaluation tomorrow 08:00 AM",
                duration_minutes=0,
                volume_liters=0.0,
                irrigation_method=sys_profile["method_name"],
                urgency="LOW",
                reasoning=f"Soil moisture at {sm_pct:.1f}% is in the optimal target zone for {crop} ({stage}). No water stress detected.",
                flow_rate_liters_per_min=flow_per_minute,
            )
            plans.append(plan)
            continue

        # 3. Requires Irrigation - Calculate Hydraulic Duration & Allocate Window
        duration_mins = max(15, min(180, int(math.ceil(vol_liters / max(1.0, flow_per_minute)))))

        curr_slot = slot_templates[slot_idx % len(slot_templates)]
        slot_idx += 1

        start_dt = target_date.replace(hour=curr_slot["start_h"], minute=curr_slot["start_m"], second=0, microsecond=0)
        end_dt = start_dt + timedelta(minutes=duration_mins)

        time_slot_label = f"{start_dt.strftime('%I:%M %p')} - {end_dt.strftime('%I:%M %p')}"
        urgency_label = "HIGH" if sm_pct < 32.0 else "MEDIUM"

        plan = FieldSchedulePlan(
            field_id=f_id,
            field_name=f_name,
            crop_type=crop,
            area_acres=area,
            action="SCHEDULED_TODAY",
            recommended_date=target_date.strftime("%Y-%m-%d"),
            time_slot=time_slot_label,
            duration_minutes=duration_mins,
            volume_liters=vol_liters,
            irrigation_method=sys_profile["method_name"],
            urgency=urgency_label,
            reasoning=f"Soil moisture is at {sm_pct:.1f}%. Applying {vol_liters:,.0f} L over {duration_mins} mins via {sys_profile['method_name']} during low-evaporation window.",
            flow_rate_liters_per_min=flow_per_minute,
        )
        plans.append(plan)
        total_volume_scheduled += vol_liters

    return {
        "scheduled_date": target_date.strftime("%Y-%m-%d"),
        "total_fields_evaluated": len(plans),
        "fields_requiring_water": sum(1 for p in plans if p.action == "SCHEDULED_TODAY"),
        "total_water_volume_liters": round(total_volume_scheduled, 0),
        "water_conserved_via_weather_liters": sum(
            p.volume_liters for p in plans if p.weather_deferral
        ),
        "plans": [p.to_dict() for p in plans],
    }

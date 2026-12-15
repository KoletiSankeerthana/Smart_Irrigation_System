"""Cleanup database and seed exactly 5 clean testing fields for KrishiJal.

Fields configured for demo farmer frm-001 (Rajesh Patel):
1. Field 1 – Rice (fld-01) - Basmati 1121, Clay, 3.5 acres, Sensor SENS-RICE-01, ~72% moisture (Optimal)
2. Field 2 – Wheat (fld-02) - Sharbati HD-2967, Black Soil, 4.0 acres, Sensor SENS-WHEAT-02, ~28% moisture (Deficit / Low)
3. Field 3 – Cotton (fld-03) - Bollgard II, Loamy, 5.2 acres, Sensor SENS-COTTON-03, ~48% moisture (Optimal)
4. Field 4 – Maize (fld-04) - Sweet Corn Hybrid, Red Soil, 3.0 acres, Sensor SENS-MAIZE-04, ~34% moisture (Moderate / Low)
5. Field 5 – Tomato (fld-05) - Arka Rakshak, Sandy Loam, 2.0 acres, Sensor SENS-TOMATO-05, ~52% moisture (Optimal)
"""
import os
import sys
from datetime import datetime, timezone, timedelta, date
import random

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.database import SessionLocal, Base
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.models.chat import ChatMessage
from app.models.irrigation import IrrigationHistory


def cleanup_and_seed_5_fields():
    db = SessionLocal()
    try:
        print("Ensuring database tables exist...")
        Base.metadata.drop_all(bind=db.get_bind())
        Base.metadata.create_all(bind=db.get_bind())

        print("Cleaning up previous data...")
        # Clean readings, weather, chat, irrigation history
        db.query(IrrigationHistory).delete()
        db.query(SensorReading).delete()
        db.query(WeatherData).delete()
        db.query(Sensor).delete()
        db.query(Field).delete()
        db.query(ChatMessage).delete()

        # Delete test farmers, keep frm-001 or recreate
        db.query(Farmer).filter(Farmer.farmer_id != "frm-001").delete()

        farmer = db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
        if not farmer:
            farmer = Farmer(
                farmer_id="frm-001",
                farmer_name="Rajesh Patel",
                mobile_number="9876543210",
                email="rajesh.farmer@example.com",
            )
            db.add(farmer)
            db.flush()
        else:
            farmer.farmer_name = "Rajesh Patel"
            farmer.mobile_number = "9876543210"
            farmer.email = "rajesh.farmer@example.com"
            db.flush()

        print(f"Primary farmer confirmed: {farmer.farmer_id} ({farmer.farmer_name})")

        now = datetime.now(timezone.utc)

        # Definition of 5 fields
        fields_data = [
            {
                "field_id": "fld-01",
                "field_name": "Field 1 – Rice",
                "farm_name": "Green Valley Organic Farms",
                "crop_type": "Rice",
                "crop_variety": "Basmati 1121",
                "area_acres": 3.5,
                "soil_type": "Clay",
                "growth_stage": "Vegetative",
                "location": "North Basin, Plot 12",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "sowing_date": date(2026, 1, 10),
                "sensor_id": "SENS-RICE-01",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Centre Plot (30cm root depth)",
                "target_current_moisture": 72.0,
                "dry_rate": 2.2,
                "opt_moisture": 65.0,
            },
            {
                "field_id": "fld-02",
                "field_name": "Field 2 – Wheat",
                "farm_name": "Green Valley Organic Farms",
                "crop_type": "Wheat",
                "crop_variety": "Sharbati HD-2967",
                "area_acres": 4.0,
                "soil_type": "Black Soil",
                "growth_stage": "Flowering",
                "location": "Sector 4 Ridge, Plot 8",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "sowing_date": date(2025, 11, 20),
                "sensor_id": "SENS-WHEAT-02",
                "sensor_type": "TDR Frequency Domain Probe",
                "sensor_location": "East Sub-basin Root Level",
                "target_current_moisture": 28.0,  # Critically low / needs irrigation
                "dry_rate": 2.5,
                "opt_moisture": 42.0,
            },
            {
                "field_id": "fld-03",
                "field_name": "Field 3 – Cotton",
                "farm_name": "Green Valley Organic Farms",
                "crop_type": "Cotton",
                "crop_variety": "Bollgard II Hybrid",
                "area_acres": 5.2,
                "soil_type": "Loamy",
                "growth_stage": "Vegetative",
                "location": "West Terrace Ridge, Plot 15",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "sowing_date": date(2026, 1, 2),
                "sensor_id": "SENS-COTTON-03",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Zone 3 Terrace Sub-surface",
                "target_current_moisture": 48.0,  # Optimal
                "dry_rate": 1.9,
                "opt_moisture": 45.0,
            },
            {
                "field_id": "fld-04",
                "field_name": "Field 4 – Maize",
                "farm_name": "Green Valley Organic Farms",
                "crop_type": "Maize",
                "crop_variety": "Sweet Corn Hybrid",
                "area_acres": 3.0,
                "soil_type": "Red Soil",
                "growth_stage": "Vegetative",
                "location": "South Valley Plot 6",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "sowing_date": date(2026, 1, 15),
                "sensor_id": "SENS-MAIZE-04",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Central Furrow Zone",
                "target_current_moisture": 34.0,  # Sub-optimal / Moderate
                "dry_rate": 2.3,
                "opt_moisture": 40.0,
            },
            {
                "field_id": "fld-05",
                "field_name": "Field 5 – Tomato",
                "farm_name": "Green Valley Organic Farms",
                "crop_type": "Tomato",
                "crop_variety": "Arka Rakshak",
                "area_acres": 2.0,
                "soil_type": "Sandy Loam",
                "growth_stage": "Fruiting",
                "location": "Polyhouse Block B",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "sowing_date": date(2026, 1, 5),
                "sensor_id": "SENS-TOMATO-05",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Drip Bed Sub-surface (20cm)",
                "target_current_moisture": 52.0,  # Optimal
                "dry_rate": 2.7,
                "opt_moisture": 50.0,
            },
        ]

        total_readings = 0
        total_weather = 0

        for fdata in fields_data:
            fld = Field(
                field_id=fdata["field_id"],
                farmer_id=farmer.farmer_id,
                farm_name=fdata["farm_name"],
                field_name=fdata["field_name"],
                location=fdata["location"],
                state=fdata["state"],
                district=fdata["district"],
                village=fdata["village"],
                area_acres=fdata["area_acres"],
                soil_type=fdata["soil_type"],
                crop_type=fdata["crop_type"],
                crop_variety=fdata["crop_variety"],
                sowing_date=fdata["sowing_date"],
                growth_stage=fdata["growth_stage"],
            )
            db.add(fld)
            db.flush()

            sensor = Sensor(
                sensor_id=fdata["sensor_id"],
                field_id=fld.field_id,
                sensor_type=fdata["sensor_type"],
                installation_date=fdata["sowing_date"],
                sensor_location=fdata["sensor_location"],
                sensor_status="Online",
                battery_level=88.0,
                signal_strength_dbm=-68.0,
                last_heartbeat=now - timedelta(minutes=5),
            )
            db.add(sensor)
            db.flush()

            # For Field 4, also add auxiliary node SENS-AUX-04 (which stopped heartbeats 48 mins ago)
            if fdata["field_id"] == "fld-04":
                aux_sensor = Sensor(
                    sensor_id="SENS-AUX-04",
                    field_id=fld.field_id,
                    sensor_type="Telemetry Node / Auxiliary FMCW Probe",
                    installation_date=fdata["sowing_date"],
                    sensor_location="Auxiliary Plot - Sector 4 East",
                    sensor_status="Offline",
                    battery_level=22.0,
                    signal_strength_dbm=-94.0,
                    last_heartbeat=now - timedelta(minutes=48),
                )
                db.add(aux_sensor)
                db.flush()
                # Last heartbeat reading 48 minutes ago
                aux_reading = SensorReading(
                    sensor_id="SENS-AUX-04",
                    field_id=fld.field_id,
                    soil_moisture=32.0,
                    soil_temperature=26.0,
                    air_temperature=29.0,
                    soil_ph=6.7,
                    battery_level=22.0,
                    reading_timestamp=now - timedelta(minutes=48),
                    notes="Last heartbeat before wireless link degradation",
                    is_simulated=True,
                )
                db.add(aux_reading)
                total_readings += 1

            # Seed 14 days of realistic telemetry
            target_sm = fdata["target_current_moisture"]
            current_sm = target_sm + 10.0  # 14 days ago was higher

            for day_idx in range(14, -1, -1):
                day_date = now - timedelta(days=day_idx)
                # Weather
                ambient_temp = round(28.0 + random.uniform(-2, 3), 1)
                humidity = round(55.0 + random.uniform(-8, 12), 1)
                rain_prob = 15.0 if day_idx != 3 else 65.0
                cond = "Rainy" if rain_prob > 60 else ("Partly Cloudy" if random.random() > 0.4 else "Clear")

                w_obj = WeatherData(
                    field_id=fld.field_id,
                    forecast_timestamp=day_date.replace(hour=12, minute=0, second=0, microsecond=0),
                    temperature=ambient_temp,
                    humidity=humidity,
                    rainfall_probability=rain_prob,
                    wind_speed=12.5,
                    weather_condition=cond,
                )
                db.add(w_obj)
                total_weather += 1

                # Daily depletion
                if day_idx == 0:
                    current_sm = target_sm  # exactly matches target today
                else:
                    current_sm = max(22.0, current_sm - fdata["dry_rate"] + random.uniform(-0.5, 0.5))

                for hour, minute in [(6, 30), (17, 30)]:
                    r_dt = day_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                    r_sm = round(current_sm + (0.5 if hour == 6 else -0.5), 1)
                    if day_idx == 0 and hour == 17:
                        r_sm = target_sm

                    reading = SensorReading(
                        sensor_id=sensor.sensor_id,
                        field_id=fld.field_id,
                        soil_moisture=r_sm,
                        soil_temperature=round(ambient_temp - 2.0, 1),
                        air_temperature=ambient_temp,
                        soil_ph=6.8,
                        reading_timestamp=r_dt,
                        is_simulated=True,
                    )
                    db.add(reading)
                    total_readings += 1

        db.commit()
        print(f"Successfully configured 5 fields with {total_readings} sensor readings and {total_weather} weather records.")
    except Exception as e:
        db.rollback()
        print(f"Error during cleanup and seed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    cleanup_and_seed_5_fields()

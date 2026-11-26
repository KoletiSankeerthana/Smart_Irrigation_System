"""
Seeds realistic 14-day historical IoT sensor telemetry and weather forecasts
for fields in the KrishiJal PostgreSQL database.
Enables genuine multi-crop, multi-soil, multi-stage ML dataset building and model training.
"""
from datetime import datetime, timezone, timedelta
import random
import uuid
from app.database import SessionLocal
from app.models.field import Field
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData


def seed_realistic_telemetry():
    db = SessionLocal()
    try:
        fields = db.query(Field).all()
        print(f"Found {len(fields)} fields in PostgreSQL.")

        now = datetime.now(timezone.utc)
        random.seed(42)

        # Baseline agronomic profiles per crop
        crop_profiles = {
            "rice": {"opt_moisture": 62.0, "threshold": 50.0, "dry_rate": 2.8},
            "paddy": {"opt_moisture": 62.0, "threshold": 50.0, "dry_rate": 2.8},
            "wheat": {"opt_moisture": 42.0, "threshold": 38.0, "dry_rate": 2.2},
            "cotton": {"opt_moisture": 38.0, "threshold": 35.0, "dry_rate": 1.9},
            "maize": {"opt_moisture": 40.0, "threshold": 35.0, "dry_rate": 2.3},
            "corn": {"opt_moisture": 40.0, "threshold": 35.0, "dry_rate": 2.3},
            "tomato": {"opt_moisture": 48.0, "threshold": 44.0, "dry_rate": 2.7},
            "sugarcane": {"opt_moisture": 58.0, "threshold": 54.0, "dry_rate": 2.9},
        }

        # Delete previously seeded simulated readings so we have fresh, realistic data
        db.query(SensorReading).filter(SensorReading.is_simulated == True).delete()
        db.commit()
        print("Cleaned previous simulated readings.")
        total_readings_added = 0
        total_weather_added = 0

        # Select top 25 fields for clean telemetry seeding
        selected_fields = fields[:25] if len(fields) > 25 else fields

        for field in selected_fields:
            # 1. Ensure Sensor exists
            sensor = db.query(Sensor).filter(Sensor.field_id == field.field_id).first()
            if not sensor:
                sensor_id = f"SENS-{field.crop_type[:3].upper()}-{uuid.uuid4().hex[:6]}".upper()
                sensor = Sensor(
                    sensor_id=sensor_id,
                    field_id=field.field_id,
                    sensor_type="Capacitive FMCW Soil Probe",
                    installation_date=field.sowing_date or now.date(),
                    sensor_location="Center Root Zone (30cm)",
                    sensor_status="Online",
                )
                db.add(sensor)
                db.flush()

            # Determine crop profile
            c_name = (field.crop_type or "").lower()
            profile = None
            for k, p in crop_profiles.items():
                if k in c_name:
                    profile = p
                    break
            if not profile:
                profile = {"opt_moisture": 50.0, "threshold": 38.0, "dry_rate": 2.0}

            # State tracking across the 14 days
            current_moisture = profile["opt_moisture"] + random.uniform(-4, 4)

            for day_idx in range(14, -1, -1):
                day_date = now - timedelta(days=day_idx)

                # Weather for this day
                rain_prob = 10.0 if random.random() > 0.3 else random.uniform(55.0, 85.0)
                is_rain_day = rain_prob > 60.0
                ambient_temp = round(random.uniform(26.0, 34.0), 1)
                humidity = round(random.uniform(45.0, 80.0) if not is_rain_day else random.uniform(75.0, 95.0), 1)
                wind_speed = round(random.uniform(8.0, 18.0), 1)
                condition = "Rainy" if is_rain_day else ("Partly Cloudy" if random.random() > 0.5 else "Sunny")

                # Store weather snapshot
                forecast_dt = day_date.replace(hour=12, minute=0, second=0, microsecond=0)
                existing_w = (
                    db.query(WeatherData)
                    .filter(WeatherData.field_id == field.field_id, WeatherData.forecast_timestamp == forecast_dt)
                    .first()
                )
                if not existing_w:
                    w_obj = WeatherData(
                        field_id=field.field_id,
                        forecast_timestamp=forecast_dt,
                        temperature=ambient_temp,
                        humidity=humidity,
                        rainfall_probability=rain_prob,
                        wind_speed=wind_speed,
                        weather_condition=condition,
                    )
                    db.add(w_obj)
                    total_weather_added += 1

                # If rain occurred, soil moisture increases
                if is_rain_day:
                    current_moisture = min(85.0, current_moisture + random.uniform(14.0, 22.0))

                # Morning and Evening readings
                for hour, minute in [(6, 30), (17, 30)]:
                    reading_dt = day_date.replace(hour=hour, minute=minute, second=0, microsecond=0)

                    exists = (
                        db.query(SensorReading)
                        .filter(
                            SensorReading.sensor_id == sensor.sensor_id,
                            SensorReading.reading_timestamp == reading_dt,
                        )
                        .first()
                    )
                    if exists:
                        continue

                    # Deplete moisture
                    diurnal_loss = profile["dry_rate"] * (1.3 if hour == 17 else 0.7) + random.uniform(-0.3, 0.5)
                    current_moisture = max(18.0, current_moisture - diurnal_loss)

                    # Simulate farmer irrigating when very dry
                    if current_moisture < (profile["threshold"] - 6.0) and random.random() < 0.6:
                        # Recharged by irrigation
                        current_moisture = profile["opt_moisture"] + random.uniform(-2, 4)

                    soil_temp = round(ambient_temp - (3.0 if hour == 6 else 1.0) + random.uniform(-0.5, 0.5), 1)
                    air_temp = round(ambient_temp + (-2.5 if hour == 6 else 2.5) + random.uniform(-0.5, 0.5), 1)
                    soil_ph = round(6.5 + random.uniform(-0.4, 0.4), 2)

                    reading = SensorReading(
                        sensor_id=sensor.sensor_id,
                        field_id=field.field_id,
                        soil_moisture=round(current_moisture, 2),
                        soil_temperature=soil_temp,
                        air_temperature=air_temp,
                        soil_ph=soil_ph,
                        reading_timestamp=reading_dt,
                        is_simulated=True,
                    )
                    db.add(reading)
                    total_readings_added += 1

            db.commit()

        print(f"Successfully seeded {total_readings_added} sensor readings and {total_weather_added} weather records.")
    except Exception as e:
        db.rollback()
        print(f"Error seeding telemetry: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_realistic_telemetry()

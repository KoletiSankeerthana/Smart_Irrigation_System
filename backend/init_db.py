"""
Database initialization & seed script for KrishiJal PostgreSQL database.
Creates all tables and seeds demo farmer, fields, sensors, historical readings, and weather data.
"""
from datetime import date, datetime, timezone, timedelta
import random
from app.database import engine, Base, SessionLocal
from app.models import Farmer, Field, Sensor, SensorReading, WeatherData  # noqa: F401


def init_database(seed_demo: bool = True):
    print("Creating database tables in PostgreSQL...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")

    if not seed_demo:
        return

    db = SessionLocal()
    try:
        # Check if farmer exists
        farmer = db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first()
        if not farmer:
            print("Creating demo farmer...")
            farmer = Farmer(
                farmer_id="frm-001",
                farmer_name="Rajesh Patel",
                mobile_number="9876543210",
                email="rajesh.farmer@example.com",
            )
            db.add(farmer)
            db.flush()

        fields_data = [
            {
                "field_id": "fld-01",
                "farm_name": "Green Valley Organic Farms",
                "field_name": "Field 1 – Rice",
                "location": "North Basin, Plot 12",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "area_acres": 3.5,
                "soil_type": "Clay",
                "crop_type": "Rice",
                "crop_variety": "Basmati 1121",
                "sowing_date": date(2026, 1, 10),
                "growth_stage": "Vegetative",
                "sensor_id": "SENS-RICE-01",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Centre Plot (30cm root depth)",
                "base_moisture": 72.0,
                "base_soil_temp": 26.0,
                "base_air_temp": 30.0,
                "ph": 7.1,
            },
            {
                "field_id": "fld-02",
                "farm_name": "Green Valley Organic Farms",
                "field_name": "Field 2 – Wheat",
                "location": "Sector 4 Ridge, Plot 8",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "area_acres": 4.0,
                "soil_type": "Black Soil",
                "crop_type": "Wheat",
                "crop_variety": "Sharbati HD-2967",
                "sowing_date": date(2025, 11, 20),
                "growth_stage": "Flowering",
                "sensor_id": "SENS-WHEAT-02",
                "sensor_type": "TDR Frequency Domain Probe",
                "sensor_location": "East Sub-basin Root Level",
                "base_moisture": 32.0,
                "base_soil_temp": 24.0,
                "base_air_temp": 29.0,
                "ph": 6.8,
            },
            {
                "field_id": "fld-03",
                "farm_name": "Green Valley Organic Farms",
                "field_name": "Field 3 – Cotton",
                "location": "West Terrace Ridge, Plot 15",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Navalgund",
                "area_acres": 5.2,
                "soil_type": "Loamy",
                "crop_type": "Cotton",
                "crop_variety": "Bollgard II Hybrid",
                "sowing_date": date(2026, 1, 2),
                "growth_stage": "Vegetative",
                "sensor_id": "SENS-COTTON-03",
                "sensor_type": "Capacitive FMCW Soil Probe",
                "sensor_location": "Zone 3 Terrace Sub-surface",
                "base_moisture": 48.0,
                "base_soil_temp": 25.0,
                "base_air_temp": 28.0,
                "ph": 6.5,
            },
        ]

        for fd in fields_data:
            existing_field = db.query(Field).filter(Field.field_id == fd["field_id"]).first()
            if not existing_field:
                existing_field = Field(
                    field_id=fd["field_id"],
                    farmer_id=farmer.farmer_id,
                    farm_name=fd["farm_name"],
                    field_name=fd["field_name"],
                    location=fd["location"],
                    state=fd["state"],
                    district=fd["district"],
                    village=fd["village"],
                    area_acres=fd["area_acres"],
                    soil_type=fd["soil_type"],
                    crop_type=fd["crop_type"],
                    crop_variety=fd["crop_variety"],
                    sowing_date=fd["sowing_date"],
                    growth_stage=fd["growth_stage"],
                )
                db.add(existing_field)
                db.flush()

            existing_sensor = db.query(Sensor).filter(Sensor.sensor_id == fd["sensor_id"]).first()
            if not existing_sensor:
                existing_sensor = Sensor(
                    sensor_id=fd["sensor_id"],
                    field_id=existing_field.field_id,
                    sensor_type=fd["sensor_type"],
                    installation_date=fd["sowing_date"],
                    sensor_location=fd["sensor_location"],
                    sensor_status="Online",
                )
                db.add(existing_sensor)
                db.flush()

        # Seed 14-day historical telemetry and weather data if readings are fewer than 10
        total_readings = db.query(SensorReading).count()
        if total_readings < 10:
            print("Seeding 14-day historical telemetry and weather data...")
            now = datetime.now(timezone.utc)
            random.seed(42)

            for day_offset in range(14, -1, -1):
                day_date = now - timedelta(days=day_offset)

                for fd in fields_data:
                    # Morning (06:30 UTC) and Evening (17:30 UTC)
                    for hour, minute in [(6, 30), (17, 30)]:
                        reading_dt = day_date.replace(hour=hour, minute=minute, second=0, microsecond=0)

                        # Check if duplicate already exists
                        exists = (
                            db.query(SensorReading)
                            .filter(
                                SensorReading.sensor_id == fd["sensor_id"],
                                SensorReading.reading_timestamp == reading_dt,
                            )
                            .first()
                        )
                        if exists:
                            continue

                        # Add small diurnal and day-to-day drift
                        diurnal_variation = -3.5 if hour == 17 else 1.0
                        trend = -0.5 * (14 - day_offset)
                        moisture_val = max(18.0, min(88.0, fd["base_moisture"] + diurnal_variation + trend + random.uniform(-2, 2)))
                        soil_temp_val = round(fd["base_soil_temp"] + (2.5 if hour == 17 else -1.5) + random.uniform(-1, 1), 1)
                        air_temp_val = round(fd["base_air_temp"] + (4.0 if hour == 17 else -2.0) + random.uniform(-1, 1), 1)

                        reading = SensorReading(
                            sensor_id=fd["sensor_id"],
                            field_id=fd["field_id"],
                            soil_moisture=round(moisture_val, 1),
                            soil_temperature=soil_temp_val,
                            air_temperature=air_temp_val,
                            soil_ph=fd["ph"],
                            reading_timestamp=reading_dt,
                            is_simulated=True,
                            notes=f"Chronological telemetry run (Day -{day_offset}, {hour:02d}:{minute:02d} UTC)",
                        )
                        db.add(reading)

                    # Also seed a corresponding weather snapshot for that day
                    weather_dt = day_date.replace(hour=12, minute=0, second=0, microsecond=0)
                    weather_exists = (
                        db.query(WeatherData)
                        .filter(
                            WeatherData.field_id == fd["field_id"],
                            WeatherData.forecast_timestamp == weather_dt,
                        )
                        .first()
                    )
                    if not weather_exists:
                        weather_entry = WeatherData(
                            field_id=fd["field_id"],
                            temperature=round(28.0 + random.uniform(-2, 3), 1),
                            humidity=round(55.0 + random.uniform(-10, 15), 1),
                            rainfall_probability=round(random.choice([10.0, 20.0, 30.0, 15.0, 65.0]), 1),
                            wind_speed=round(10.0 + random.uniform(-3, 6), 1),
                            weather_condition="Partly Cloudy" if random.random() > 0.3 else "Sunny",
                            forecast_timestamp=weather_dt,
                            is_live=False,
                            provider="historical_simulation",
                            location_name=f"{fd['district']}, {fd['state']}",
                        )
                        db.add(weather_entry)

            db.commit()
            print("14-day historical telemetry and weather data successfully seeded.")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    init_database()

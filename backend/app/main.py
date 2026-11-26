import os
import sys

# Ensure backend venv site-packages are automatically discovered on sys.path
_CUR_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_CUR_DIR)
_VENV_PACKAGES = os.path.join(_BACKEND_DIR, "venv", "Lib", "site-packages")
if os.path.isdir(_VENV_PACKAGES) and _VENV_PACKAGES not in sys.path:
    sys.path.insert(0, _VENV_PACKAGES)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base
from app.models import farmer, field, sensor, weather, chat  # noqa: F401
from app.routes import (
    auth_routes,
    farmer_routes,
    field_routes,
    sensor_routes,
    weather_routes,
    ml_routes,
    ai_routes,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database tables exist on startup
    try:
        Base.metadata.create_all(bind=engine)
        from app.database import SessionLocal
        from app.models.farmer import Farmer
        from app.models.field import Field
        from app.models.sensor import SensorReading
        from app.models.weather import WeatherData
        from datetime import datetime, timezone

        with SessionLocal() as db:
            if not db.query(Farmer).first():
                f = Farmer(
                    farmer_id="frm-001",
                    farmer_name="Rajesh Kumar",
                    email="rajesh.farmer@example.com",
                    mobile_number="9876543210",
                    state="Karnataka",
                    district="Dharwad",
                    village="Navalgund",
                    preferred_language="en",
                )
                db.add(f)
                f1 = Field(
                    field_id="fld-001",
                    farmer_id="frm-001",
                    field_name="Field 1 - Rice (Paddy)",
                    crop_type="Rice",
                    crop_variety="Basmati 1121",
                    growth_stage="Vegetative",
                    area_acres=3.5,
                    soil_type="Clay",
                    irrigation_type="Flood / Furrow",
                )
                f2 = Field(
                    field_id="fld-002",
                    farmer_id="frm-001",
                    field_name="Field 2 - Cotton",
                    crop_type="Cotton",
                    crop_variety="Bt Cotton",
                    growth_stage="Flowering",
                    area_acres=2.5,
                    soil_type="Black Soil",
                    irrigation_type="Drip",
                )
                db.add_all([f1, f2])
                db.commit()

                sr1 = SensorReading(
                    field_id="fld-001",
                    sensor_id="sns-001",
                    soil_moisture=72.0,
                    soil_temperature=26.5,
                    soil_ph=6.8,
                    battery_level=94.0,
                    reading_timestamp=datetime.now(timezone.utc),
                )
                sr2 = SensorReading(
                    field_id="fld-002",
                    sensor_id="sns-002",
                    soil_moisture=34.0,
                    soil_temperature=28.0,
                    soil_ph=7.1,
                    battery_level=88.0,
                    reading_timestamp=datetime.now(timezone.utc),
                )
                w1 = WeatherData(
                    field_id="fld-001",
                    temperature=29.5,
                    humidity=58.0,
                    rainfall_probability=20.0,
                    wind_speed=8.5,
                    weather_condition="Partly Cloudy",
                    forecast_timestamp=datetime.now(timezone.utc),
                )
                db.add_all([sr1, sr2, w1])
                db.commit()
    except Exception as e:
        print(f"Startup DB init notice: {e}")
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Backend REST API for KrishiJal – AI-Powered Smart Irrigation System. "
        "Handles farmer & field registration, IoT sensor data ingestion & validation, "
        "PostgreSQL historical storage, and weather forecast integration."
    ),
    lifespan=lifespan,
)

# Configure CORS for Next.js frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth_routes.router)
app.include_router(farmer_routes.router)
app.include_router(field_routes.router)
app.include_router(sensor_routes.router)
app.include_router(weather_routes.router)
app.include_router(ml_routes.router)
app.include_router(ai_routes.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "running",
        "docs_url": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "database": "postgresql"}


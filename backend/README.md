# KrishiJal – FastAPI & PostgreSQL Backend

Backend REST API for **KrishiJal – AI-Powered Smart Irrigation System for Predictive Water Management and Crop Optimization**.

## Architecture

- **Framework**: FastAPI + Uvicorn
- **Database**: PostgreSQL (`krishijal_db`) with SQLAlchemy 2.0 ORM
- **Validation & Normalization**: Pydantic v2 + custom UTC/sensor validation utilities
- **Weather Provider**: OpenWeatherMap via `httpx` (with graceful regional fallback if API key is unset)

## Folder Structure

```text
backend/
├── app/
│   ├── main.py                # FastAPI entrypoint, CORS, lifespan DB init
│   ├── config.py              # Environment configuration & validation thresholds
│   ├── database.py            # SQLAlchemy engine, SessionLocal, Base
│   ├── models/                # SQLAlchemy ORM tables (farmers, fields, sensors, sensor_readings, weather_data)
│   ├── schemas/               # Pydantic v2 request/response schemas
│   ├── routes/                # REST API routers
│   ├── services/              # Business logic (sensor ingestion & weather integration)
│   └── utils/                 # Validation & UTC normalization helpers
├── tests/
│   └── test_api.py            # Pytest end-to-end API & validation suite
├── init_db.py                 # Creates PostgreSQL tables and seeds demo data
├── requirements.txt
└── .env.example
```

## Setup & Database Initialization

1. Create PostgreSQL database:
   ```sql
   CREATE DATABASE krishijal_db;
   ```
2. Configure environment variables:
   ```bash
   cp .env.example .env
   # Update DATABASE_URL and OPENWEATHER_API_KEY in .env
   ```
3. Install dependencies & initialize database:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   python init_db.py
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   Interactive Swagger API Docs: `http://localhost:8000/docs`

## Implemented REST Endpoints

### Farmers
- `POST /api/farmers/` — Register a farmer
- `GET /api/farmers/` — List registered farmers

### Fields
- `POST /api/fields/` — Register a field (with farmer & sensor association)
- `GET /api/fields/` — Retrieve all registered fields
- `GET /api/fields/{field_id}` — Retrieve single field details
- `PUT /api/fields/{field_id}` — Update field details
- `DELETE /api/fields/{field_id}` — Safely delete field and cascade sensors/readings

### Sensors & Telemetry
- `POST /api/sensors/data` — Ingest, validate, normalize (UTC), and store sensor reading
- `GET /api/sensors/data/{sensor_id}` — Retrieve historical readings for a sensor
- `GET /api/fields/{field_id}/sensor-readings` — Retrieve historical readings for a field
- `GET /api/sensors/latest/{field_id}` — Retrieve latest sensor reading for a field

### Weather Forecast
- `GET /api/weather/{field_id}` — Fetch & store weather forecast for a field's location
- `GET /api/weather/{field_id}/history` — Retrieve stored weather history for a field


# KrishiJal AI — Smart Irrigation System for Predictive Water Management and Crop Optimization

**Infosys Springboard Virtual Internship Project**  
*Track: Artificial Intelligence & Machine Learning (AI/ML) • Precision Agriculture • Full-Stack Web Platform*

[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2014-black?logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python)](https://python.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql)](https://www.postgresql.org/)
[![Scikit-Learn](https://img.shields.io/badge/ML-Scikit--Learn-F7931E?logo=scikit-learn)](https://scikit-learn.org/)
[![PyTorch](https://img.shields.io/badge/Deep%20Learning-PyTorch%20LSTM-EE4C2C?logo=pytorch)](https://pytorch.org/)
[![MLflow](https://img.shields.io/badge/Tracking-MLflow-0194E2?logo=mlflow)](https://mlflow.org/)
[![Ollama](https://img.shields.io/badge/AI%20Assistant-Ollama%20Llama%203.2-black)](https://ollama.com/)

---

## 🌾 1. Project Overview & Problem Statement

Agriculture in India faces acute environmental and economic crises:
- **Depleting Groundwater Tables:** Conventional flood irrigation causes 30%–50% water loss through surface runoff and deep percolation.
- **Erratic Monsoons & Climate Shocks:** Unpredictable rainfall patterns trigger drought stress or severe root-zone waterlogging.
- **High Electricity & Pumping Costs:** Inefficient manual watering wastes electricity and degrades topsoil nutrients.

**KrishiJal AI** is an end-to-end AgriTech platform that solves these challenges by combining real-time IoT soil telemetry (soil moisture, soil temperature, pH), meteorological forecasts (temperature, humidity, precipitation probability), and trained Machine Learning models to generate automated, time-slotted irrigation schedules. 

Farmers can interact with the system via a modern web dashboard or directly communicate with an edge **Multilingual AI Voice Assistant** in **Telugu (తెలుగు)**, **Hindi (हिन्दी)**, and **English**.

---

## 🏗️ 2. System Architecture

```text
                                 KRISHIJAL SYSTEM ARCHITECTURE
                                 
   +---------------------------------------------------------------------------------+
   |                               Next.js 14 Frontend                               |
   |   - Commercial Public Landing Page (/)                                         |
   |   - Farmer Dashboard (/dashboard) with Live Gauges & Recharts Visualizations    |
   |   - ML Engine Comparison & Interactive Field Predictor                         |
   |   - Multilingual Voice-Based AI Assistant (/ai-assistant) (STT & TTS)           |
   +---------------------------------------+-----------------------------------------+
                                           | HTTP REST APIs (JSON / Audio / Form)
                                           v
   +---------------------------------------------------------------------------------+
   |                               FastAPI Backend (Python)                          |
   |   - Auth & Farmer Data Isolation (/api/auth)                                    |
   |   - Field & IoT Sensor Management (/api/fields, /api/sensors)                   |
   |   - OpenWeatherMap Meteorological Service (/api/weather)                        |
   |   - ML Model Serving & Scheduling Engine (/api/ml)                              |
   |   - Multilingual Voice & Chat Service (/api/ai)                                 |
   +-----------------------+-------------------------------+-------------------------+
                           |                               |
                           v                               v
   +--------------------------------+             +----------------------------------+
   |      PostgreSQL Database       |             |   Edge AI & Ollama Integration   |
   |   - farmers, fields, sensors   |             |   - Llama 3.2 (3B) LLM           |
   |   - sensor_readings            |             |   - RAG Grounding on IoT State   |
   |   - weather_records            |             |   - Indic Language Prompts       |
   +--------------------------------+             +----------------------------------+
                           |
                           v
   +---------------------------------------------------------------------------------+
   |                       Machine Learning Pipeline & Engine                        |
   |   - Preprocessing: ColumnTransformer + StandardScaler + OneHotEncoder           |
   |   - Classification: Random Forest (Champion, F1=1.0), Gradient Boosting,        |
   |     Decision Tree, Logistic Regression, PyTorch LSTM                            |
   |   - Volume Regression: Gradient Boosting Regressor (R²=0.9822, MAE=17,839 L)    |
   |   - Schedule Optimizer: Low-evaporation windows (06:00-09:00 AM) & Rain delays  |
   |   - Experiment Tracking: MLflow Model Registry (sqlite:///backend/data/mlflow.db)|
   +---------------------------------------------------------------------------------+
```

---

## 🛠️ 3. Technology Stack

### Frontend
- **Framework:** Next.js 14 (App Router, Server & Client Components)
- **Library & Language:** React 18, TypeScript (Strict domain typing)
- **Styling:** Tailwind CSS with commercial AgriTech palette (Forest Green `#091f14`, Leaf Green, Soft Ivory `#faf8f5`, Beige)
- **Icons:** Lucide React
- **Data Visualizations:** Recharts (Soil moisture trends, water conservation comparisons)
- **Speech Processing:** Web Speech API (`webkitSpeechRecognition`) + HTML5 AudioContext direct PCM recording fallback

### Backend
- **Framework:** FastAPI (Python 3.12, Uvicorn ASGI Server)
- **ORM & Database:** SQLAlchemy, PostgreSQL (with SQLite resilience fallback for local dev)
- **Validation:** Pydantic v2
- **Audio & TTS:** Google TTS (`gTTS`), pyttsx3, SpeechRecognition, WAV PCM encoding

### Machine Learning & Data Science
- **Libraries:** Scikit-Learn, NumPy, Pandas, Joblib
- **Deep Learning:** PyTorch (2-Layer Recurrent LSTM sequence neural network)
- **Model Tracking:** MLflow (Run tracking, metric parameters, model registry)
- **Testing:** Pytest (12 automated unit and integration tests)

---

## 🚀 4. Key Features Implemented

### 1. Commercial SaaS Public Landing Page (`/`)
- Aerial photography hero section with forest-green contrast overlay.
- Dynamic CTA: **Sign In** (`/login`) & **Get Started** (`/register`) for visitors; **Go to Dashboard** for active farmer sessions.
- Interactive Multilingual AI Assistant demo tabs (Telugu, Hindi, English).
- 8 Core Feature cards and 4-step interactive agricultural workflow.

### 2. Machine Learning Irrigation Engine (`/api/ml`)
- **Trained Classifiers:** Random Forest (Champion, 100% test accuracy), Gradient Boosting (96.7%), Decision Tree (96.7%), Logistic Regression (100%), and LSTM (53.3%).
- **Volume Regression:** Predicts exact water requirement in Liters using Gradient Boosting Regressor ($R^2 = 0.9822$).
- **Low-Evaporation Scheduling:** Automatically plans water cycles during cooler periods (**06:00 AM – 09:00 AM** or **05:00 PM – 08:00 PM**) and automatically defers irrigation if rain probability $\ge 50\%$.
- **Strict Farmer Data Isolation:** Backend verifies `Field.farmer_id == current_farmer.farmer_id`, returning `HTTP 403 Forbidden` if another farmer attempts unauthorized access.

### 3. Multilingual Voice AI Assistant (`/ai-assistant`)
- Speech-to-Text in **Telugu**, **Hindi**, and **Indian English**.
- Seamless browser audio fallback for privacy-focused browsers like Brave.
- Native Text-to-Speech audio playback with Play/Pause/Stop controls.
- Real-time IoT sensor grounding: Answers are dynamically enhanced with live ML predictions (e.g. `🤖 KrishiJal ML Model Prediction (RandomForest • Confidence: 92.5%): No Irrigation Required`).

### 4. Farmer Dashboard & Management (`/dashboard`, `/my-fields`)
- Real-time soil moisture gauge cards with color-coded threshold status.
- Microclimate weather advisory with temperature, humidity, rainfall probability, and $ET_0$ indices.
- ML Dataset & Model Comparison section with interactive simulation sandbox.

---

## 📊 5. Machine Learning Benchmarks & Model Evaluation

Models were evaluated on a held-out 20% independent test fold (30 test records, 120 train records from `krishijal_ml_irrigation_dataset.csv`):

### Classification Benchmark (Irrigation Requirement):
| Algorithm | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Decision |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Random Forest Classifier** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **Selected Production Champion** |
| **Gradient Boosting Classifier** | 0.9667 | 1.0000 | 0.9286 | 0.9630 | 1.0000 | Production Alternative |
| **Decision Tree Classifier** | 0.9667 | 1.0000 | 0.9286 | 0.9630 | 0.9643 | Interpretable Baseline |
| **Logistic Regression** | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | Linear Baseline |
| **LSTM Neural Network** | 0.5333 | 0.5333 | 0.5333 | 0.5333 | 0.5226 | Underfitted (150 tabular rows) |

### Regression Benchmark (Volume Prediction in Liters):
| Regressor Algorithm | MAE (Liters) | RMSE (Liters) | $R^2$ Score | Outcome |
| :--- | :---: | :---: | :---: | :--- |
| **Gradient Boosting Regressor** | **17,839.8 L** | **54,028.8 L** | **0.9822** | **Selected Champion Regressor** |
| **Random Forest Regressor** | 31,865.3 L | 73,962.2 L | 0.9666 | Strong Baseline |
| **Linear Regression** | 158,785.2 L | 184,642.3 L | 0.7916 | Linear Baseline |

### Feature Importance Weights:
1. `soil_moisture_pct`: **23.01%**
2. `moisture_lag_1`: **21.96%**
3. `days_since_sowing`: **6.68%**
4. `weather_rainfall_prob_pct`: **5.67%**
5. `weather_humidity_pct`: **4.93%**
6. `field_area_acres`: **4.53%**
7. `soil_type_Clay`: **3.10%**
8. `weather_temperature_c`: **3.00%**

---

## 📡 6. API Endpoint Reference

### Machine Learning APIs (`/api/ml`)
- `POST /api/ml/train` — Trigger end-to-end multi-model training and MLflow tracking.
- `GET /api/ml/model/status` — Returns model version, champion architecture, and accuracy.
- `GET /api/ml/model/metrics` — Returns full classification report, confusion matrix, and feature importances.
- `GET /api/ml/model/info` — Returns numerical and categorical feature specifications.
- `POST /api/ml/predict-irrigation` — Executes real-time inference on a registered field or direct feature payload.
- `GET /api/ml/recommendations` — Returns ML recommendations for all fields owned by the authenticated farmer.
- `GET /api/ml/fields/{id}/recommendation` — Single-field real-time recommendation.
- `GET /api/ml/schedule/optimize` — Generates low-evaporation, weather-deferred irrigation schedule.
- `GET /api/ml/dataset/summary` — Returns dataset statistics and target distribution.
- `GET /api/ml/dataset/preview` — Returns clean tabular records for inspection.
- `GET /api/ml/dataset/download` — Exports `krishijal_ml_irrigation_dataset.csv`.

### Multilingual AI Assistant APIs (`/api/ai`)
- `POST /api/ai/chat` — Conversational agricultural assistant grounded with IoT sensor telemetry.
- `POST /api/ai/tts` — Multilingual audio speech synthesis (Telugu, Hindi, English).
- `POST /api/ai/transcribe` — Backend audio transcription for recorded voice input.
- `GET /api/ai/health` — Status of the Ollama language model runtime.

---

## 💻 7. Installation & Setup Instructions

### Prerequisites
- **Node.js:** `v18.17+` or `v20.x`
- **Python:** `v3.11` or `v3.12`
- **PostgreSQL:** `v14+` (Optional: SQLite dev fallback is active by default)
- **Ollama:** (Optional, for local LLM inference) with `llama3.2:3b`

### 1. Clone the Repository
```bash
git clone https://github.com/KoletiSankeerthana/Smart_Irrigation_System.git
cd Smart_Irrigation_System
```

### 2. Backend Setup (FastAPI & ML Engine)
```bash
cd backend
python -m venv venv

# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

#### Run Automated Test Suite (12 Tests):
```bash
pytest tests/test_ml_pipeline.py -v
```

#### Train the ML Models & Save Production Artifacts:
```bash
python -m app.ml.train_model
```

#### Start the FastAPI Server:
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation will be available at: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 3. Frontend Setup (Next.js 14)
Open a new terminal at the project root:
```bash
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## 🔑 8. Demo Farmer Credentials

For evaluation and testing:
- **Email:** `rajesh.patel@krishijal.in`
- **Password:** `farmer123`
- *Or click the one-click **"Try Evaluator Demo Account"** button on the Login page.*

---

## 📁 9. Project Directory Structure

```text
infosys_project/
├── backend/
│   ├── app/
│   │   ├── ml/
│   │   │   ├── saved_models/              # Production serialized pipelines
│   │   │   │   ├── irrigation_model.joblib
│   │   │   │   ├── irrigation_volume_model.joblib
│   │   │   │   ├── model_metadata.json
│   │   │   │   └── evaluation_metrics.json
│   │   │   ├── dataset_builder.py         # PostgreSQL -> CSV dataset pipeline
│   │   │   ├── dataset_loader.py          # Train/test split with chronological support
│   │   │   ├── preprocessing.py           # Scikit-learn ColumnTransformer pipelines
│   │   │   ├── train_model.py             # Multi-algorithm benchmark & MLflow logging
│   │   │   ├── lstm_model.py              # PyTorch recurrent neural network
│   │   │   ├── predict.py                 # Real-time inference & data isolation
│   │   │   ├── schedule_optimizer.py      # Low-evaporation time-slotted scheduler
│   │   │   └── mlflow_tracker.py          # MLflow run logging & model registry
│   │   ├── models/                        # SQLAlchemy database models
│   │   ├── routes/                        # FastAPI endpoint controllers
│   │   └── services/                      # AI assistant & weather business logic
│   ├── data/
│   │   ├── krishijal_ml_irrigation_dataset.csv
│   │   ├── dataset_metadata.json
│   │   └── mlflow.db
│   ├── docs/                              # Technical reports and specifications
│   ├── tests/                             # Pytest automated test suites
│   ├── requirements.txt                   # Python dependencies
│   └── .env.example
├── src/
│   ├── app/                               # Next.js App Router pages
│   │   ├── ai-assistant/page.tsx          # Multilingual Voice AI Assistant
│   │   ├── dashboard/page.tsx             # Main Farmer Dashboard
│   │   ├── my-fields/page.tsx             # Field CRUD & Management
│   │   ├── soil-monitoring/page.tsx       # IoT Sensor Telemetry
│   │   ├── weather/page.tsx               # Agro-Weather & ET0 Forecast
│   │   ├── login/page.tsx                 # Farmer Authentication
│   │   ├── register/page.tsx              # Farmer Onboarding
│   │   └── page.tsx                       # Commercial Public Landing Page
│   ├── components/                        # UI components & dashboard sections
│   ├── lib/                               # Auth context, API clients, translations
│   └── types/                             # TypeScript domain models
├── package.json                           # Frontend dependencies
├── tsconfig.json                          # TypeScript configuration
├── next.config.js                         # Next.js build configuration
├── .gitignore                             # Clean production Git ignore rules
└── README.md                              # Main project documentation
```

---

## 🔮 10. Future Roadmap

1. **Hardware Ingestion:** Direct integration with field-level ESP32 / LoRaWAN gateways for automated solenoid valve actuation.
2. **Satellite Remote Sensing:** Ingestion of Sentinel-2 / Landsat NDVI vegetation health indices for macro-canopy moisture mapping.
3. **Soil Salinity Tracking:** Expansion of fertilizer and Electrical Conductivity (EC) sensor monitoring to combat soil degradation.

---

## 📄 License & Attribution

Developed as part of the **Infosys Springboard Virtual Internship Program (2026)**.  
Project Name: **KrishiJal – AI-Powered Smart Irrigation System**. All rights reserved.

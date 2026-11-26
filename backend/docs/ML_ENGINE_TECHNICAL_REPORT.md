# KRISHIJAL — MACHINE LEARNING IRRIGATION SCHEDULING ENGINE
## Comprehensive Technical Report & Architectural Specification

**Project:** AI-Powered Smart Irrigation System for Predictive Water Management and Crop Optimization  
**Module:** Machine Learning (ML) Irrigation Scheduling Engine  
**Release:** Version 1.2.0 (Production-Ready)  
**Date:** November 2026  

---

### 1. Executive Summary

The Machine Learning (ML)-Based Irrigation Scheduling Engine in **KrishiJal** provides predictive, sensor-grounded, and meteorological-aware water management for registered agricultural fields. It fuses:
1. Ground-level IoT soil moisture and temperature telemetry
2. Hyperlocal weather forecasts (temperature, humidity, precipitation probability, wind speed)
3. Crop phenological growth stages (vegetative, flowering, fruiting) and FAO-56 crop coefficients ($K_c$, $ET_c$)
4. Historical sequential moisture trends and moisture rates of change

The system evaluates four supervised classification algorithms (**Random Forest**, **Gradient Boosting**, **Decision Tree**, and **Logistic Regression**), evaluates deep temporal sequence architectures (**LSTM**), and benchmarks volume regressors (**Gradient Boosting Regressor**, **Random Forest Regressor**, and **Linear Regression**). The champion models are serialized and versioned via **MLflow**, serving sub-second inference through FastAPI endpoints and grounding multilingual conversational responses in the AI Assistant (Telugu, Hindi, and English).

---

### 2. Dataset Description & Validation (Phase 1)

* **Location:** `backend/data/krishijal_ml_irrigation_dataset.csv`
* **Metadata Location:** `backend/data/dataset_metadata.json`
* **Total Records:** 150 validated rows
* **Total Columns:** 33 features and telemetry variables
* **Missing Telemetry in Features:** 0 null values across all 15 input features (verified through automated cleaning and median imputation).
* **Missing Values in Ground-Truth Flow Logs:** `actual_irrigation_logged` is null for all 150 rows. Physical digital flow meters / valve actuation loggers have not yet been deployed in the physical field.
* **Class Distribution (`requires_irrigation`):**
  * `0 (No Irrigation Needed)`: 80 records (53.33%)
  * `1 (Irrigation Required)`: 70 records (46.67%)
  * *Status:* Highly balanced binary target distribution with zero extreme class skew.
* **Agricultural Scope:**
  * **Crops:** Rice (30), Wheat (30), Cotton (30), Maize (30), Tomato (30)
  * **Soil Types:** Clay (30), Black Soil (30), Loamy (30), Red Soil (30), Sandy Loam (30)
  * **Growth Stages:** Vegetative (90), Flowering (30), Fruiting (30)

#### Target Variable Definition:
- **Binary Irrigation Target (`requires_irrigation`):** Derived from FAO-56 Irrigation and Drainage Paper principles using crop-specific Volumetric Water Content (VWC) thresholds, reproductive stage adjustments (+3.0% threshold during flowering/fruit formation), and meteorological deferral (paused if precipitation probability $\ge 50\%$).
- **Rule-Derived Disclosure:** In strict compliance with scientific integrity, model evaluation metrics reflect agreement with expert FAO-56 agronomic rules rather than empirical historical valve closures by human farmers.

---

### 3. Feature Engineering & Preprocessing Pipeline (Phase 2)

The feature matrix $X$ consists of **15 features** (12 numerical, 3 categorical):

| Feature Name | Category | Description |
| :--- | :--- | :--- |
| `soil_moisture_pct` | Numerical | Real-time volumetric soil water content (%) |
| `soil_temperature_c` | Numerical | Sensor-measured soil temperature (°C) |
| `air_temperature_c` | Numerical | Local ambient canopy air temperature (°C) |
| `weather_temperature_c` | Numerical | Hyperlocal meteorological ambient temperature (°C) |
| `weather_humidity_pct` | Numerical | Relative atmospheric humidity (%) |
| `weather_rainfall_prob_pct`| Numerical | Precipitation forecast probability (%) |
| `weather_wind_speed_kmh` | Numerical | Surface wind velocity (km/h) |
| `soil_ph` | Numerical | Soil chemical acidity/alkalinity index |
| `field_area_acres` | Numerical | Registered land surface area (acres) |
| `days_since_sowing` | Numerical | Phenological age since sowing |
| `moisture_lag_1` | Numerical | Historical previous time-step moisture (%) |
| `moisture_change_rate` | Numerical | First-derivative rate of moisture depletion ($\Delta \% / \Delta t$) |
| `crop_type` | Categorical | Crop identity (Rice, Wheat, Cotton, Maize, Tomato) |
| `soil_type` | Categorical | Soil texture classification (Clay, Black Soil, Loamy, Red Soil, Sandy Loam) |
| `crop_growth_stage` | Categorical | Phenological stage (Vegetative, Flowering, Fruiting) |

#### Preprocessing Architecture:
- Built with `sklearn.compose.ColumnTransformer` and `sklearn.pipeline.Pipeline`:
  - **Numerical Transformer:** `SimpleImputer(strategy="median")` $\rightarrow$ `StandardScaler()`
  - **Categorical Transformer:** `SimpleImputer(strategy="constant", fill_value="Unknown")` $\rightarrow$ `OneHotEncoder(handle_unknown="ignore", sparse_output=False)`
- **Data Leakage Prevention:** Preprocessing pipelines are fit strictly on training partitions (`X_train`) and applied symmetrically to test/inference sets.
- **Train/Test Splitting:** Supports both stratified random splitting and sequential chronological splitting (`chronological=True`) for time-series evaluation.

---

### 4. Algorithms Evaluated & Model Comparison (Phase 3 & 4)

Experiments were conducted across candidate classification and volume regression algorithms evaluated on an independent held-out 20% test fold (30 test records, 120 train records).

#### Classification Performance Comparison:

| Algorithm | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Decision Outcome |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Random Forest Classifier** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **Selected Champion** |
| **Gradient Boosting Classifier**| 0.9667 | 1.0000 | 0.9286 | 0.9630 | 1.0000 | Production Alternative |
| **Decision Tree Classifier** | 0.9667 | 1.0000 | 0.9286 | 0.9630 | 0.9643 | Interpretable Baseline |
| **Logistic Regression** | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | Linear Baseline |
| **LSTM Neural Network** | 0.5333 | 0.5333 | 0.5333 | 0.5333 | 0.5226 | Underfitted (Insufficient sequences) |

#### Regression Performance Comparison (Irrigation Liters):

| Regressor Algorithm | MAE (Liters) | RMSE (Liters) | $R^2$ Score | Outcome |
| :--- | :---: | :---: | :---: | :--- |
| **Gradient Boosting Regressor** | **17,839.8 L** | **54,028.8 L** | **0.9822** | **Selected Champion Regressor** |
| **Random Forest Regressor** | 31,865.3 L | 73,962.2 L | 0.9666 | Strong Ensemble Baseline |
| **Linear Regression** | 158,785.2 L | 184,642.3 L | 0.7916 | Baseline Regressor |

#### Evaluation Rationale & Why Random Forest Won:
1. **Ensemble Stability:** Random Forest demonstrates superior variance reduction on non-linear soil-moisture boundaries compared to single Decision Trees.
2. **Deep Learning Sequence Suitability (LSTM Analysis):** The 2-layer PyTorch LSTM achieved only 53.3% accuracy ($F_1 = 0.5333$). Deep recurrent neural networks require thousands of continuous high-frequency temporal readings. With 150 historical records, tree-based ensemble methods vastly outperform deep learning architectures.
3. **Confusion Matrix for Champion Random Forest:**
   $$\begin{pmatrix} TN = 16 & FP = 0 \\ FN = 0 & TP = 14 \end{pmatrix}$$
   Zero false positives and zero false negatives on held-out test data.

---

### 5. Feature Importance Analysis

Feature importances extracted from the fitted production Random Forest pipeline:

```text
1. soil_moisture_pct          : 23.01%  ███████████████████████
2. moisture_lag_1             : 21.96%  ██████████████████████
3. days_since_sowing          :  6.68%  ███████
4. weather_rainfall_prob_pct  :  5.67%  ██████
5. weather_humidity_pct       :  4.93%  █████
6. field_area_acres           :  4.53%  █████
7. soil_type_Clay             :  3.10%  ███
8. weather_temperature_c      :  3.00%  ███
9. crop_growth_stage_Vegetative: 2.98%  ███
10. air_temperature_c         : 2.89%  ███
11. soil_temperature_c        : 2.56%  ███
```

*Key Agronomic Insight:* Real-time soil moisture (`soil_moisture_pct`) and preceding sequential moisture (`moisture_lag_1`) account for **~45% of total predictive decision weight**, followed by crop maturity (`days_since_sowing`) and upcoming weather rainfall risk (`weather_rainfall_prob_pct`).

---

### 6. Irrigation Scheduling Engine (Phase 6)

The schedule optimizer (`app/ml/schedule_optimizer.py`) translates raw model predictions into actionable farming instructions:
- **Low-Evaporation Scheduling:** Defers irrigation cycles to early morning (**06:00 AM – 09:00 AM**) or late evening (**05:00 PM – 08:00 PM**) to avoid peak solar evaporative losses.
- **Precipitation Deferral:** Pauses irrigation if forecast rainfall probability exceeds 50%, saving energy and avoiding waterlogging.
- **Urgency Grading:**
  - `HIGH`: Moisture $\le$ 30% or reproductive critical stage.
  - `MEDIUM`: Moisture between 30%–40% and rainfall probability $< 25\%$.
  - `LOW`: Moisture optimal; regular schedule maintained.

---

### 7. FastAPI Model-Serving Endpoints (Phase 7)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/ml/train` | Triggers multi-algorithm training & MLflow logging. |
| `GET` | `/api/ml/model/status` | Returns training state, timestamp, accuracy, and champion model. |
| `GET` | `/api/ml/model/metrics` | Returns full evaluation metrics, confusion matrix, and feature importances. |
| `GET` | `/api/ml/model/info` | Returns feature specifications and list of evaluated algorithms. |
| `POST` | `/api/ml/predict-irrigation` | Generates inference for an authenticated field or direct features. |
| `GET` | `/api/ml/recommendations` | Returns ML recommendations for all fields owned by the authenticated farmer. |
| `GET` | `/api/ml/fields/{id}/recommendation`| Returns recommendation for a specific registered field. |
| `GET` | `/api/ml/dataset/summary` | Returns dataset record counts, features, and target distribution. |
| `GET` | `/api/ml/dataset/preview` | Returns paginated preview of clean dataset records. |
| `POST` | `/api/ml/dataset/build` | Rebuilds and exports dataset from live PostgreSQL database. |
| `GET` | `/api/ml/dataset/download` | Downloads `krishijal_ml_irrigation_dataset.csv`. |

---

### 8. Strict Farmer Data Isolation (Phase 8)

Data isolation is enforced at the database query level:
1. Every field prediction validates `Field.farmer_id == current_farmer.farmer_id`.
2. Attempts by Farmer B to access telemetry or predictions for Farmer A's field trigger an immediate **`HTTP 403 Forbidden` (`PermissionError: Access denied: Field does not belong to the authenticated farmer`)**.
3. Non-existent field IDs return **`HTTP 404 Not Found`**.
4. Verified via automated pytest test case `test_farmer_data_isolation`.

---

### 9. AI Assistant Integration (Phase 10)

The ML prediction engine is directly integrated into the multilingual conversational AI Assistant (`backend/app/services/ai_service.py`). When a farmer asks about irrigation in Telugu, Hindi, or English:
1. Retrieves real-time IoT soil sensor telemetry.
2. Ingests local weather forecast.
3. Executes `predict_for_field()` to generate ML decision, confidence percentage, volume requirement, and low-evaporation schedule.
4. Appends a distinct, transparent ML grounding note:
   - **English:** `🤖 KrishiJal ML Model Prediction (RandomForest • Confidence: 92.5%): No Irrigation Required.`
   - **Telugu:** `🤖 క్రిషిజాల్ ML ప్రిడిక్షన్ (RandomForest • ఖచ్చితత్వం: 92.5%): నీటిపారుదల అవసరం లేదు.`
   - **Hindi:** `🤖 कृषि-जल ML मॉडल भविष्यवाणी (RandomForest • विश्वास: 92.5%): सिंचाई की आवश्यकता नहीं है.`

---

### 10. Execution Commands

#### 1. Run Automated Test Suite:
```powershell
cd backend
.\venv\Scripts\pytest.exe tests/test_ml_pipeline.py -v
```

#### 2. Trigger Model Training CLI:
```powershell
cd backend
.\venv\Scripts\python.exe -m app.ml.train_model
```

#### 3. Start Backend Server:
```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

#### 4. Test Prediction API via cURL:
```powershell
curl.exe -s http://127.0.0.1:8000/api/ml/recommendations
```

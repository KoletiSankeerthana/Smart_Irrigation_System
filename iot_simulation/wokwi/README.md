# KrishiJal Wokwi ESP32 Soil Moisture Simulation

> **Simulation Notice:** Telemetry emitted from this Wokwi firmware sets `"source": "wokwi"` and is marked `is_simulated = true` in KrishiJal PostgreSQL. Do not present Wokwi readings as live physical field hardware.

## Hardware Components (`diagram.json`)

| Wokwi Part | ESP32 Pin | Purpose |
|---|---|---|
| `wokwi-potentiometer` (`soil_probe`) | `GPIO34` (`ADC1_CH6`), `3V3`, `GND` | Simulated analog capacitive soil moisture probe |
| `wokwi-dht22` (`dht`) | `GPIO15`, `3V3`, `GND` | Ambient temperature (°C) & relative humidity (%) |
| `wokwi-led` (`tx_led`) + `220Ω` resistor | `GPIO2`, `GND` | Telemetry TX status indicator (1 long blink = OK, 3 short blinks = error) |
| `wokwi-relay-module` (`valve_relay`) | `GPIO26`, `3V3`, `GND` | Simulated irrigation valve relay actuator (NO/NC visual switching) |
| `wokwi-led` (`valve_led`) + `220Ω` resistor | `GPIO27`, `GND` | Simulated Valve ON/OFF visual indicator |

## Calibration Formula

The ESP32 reads 10 averaged 12-bit ADC samples (`0–4095`) on `GPIO34` and maps them using configurable endpoints in `include/config.h`:

```cpp
moisture_pct = ((DRY_ADC_VALUE - raw_adc) / (DRY_ADC_VALUE - WET_ADC_VALUE)) * 100.0
```

- Default `DRY_ADC_VALUE = 3500` (`0%` moisture)
- Default `WET_ADC_VALUE = 1200` (`100%` moisture)
- Clamped strictly to `[0.0%, 100.0%]`

## Setup & Execution Steps

### 1. Register the Device in KrishiJal
1. Start the KrishiJal FastAPI backend (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) and Next.js frontend (`http://localhost:3000`).
2. Log in as your farmer account and open **Soil Monitoring -> IoT & Wokwi Devices** (or send an authenticated `POST /api/iot/devices` request).
3. Register a device (for example `device_id: "ESP32_KJ_001"`, `device_source: "wokwi"`) mapped to one of your registered fields (`field_id`).
4. Copy the provisioned `X-Device-Key` shown once on registration.

### 2. Configure Firmware
Edit [include/config.h](include/config.h):

```cpp
#define KRISHIJAL_TELEMETRY_URL "http://host.wokwi.internal:8000/api/iot/telemetry"
#define KRISHIJAL_DEVICE_ID "ESP32_KJ_001"
#define KRISHIJAL_FIELD_ID "fld-001"
#define KRISHIJAL_DEVICE_API_KEY "kjdev_your_generated_key"
```

- **Running in VS Code (Wokwi extension + PlatformIO):** Use `http://host.wokwi.internal:8000/api/iot/telemetry` so the Wokwi private gateway reaches your local FastAPI port `8000`.
- **Running in Wokwi Web:** Expose your local backend cleanly (e.g., `ngrok http 8000`) and set `KRISHIJAL_TELEMETRY_URL` to `https://<your-ngrok-host>/api/iot/telemetry`.

### 3. Build & Simulate
```bash
cd iot_simulation/wokwi
pio run
```
Then open `diagram.json` in VS Code with the Wokwi Simulator extension and click **Start Simulation**.

### 4. Verify End-to-End Flow
1. Watch the **Serial Monitor** (`115200` baud) output raw ADC, calibrated soil moisture %, temperature, humidity, UTC timestamp, and `HTTP 201` responses.
2. Adjust the potentiometer toward dry (`ADC >= 3000`, moisture `< field threshold_min`) and confirm:
   - Reading is stored in PostgreSQL `sensor_readings` with `source = "wokwi"` and `is_simulated = true`.
   - Active drought/low-moisture alert appears in KrishiJal **Alerts & Notifications**.
   - **Soil Monitoring** and **Analytics & History** plot the simulated telemetry badge accurately.
3. Temporarily stop the backend or disconnect Wi-Fi to verify the firmware retries (`MAX_RETRY_ATTEMPTS = 3`) with backoff and logs failure diagnostics cleanly without crashing.

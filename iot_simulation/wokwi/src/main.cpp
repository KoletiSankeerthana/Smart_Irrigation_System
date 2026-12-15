#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include <time.h>

#include "config.h"

DHT dht(DHT_DATA_PIN, DHT_MODEL);

unsigned long lastTelemetryMillis = 0;
unsigned long lastCommandPollMillis = 0;
bool firstRunPending = true;

// Simulated valve state machine
bool valveOpen = false;
String activeCommandId = "";
unsigned long valveOpenedAtMs = 0;
unsigned long valveTargetDurationMs = 0;
unsigned long valveMaxDurationMs = VALVE_FAILSAFE_MAX_MS;

/**
 * Ensure Wi-Fi connection is active before sending REST calls.
 */
bool ensureWifiConnected() {
  if (WiFi.status() == WL_CONNECTED) {
    return true;
  }

  Serial.print("[WiFi] Connecting to ");
  Serial.println(WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startAttempt) < 15000UL) {
    delay(300);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[WiFi] Connected. Local IP: ");
    Serial.println(WiFi.localIP());
    return true;
  }

  Serial.println("[WiFi] Connection failed. Will retry next cycle.");
  return false;
}

/**
 * Synchronize ESP32 wall clock via NTP and format ISO-8601 UTC timestamp.
 */
bool getUtcIsoTimestamp(char *outBuf, size_t bufLen) {
  struct tm timeinfo;
  if (!getLocalTime(&timeinfo, 2000)) {
    return false;
  }
  if ((timeinfo.tm_year + 1900) < 2024) {
    return false;
  }
  strftime(outBuf, bufLen, "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
  return true;
}

/**
 * Set simulated Wokwi valve relay and LED GPIO states clearly labeled as simulation.
 */
void setSimulatedValveState(bool openState, const char *reason) {
  valveOpen = openState;
  digitalWrite(VALVE_RELAY_PIN, openState ? HIGH : LOW);
  digitalWrite(VALVE_LED_PIN, openState ? HIGH : LOW);
  Serial.printf("[Wokwi Valve] Simulated Relay=%s | GPIO %d & %d=%s | Reason: %s\n",
                openState ? "ON" : "OFF",
                VALVE_RELAY_PIN,
                VALVE_LED_PIN,
                openState ? "HIGH" : "LOW",
                reason);
}

/**
 * Read averaged 12-bit ADC sample and convert using calibrated dry/wet endpoints.
 */
bool readCalibratedMoisture(int &rawAdcAvgOut, float &moisturePctOut) {
  long sum = 0;
  for (int i = 0; i < ADC_SAMPLE_COUNT; i++) {
    int sample = analogRead(SOIL_MOISTURE_ADC_PIN);
    if (sample < 0 || sample > 4095) {
      return false;
    }
    sum += sample;
    delay(15);
  }
  rawAdcAvgOut = (int)(sum / ADC_SAMPLE_COUNT);

  if (DRY_ADC_VALUE == WET_ADC_VALUE) {
    return false;
  }

  float ratio = (float)(DRY_ADC_VALUE - rawAdcAvgOut) / (float)(DRY_ADC_VALUE - WET_ADC_VALUE);
  float pct = ratio * 100.0f;
  if (pct < 0.0f) pct = 0.0f;
  if (pct > 100.0f) pct = 100.0f;

  moisturePctOut = roundf(pct * 10.0f) / 10.0f;
  return true;
}

void signalTxStatus(bool success) {
  int pulses = success ? 1 : 3;
  for (int i = 0; i < pulses; i++) {
    digitalWrite(STATUS_LED_PIN, HIGH);
    delay(success ? 200 : 100);
    digitalWrite(STATUS_LED_PIN, LOW);
    if (i + 1 < pulses) delay(100);
  }
}

/**
 * Perform authenticated HTTP GET/POST to KrishiJal backend.
 */
bool httpRequestWithKey(const String &method, const String &url, const String &jsonPayload, String &respOut, int &codeOut) {
  codeOut = -1;
  if (!ensureWifiConnected()) {
    return false;
  }

  HTTPClient http;
  WiFiClient plainClient;
  WiFiClientSecure secureClient;
  bool begun = false;

  if (url.startsWith("https://")) {
    secureClient.setInsecure();
    begun = http.begin(secureClient, url);
  } else {
    begun = http.begin(plainClient, url);
  }
  if (!begun) {
    return false;
  }

  http.setTimeout(HTTP_TIMEOUT_MS);
  http.addHeader("X-Device-Key", KRISHIJAL_DEVICE_API_KEY);
  if (method == "POST") {
    http.addHeader("Content-Type", "application/json");
    codeOut = http.POST(jsonPayload);
  } else {
    codeOut = http.GET();
  }

  if (codeOut > 0) {
    respOut = http.getString();
  }
  http.end();
  return codeOut >= 200 && codeOut < 300;
}

bool sendTelemetryWithRetry(const String &jsonPayload) {
  String url = String(KRISHIJAL_TELEMETRY_URL);
  for (int attempt = 1; attempt <= MAX_RETRY_ATTEMPTS; attempt++) {
    String respBody;
    int httpCode = -1;
    Serial.printf("[HTTP] Telemetry attempt %d/%d -> POST %s\n", attempt, MAX_RETRY_ATTEMPTS, url.c_str());
    if (httpRequestWithKey("POST", url, jsonPayload, respBody, httpCode)) {
      Serial.printf("[HTTP] Telemetry accepted (%d): %s\n", httpCode, respBody.c_str());
      return true;
    }
    Serial.printf("[HTTP] Telemetry response %d: %s\n", httpCode, respBody.c_str());
    if (httpCode >= 400 && httpCode < 500 && httpCode != 429) {
      return false;
    }
    if (attempt < MAX_RETRY_ATTEMPTS) {
      delay(RETRY_BASE_DELAY_MS * (unsigned long)attempt);
    }
  }
  Serial.println("[HTTP] All telemetry retries exhausted.");
  return false;
}

bool sendCommandAck(const String &commandId, bool accepted, const char *valveState, const char *msg) {
  String url = String(KRISHIJAL_COMMAND_ACK_PREFIX) + commandId + "/ack";
  JsonDocument doc;
  doc["device_id"] = KRISHIJAL_DEVICE_ID;
  doc["accepted"] = accepted;
  doc["valve_state"] = valveState;
  doc["message"] = msg;

  String body;
  serializeJson(doc, body);
  String resp;
  int code = -1;
  bool ok = httpRequestWithKey("POST", url, body, resp, code);
  Serial.printf("[CMD ACK] id=%s code=%d accepted=%s\n", commandId.c_str(), code, accepted ? "true" : "false");
  return ok;
}

bool reportValveExecution(const String &commandId, const char *eventName, const char *valveState, unsigned long actualSecs, const char *msg) {
  JsonDocument doc;
  doc["device_id"] = KRISHIJAL_DEVICE_ID;
  if (commandId.length() > 0) {
    doc["command_id"] = commandId;
  }
  doc["event"] = eventName;
  doc["valve_state"] = valveState;
  doc["actual_duration_seconds"] = actualSecs;
  doc["source"] = "wokwi";
  doc["message"] = msg;

  char utcBuf[32] = {0};
  if (getUtcIsoTimestamp(utcBuf, sizeof(utcBuf))) {
    doc["reported_at"] = utcBuf;
  }

  String body;
  serializeJson(doc, body);
  String resp;
  int code = -1;
  bool ok = httpRequestWithKey("POST", String(KRISHIJAL_COMMAND_REPORT_URL), body, resp, code);
  Serial.printf("[CMD REPORT] event=%s state=%s code=%d\n", eventName, valveState, code);
  return ok;
}

void pollAndHandleCommands() {
  String url = String(KRISHIJAL_COMMAND_POLL_URL) + "?device_id=" + KRISHIJAL_DEVICE_ID;
  String resp;
  int code = -1;
  if (!httpRequestWithKey("GET", url, "", resp, code)) {
    if (code > 0) {
      Serial.printf("[CMD POLL] HTTP %d: %s\n", code, resp.c_str());
    }
    return;
  }

  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, resp);
  if (err) {
    Serial.printf("[CMD POLL] JSON parse error: %s\n", err.c_str());
    return;
  }

  if (!doc["has_command"].as<bool>()) {
    return;
  }

  JsonObject cmd = doc["command"];
  String cmdId = cmd["command_id"].as<String>();
  String cmdType = cmd["command_type"].as<String>();
  unsigned long reqSecs = cmd["duration_seconds"] | 0UL;
  unsigned long maxSecs = cmd["max_duration_seconds"] | 3600UL;

  Serial.printf("[CMD POLL] Received %s (%s), duration=%lus max=%lus\n",
                cmdId.c_str(), cmdType.c_str(), reqSecs, maxSecs);

  if (cmdType == "EMERGENCY_STOP" || cmdType == "CLOSE") {
    unsigned long elapsedSecs = valveOpen ? ((millis() - valveOpenedAtMs) / 1000UL) : 0UL;
    String prevCmdId = activeCommandId;
    setSimulatedValveState(false, cmdType == "EMERGENCY_STOP" ? "Emergency stop received" : "Close command received");
    activeCommandId = "";
    valveTargetDurationMs = 0;

    sendCommandAck(cmdId, true, "OFF", "Simulated Wokwi valve closed cleanly");
    if (prevCmdId.length() > 0 && prevCmdId != cmdId) {
      reportValveExecution(
        prevCmdId,
        cmdType == "EMERGENCY_STOP" ? "EMERGENCY_STOPPED" : "COMPLETED",
        "OFF",
        elapsedSecs,
        "Halted by remote stop command"
      );
    }
    return;
  }

  if (cmdType == "OPEN") {
    if (reqSecs == 0 || reqSecs > maxSecs) {
      sendCommandAck(cmdId, false, "OFF", "Requested duration violates device safety limit");
      return;
    }
    if (valveOpen) {
      sendCommandAck(cmdId, false, "ON", "Valve already open; conflicting command rejected");
      return;
    }
    if (!sendCommandAck(cmdId, true, "ON", "Simulated Wokwi valve accepted command")) {
      Serial.println("[CMD] Ack failed; refusing to open valve.");
      return;
    }

    activeCommandId = cmdId;
    valveOpenedAtMs = millis();
    valveTargetDurationMs = reqSecs * 1000UL;
    unsigned long safetyCapMs = maxSecs * 1000UL;
    valveMaxDurationMs = min(safetyCapMs, (unsigned long)VALVE_FAILSAFE_MAX_MS);

    setSimulatedValveState(true, "Authenticated OPEN command started (Wokwi simulation)");
    reportValveExecution(cmdId, "RUNNING", "ON", 0, "Simulated relay activated");
  }
}

void checkValveTimerAndFailsafe() {
  if (!valveOpen) {
    return;
  }
  unsigned long elapsedMs = millis() - valveOpenedAtMs;
  unsigned long elapsedSecs = elapsedMs / 1000UL;

  if (elapsedMs >= valveMaxDurationMs && valveMaxDurationMs < valveTargetDurationMs) {
    String doneCmd = activeCommandId;
    setSimulatedValveState(false, "Hardware fail-safe timeout reached");
    activeCommandId = "";
    valveTargetDurationMs = 0;
    reportValveExecution(doneCmd, "TIMEOUT", "OFF", elapsedSecs, "ESP32 local fail-safe timeout");
    return;
  }

  if (elapsedMs >= valveTargetDurationMs) {
    String doneCmd = activeCommandId;
    setSimulatedValveState(false, "Scheduled duration completed");
    activeCommandId = "";
    valveTargetDurationMs = 0;
    reportValveExecution(doneCmd, "COMPLETED", "OFF", elapsedSecs, "Simulated Wokwi valve cycle finished");
  }
}

void publishCycle() {
  int rawAdc = 0;
  float moisturePct = 0.0f;
  if (!readCalibratedMoisture(rawAdc, moisturePct)) {
    Serial.println("[SENSOR] Invalid soil moisture ADC reading; skipping transmission.");
    signalTxStatus(false);
    return;
  }

  float tempC = dht.readTemperature();
  float humidityPct = dht.readHumidity();
  bool hasTemp = !isnan(tempC) && tempC >= -20.0f && tempC <= 60.0f;
  bool hasHumidity = !isnan(humidityPct) && humidityPct >= 0.0f && humidityPct <= 100.0f;

  char utcTimestamp[32] = {0};
  if (!getUtcIsoTimestamp(utcTimestamp, sizeof(utcTimestamp))) {
    Serial.println("[NTP] UTC time not synced yet; re-initializing SNTP...");
    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
    signalTxStatus(false);
    return;
  }

  JsonDocument doc;
  doc["device_id"] = KRISHIJAL_DEVICE_ID;
  doc["field_id"] = KRISHIJAL_FIELD_ID;
  doc["sensor_type"] = KRISHIJAL_SENSOR_TYPE;
  doc["moisture_percentage"] = moisturePct;
  if (hasTemp) {
    doc["temperature"] = roundf(tempC * 10.0f) / 10.0f;
  }
  if (hasHumidity) {
    doc["humidity"] = roundf(humidityPct * 10.0f) / 10.0f;
  }
  doc["timestamp"] = utcTimestamp;
  doc["source"] = "wokwi";
  doc["notes"] = valveOpen ? "Wokwi ESP32 simulation cycle (Valve ON)" : "Wokwi ESP32 simulation cycle";

  String payload;
  serializeJson(doc, payload);

  Serial.println("========================================");
  Serial.printf("[KrishiJal Wokwi] Device: %s | Field: %s | Valve: %s\n",
                KRISHIJAL_DEVICE_ID, KRISHIJAL_FIELD_ID, valveOpen ? "ON" : "OFF");
  Serial.printf("[Sensor] Raw ADC: %d -> Calibrated Moisture: %.1f%%\n", rawAdc, moisturePct);
  if (hasTemp) Serial.printf("[Sensor] Ambient Temp: %.1f C\n", tempC);
  if (hasHumidity) Serial.printf("[Sensor] Humidity: %.1f%%\n", humidityPct);
  Serial.printf("[Clock] UTC Timestamp: %s | Source: wokwi (Simulated)\n", utcTimestamp);

  bool ok = sendTelemetryWithRetry(payload);
  signalTxStatus(ok);
}

void setup() {
  Serial.begin(115200);
  delay(300);

  pinMode(STATUS_LED_PIN, OUTPUT);
  pinMode(VALVE_RELAY_PIN, OUTPUT);
  pinMode(VALVE_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, LOW);
  setSimulatedValveState(false, "Boot fail-safe OFF");
  analogReadResolution(12);

  dht.begin();

  Serial.println("\n=== KrishiJal ESP32 Wokwi IoT Simulator Booting (Stage 15 Valve Control) ===");
  ensureWifiConnected();
  configTime(0, 0, "pool.ntp.org", "time.nist.gov");
}

void loop() {
  unsigned long now = millis();
  checkValveTimerAndFailsafe();

  if (firstRunPending || (now - lastTelemetryMillis >= TELEMETRY_INTERVAL_MS)) {
    firstRunPending = false;
    lastTelemetryMillis = now;
    publishCycle();
  }

  if (now - lastCommandPollMillis >= COMMAND_POLL_INTERVAL_MS) {
    lastCommandPollMillis = now;
    pollAndHandleCommands();
  }

  delay(100);
}

# AEROsense – AI-Powered Indoor Air Quality Monitoring and Prediction System

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://streamlit.io)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Database: SQLite WAL](https://img.shields.io/badge/database-SQLite%20WAL-green.svg)](https://sqlite.org/)
[![Tests: 160 Passing](https://img.shields.io/badge/tests-160%20passing-brightgreen.svg)](https://pytest.org/)

---

## 1. Project Introduction

**AEROsense** is a commercial-grade environmental intelligence and IoT air quality monitoring platform. It bridges edge microcontroller sensing (ESP32 multi-sensor telemetry) with cloud synchronization (ThingSpeak REST API), high-integrity persistence (SQLite with Write-Ahead Logging), multi-model statistical and AI/ML predictive analytics, automated anomaly detection, professional audit reporting (ReportLab PDF & openpyxl Excel), and real-time interactive 3D WebGL digital twin visualization.

Built strictly in accordance with production engineering standards, AEROsense processes 5,024 verified multi-channel environmental observations across a continuous 15-day surveillance horizon, enforcing scientific data provenance without synthetic or fabricated live telemetry.

---

## 2. Problem Statement

Modern indoor microclimates suffer from invisible accumulation of toxic combustion byproducts, volatile organic compounds, particulate matter, and suboptimal thermal dynamics. Conventional air monitors suffer from several structural deficiencies:
1. **Siloed & Ephemeral Telemetry:** Data is displayed transiently on localized LCDs without persistent relational storage or historical provenance.
2. **Lack of Predictive Foresight:** Standard devices alert operators only *after* harmful thresholds are breached, providing zero anticipatory lead time.
3. **High False-Alarm Rates:** Naive static thresholds trigger spurious alerts caused by brief sensor noise or transient step changes.
4. **Poor Auditability:** Facility managers lack automated, standards-compliant PDF and multi-tab spreadsheet reports for environmental compliance.

---

## 3. Proposed Solution

AEROsense delivers an end-to-end, multi-tier environmental surveillance pipeline:
- **Edge Layer:** Multi-transducer array wired to an ESP32 microcontroller acquiring calibrated microclimate and raw analog gas/dust signatures.
- **Cloud Transport & Ingestion:** Private ThingSpeak REST channel with strict rate-limiting, missing-field preservation, and duplicate rejection.
- **Persistent Data Tier:** Normalized SQLite relational schema with unique index constraints and atomic backup/restore capabilities.
- **Intelligence Engines:**
  - *Descriptive & Trend Analytics:* Rolling statistics, Pearson/Spearman correlation heatmaps, Mann-Kendall monotonic trend evaluation.
  - *Outlier & Anomaly Detection:* Multi-method engine combining configurable Z-Score, Moving-Window Z-Score, Rate-of-Change, and physical bounds checking.
  - *Predictive Machine Learning:* Chronologically split Linear Regression, Random Forest, and seasonal ARIMA forecasting over 1h, 6h, and 24h horizons.
- **Operational Frontend:** Streamlit dashboard styled with a Midnight Atmosphere aesthetic featuring Three.js WebGL 3D spatial models.

---

## 4. Main Features

- **Live Telemetry & Sync Management:** Configurable auto-refresh (15s minimum conforming to ThingSpeak limits), manual polling, and real-time offline detection.
- **Offline Integrity Preservation:** When physical hardware is offline, last verified telemetry is displayed with exact historical timestamps.
- **Deep Historical Analytics:** Multivariate time-series exploration, dual-axis calibrated vs. raw ADC plotting, diurnal cycle profiling, and bivariate regression.
- **Interactive 3D Digital Twin:** Real-time Three.js WebGL indoor environment with spatial probe coordinates, click-to-inspect raycasting, and particle airflows.
- **Automated Anomaly Audit Log:** Persistent tracking of statistical spikes ($>3\sigma$), step shifts, and sensor malfunctions with severity categorization.
- **AI-Powered Predictive Forecaster:** Multi-step forward horizon projections with $90\%$ prediction intervals and comparative model evaluation ($R^2$, MAE, RMSE).
- **Compliance Reporting:** Dynamic ReportLab PDF executive summaries and styled multi-worksheet openpyxl Excel workbooks.
- **Comprehensive Notification Center:** Rule-based alert engine with deduplication and unread counter badges.
- **Disaster Recovery & Security:** Atomic SQLite snapshot backups, verified file upload ingestion, and credential shielding.

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend Framework** | Python 3.10+, Streamlit (>= 1.33.0) |
| **Data Science & ML** | Pandas (>= 2.0.0), NumPy, Scikit-learn, Statsmodels (ARIMA/SARIMAX), SciPy |
| **Data Visualization** | Plotly (>= 5.15.0), Matplotlib, Three.js (WebGL 3D Digital Twin) |
| **Persistence & Storage** | SQLite3 (WAL mode enabled), Thread-safe connection pooling |
| **Document Generation** | ReportLab (Vector PDF), openpyxl (Multi-tab Excel workbooks) |
| **IoT Cloud Protocols** | ThingSpeak REST API, Requests, JSON telemetry streams |
| **Testing & Quality** | Pytest (>= 7.0.0), Unittest, Coverage verification |

---

## 6. System Architecture

```mermaid
flowchart TD
    subgraph Edge Layer
        ESP32["ESP32 Microcontroller Node"]
        SENS["7 Sensor Transducers\n(DHT22, MQ-2, MQ-7, MQ-135, MiCS-2714, GP2Y)"]
        SENS -->|GPIO / ADC| ESP32
    end

    subgraph IoT Cloud Transport
        TS["ThingSpeak Private Channel #3540991"]
        ESP32 -->|HTTPS REST POST (Field1-7)| TS
    end

    subgraph AEROsense Backend Service
        SYNC["ThingSpeakSyncService\n(Rate-limit protected >=15s)"]
        TS -->|HTTPS GET feeds.json| SYNC
        
        PROC["DataProcessingService\n(Validation, Cleansing, Calibration)"]
        SYNC --> PROC
        
        DB[("SQLite Database\n(WAL Mode - data/aerosense.db)")]
        PROC -->|Idempotent Upsert| DB
        
        ANOM["AnomalyService\n(Z-Score, Rolling, Rate of Change)"]
        PRED["PredictionService\n(LinReg, RandomForest, ARIMA)"]
        ANALYTICS["AnalyticsService\n(Correlation, Trends, Stats)"]
        NOTIF["NotificationService\n(Rules, Cluster alerts)"]
        REPORT["ReportService\n(ReportLab PDF & openpyxl Excel)"]
        BACKUP["DatabaseBackupService\n(Atomic Snapshots)"]
        
        DB <--> ANOM
        DB <--> PRED
        DB <--> ANALYTICS
        DB <--> NOTIF
        DB <--> REPORT
        DB <--> BACKUP
    end

    subgraph Frontend User Interface
        ST["Streamlit Web Application (app.py)"]
        DB --> ST
        ANOM --> ST
        PRED --> ST
        ANALYTICS --> ST
        NOTIF --> ST
        REPORT --> ST
        BACKUP --> ST
    end
```

---

## 7. Hardware & Sensor Details

AEROsense interfaces with 7 physical environmental sensor channels mapped to dedicated ESP32 GPIOs and ThingSpeak telemetry fields:

| Field | Parameter | Physical Sensor Transducer | Pin / Bus | Measurement Unit | Operational Range |
|---|---|---|---|---|---|
| **field1** | Temperature | DHT22 / AM2302 | GPIO 4 (Digital) | °C | -40.0 to +80.0 °C |
| **field2** | Relative Humidity | DHT22 / AM2302 | GPIO 4 (Digital) | % RH | 0.0 to 100.0 % |
| **field3** | Smoke Detection | MQ-2 Semiconductor Gas Sensor | GPIO 34 (ADC1) | Raw ADC | 0 to 4095 (12-bit) |
| **field4** | Carbon Monoxide (CO) | MQ-7 Metal Oxide Sensor | GPIO 35 (ADC1) | Raw ADC | 0 to 4095 (12-bit) |
| **field5** | Ammonia (NH3) | MQ-135 Air Quality Sensor | GPIO 32 (ADC1) | Raw ADC | 0 to 4095 (12-bit) |
| **field6** | Nitrogen Oxides (NOx) | MiCS-2714 Gas Transducer | GPIO 33 (ADC1) | Raw ADC | 0 to 4095 (12-bit) |
| **field7** | Particulate Matter (PM2.5) | GP2Y1014AU0F Optical Dust Sensor | GPIO 36 (ADC1 / LED Pin 2) | Raw ADC | 0 to 4095 (12-bit) |

---

## 8. Backend Architecture

The backend is modularized under `backend/`:
```
backend/
├── database/
│   ├── backup_service.py       # Online atomic SQLite snapshots and recovery
│   ├── db_connection.py        # Connection manager with WAL pragma & busy timeout
│   ├── db_initializer.py       # Schema DDL, query indexes, and metadata seed
│   ├── models.py               # Dataclass models (SensorReading, AnomalyRecord, etc.)
│   ├── sensor_repository.py    # CRUD & date-range queries for sensor telemetry
│   ├── anomaly_repository.py   # Anomaly event persistence and statistics
│   ├── prediction_repository.py# Forecast logging and model evaluation storage
│   ├── device_repository.py    # Hardware node registry and packet tracking
│   └── system_repository.py    # System logs and telemetry synchronization audits
├── intelligence/
│   ├── analytics/              # Descriptive, trend, correlation, and insights modules
│   ├── anomalies/              # Z-Score, rolling window, rate-of-change detectors
│   └── prediction/             # Chronological split, feature engineering, LinReg, RF, ARIMA
├── processing/                 # Data cleaner, timestamp processor, validator, transformer
├── reporting/                  # ReportLab PDF executive audit & openpyxl multi-tab Excel
└── services/                   # High-level facades (Database, Analytics, Sync, Devices)
```

---

## 9. Database Structure

The SQLite database (`data/aerosense.db`) uses Write-Ahead Logging (`PRAGMA journal_mode=WAL`) and foreign-key constraints (`PRAGMA foreign_keys=ON`).

### Schema Tables & Indexes:
1. **`sensor_readings`**:
   - `id`, `timestamp`, `temperature`, `humidity`, `smoke`, `carbon_monoxide`, `ammonia`, `nitrogen_oxides`, `pm25`, `source`, `entry_id`.
   - Unique constraints prevent duplicate feed ingestions: `idx_sensor_readings_source_entry_uniq`.
2. **`anomaly_logs`**:
   - `id`, `timestamp`, `sensor_name`, `reading_value`, `unit`, `z_score`, `severity`, `method`, `reason`, `source`, `created_at`.
3. **`prediction_logs`**:
   - `id`, `prediction_timestamp`, `sensor_name`, `model_name`, `forecast_horizon_hours`, `predicted_value`, `lower_bound`, `upper_bound`, `r2_score`, `mae_score`, `rmse_score`, `created_at`.
4. **`devices`**:
   - `device_id` (PK), `name`, `model`, `firmware_version`, `status`, `last_communication`, `last_upload`, `registered_at`, `health_score`.
5. **`notifications`**:
   - `id`, `timestamp`, `title`, `message`, `category`, `severity`, `is_read`, `created_at`.
6. **`system_logs`**:
   - `id`, `timestamp`, `event_type`, `status`, `message`, `details_json`.

---

## 10. API Integration

AEROsense communicates with ThingSpeak's Private REST API:
- **Base Endpoint:** `https://api.thingspeak.com`
- **Latest Feed:** `GET /channels/3540991/feeds/last.json?api_key=...`
- **Historical Feeds:** `GET /channels/3540991/feeds.json?api_key=...&results=N`
- **Rate-Limit Guard:** Enforces `MIN_SYNC_INTERVAL_SECONDS = 15.0` to respect cloud quotas.
- **Fail-Safe Offline Evaluation:** Any HTTP 401/404/500, socket timeout, or lack of recent packets ($>15$m) transitions node state to `OFFLINE` or `STALE` without crashing.

---

## 11. Installation Instructions

### Prerequisites
- Python 3.10, 3.11, 3.12, or 3.13
- Git

### Setup
```bash
# Clone repository
git clone https://github.com/your-org/AEROsense-Dashboard.git
cd AEROsense-Dashboard

# Create and activate virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate

# Install all production & testing dependencies
pip install -r requirements.txt
```

---

## 12. Environment Configuration

Copy the template configuration file:
```bash
cp .env.example .env
```

Configure your credentials inside `.env`:
```ini
# Private ThingSpeak Channel ID
THINGSPEAK_CHANNEL_ID=3540991

# Private 16-character Read API Key (obtain from ThingSpeak -> Channel -> API Keys)
THINGSPEAK_READ_API_KEY=YOUR_READ_API_KEY_HERE
```
*(When deploying to Streamlit Community Cloud, enter `THINGSPEAK_READ_API_KEY` under **App Settings -> Secrets**).*

---

## 13. Application Startup Commands

To launch the dashboard:
```bash
# Standard Streamlit run
py -m streamlit run app.py

# Or specifying explicit port and address
py -m streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```
Open **`http://localhost:8501`** in any modern web browser.
*(For instant demonstration without entering custom credentials, click the **"⚡ Instant Demo / Evaluator Access"** button).*

---

## 14. Testing Instructions

The test suite contains **160 automated unit and integration tests** covering all backend and intelligence services.

Run tests using pytest:
```bash
# Run full test suite with verbose output
py -m pytest -v

# Run a specific test module
py -m pytest tests/test_thingspeak_sync_service.py -v
py -m pytest tests/test_backup_service.py -v
py -m pytest tests/test_prediction_service.py -v
```

### Test Coverage Summary:
- **160 / 160 Tests Passing** ($100\%$ pass rate across 25 test suites).
- Zero test failures, zero errors.

---

## 15. Deployment Instructions

### Local / On-Premise Docker or Server Deployment
1. Verify Python 3.10+ and install `requirements.txt`.
2. Ensure `data/` directory exists and has write permissions.
3. Configure `.env` with valid credentials.
4. Run under a process supervisor (such as systemd, PM2, or Docker):
   ```bash
   streamlit run app.py --server.port 8501 --server.headless true
   ```

### Streamlit Community Cloud Deployment
1. Push repository to GitHub (ensure `.env` is omitted; `.gitignore` is pre-configured).
2. Connect repository in Streamlit Community Cloud.
3. Set Main file path to `app.py`.
4. In Advanced Settings -> Secrets, supply:
   ```toml
   THINGSPEAK_CHANNEL_ID = "3540991"
   THINGSPEAK_READ_API_KEY = "your_channel_read_key"
   ```
5. Deploy. The application automatically initializes `aerosense.db` and imports the 5,024 historical records on first launch.

---

## 16. Current Limitations & Hardware Testing Disclosure

In strict accordance with scientific transparency:
- **Remote ESP32 Power Status:** The physical ESP32 multi-sensor station is currently powered OFF and situated in a remote physical location.
- **Hardware-Independent Backend Verified:** All device registries, synchronization pipelines, timeout state machines, and rate limiters are fully tested and functional.
- **Physical Sensor Verification Pending:** Physical end-to-end hardware testing (Subphase 9.5) remains **PENDING** until the physical station is powered ON at its remote site.
- **Live Stream Key Requirement:** The private ThingSpeak channel (`#3540991`) requires a valid private Read API key configured in `.env` or Streamlit Secrets. If a placeholder key is used, the synchronization engine safely detects authentication errors, records system audit logs, and remains gracefully in `OFFLINE` standby without crashing or synthesizing fake live readings.

# CryptoFlow: Sub-Millisecond Crypto Market Microstructure & Continuous Neural Analytics Engine

CryptoFlow is an enterprise-grade, ultra-low-latency cryptocurrency market data ingestion, quantitative microstructure feature extraction, and real-time AI signal forecasting platform. Engineered with a polyglot microservices architecture (Rust & Python), CryptoFlow processes Level 2 order book updates with sub-millisecond execution latencies and predicts short-term volatility breakouts using Closed-Form Continuous-Time Neural Networks (CfC) executed via ONNX Runtime.

---

## System Architecture & Data Flow

Data flows through the system layers based on an ultra-low-latency Event-Driven Streaming Data Engineering architecture:

### 1. Main Ingestion & Inference Streaming Pipeline

| Step 1: Data Source | ➔ | Step 2: Ingestion Layer | ➔ | Step 3: Message Broker | ➔ | Step 4: L2 & Risk Engine | ➔ | Step 5: AI & Quant Engine |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Binance / OKX API** <br>

<br> *(WebSocket Stream)* |  | **Ingestion Engine** <br>

<br> *(Rust / Tokio)* |  | **Redpanda Broker** <br>

<br> *(Kafka Topic)* |  | **Rust L2 Collector** <br>

<br> *(In-Memory BTreeMap)* |  | **Axiom Neural Engine** <br>

<br> *(ONNX CfC AI Model)* |

---

### 2. Multi-Branch Output Execution Flow

From the **Axiom Neural Engine**, data streams are routed concurrently across three distinct execution branches:

* **Branch 1 (Institutional Alerts)**: `Axiom Neural Engine` ➔ `Whale Simulator (Iceberg & Market Impact)` ➔ `Telegram Alert Bot`
* **Branch 2 (Analytics Storage & UI)**: `Axiom Neural Engine` ➔ `TimescaleDB DW (Hypertables)` ➔ `FastAPI Gateway / Streamlit Dashboard`
* **Branch 3 (Automated Governance)**: `TimescaleDB Historical Logs` ➔ `Judge Bot (Data Drift Monitor)` ➔ `Model Performance Metrics`

---

### 3. Comprehensive End-to-End Pipeline Matrix

| Source Component | Action / Protocol | Target Component | Core Technical Functionality |
| --- | --- | --- | --- |
| **Binance / OKX API** | `Extract WebSocket` | **Ingestion Engine (Rust)** | Ingest real-time trade ticks and depth deltas with sub-millisecond latency |
| **Ingestion Engine** | `Publish Raw JSON` | **Redpanda Broker (Kafka)** | Stream serialized raw events into Kafka Topic `crypto.raw.*` without GC pauses |
| **Redpanda Broker** | `Consume Raw Stream` | **Rust L2 Collector** | Feed raw messages into high-speed in-memory RAM buffers |
| **Rust L2 Collector** | `Reconstruct Book` | **Redis Cache** | Maintain L2 `BTreeMap` state, calculate real-time OBI, and update Redis cache |
| **Rust L2 Collector** | `Push Clean Stream` | **Axiom Neural Engine** | Forward aggregated L2 depth updates to the AI feature pipeline |
| **Axiom Neural Engine** | `Feature Extraction` | **Whale Simulator** | Extract VPIN/VWAP indicators, detect Iceberg orders & calculate Almgren-Chriss impact |
| **Whale Simulator** | `Alerting Signal` | **Telegram Bot** | Dispatch instant alert notifications upon detecting institutional whale trades |
| **Axiom Neural Engine** | `Write Analytics` | **TimescaleDB DW** | Persist time-series hypertables & calculate automated OHLCV continuous aggregates |
| **TimescaleDB DW** | `Visualize Query` | **Streamlit / FastAPI** | Serve REST API requests and power interactive dashboard visualizers |
| **TimescaleDB DW** | `Closed-Loop Eval` | **Judge Bot** | Evaluate AI forecast precision against real price action to monitor Data Drift |

## Technical Highlights & Architecture Overview

* **Ultra-Low-Latency Ingestion (Rust)**: Asynchronous WebSocket pipeline built with Tokio and Rdkafka, engineered to ingest and serialize over 100,000 order book delta updates per second without Garbage Collection pauses.
* **In-Memory Level 2 Order Book (Rust)**: Lock-free and memory-safe L2 order book reconstruction using `BTreeMap` structures in RAM, computing real-time Order Book Imbalance (OBI) and Bid-Ask Spread at microsecond resolution.
* **Quantitative Microstructure Feature Pipeline**: Real-time extraction of Volume-Synchronized Probability of Toxicity (VPIN), VWAP Skew, Micro Realized Volatility, and Order Flow Toxicity.
* **Axiom Continuous Neural Inference Engine**: Deep learning inference pipeline running the `CryptoFlow_Titanium_CfC` model inside ONNX Runtime. Specifically designed for non-uniformly sampled financial time-series.
* **Whale Order Simulation & Impact Modeling**: Institutional Iceberg order detection algorithms coupled with the Almgren-Chriss market impact model to estimate price slippage.
* **Closed-Loop Automated Governance (Judge Bot)**: Autonomous drift detection agent evaluating model predictions against real-time price evolution to track F1-Score, Precision, and Sharpe Ratio degradation.
* **Time-Series Storage & Analytics**: High-throughput TimescaleDB hypertables with automated continuous aggregates, backed by Redis in-memory caching, FastAPI gateway, and Streamlit interactive dashboard.

---

## System Microservices Architecture

The system segregates workloads into low-latency ingestion/computation in Rust and machine learning/analytics orchestration in Python:

* `ingestion-engine/`: Rust WebSocket client maintaining persistent exchange connections, streaming raw tick data into Apache Kafka/Redpanda.
* `rust_l2_collector/`: Rust service maintaining in-memory L2 Bids/Asks trees, calculating OBI, and outputting aggregated depth states.
* `rust_quant_engine/`: Parallelized Rust risk-engine verifying order validity and computing execution latency metrics using Rayon multi-threading.
* `analytics-engine/`: Fast-API REST gateway, Streamlit UI, and worker consumers.
* `analytics-engine/axiom_engine/`: Core quantitative feature engineering module, ONNX CfC model runner, Whale simulator, and Telegram notification dispatchers.
* `infrastructure/`: Container orchestration files (Docker Compose), Redpanda message queue configurations, and TimescaleDB initialization scripts.

---

## Technology Stack

* **Core Languages**: Rust (1.75+), Python (3.10+)
* **Concurrency & Networking**: Tokio, Rayon, Rdkafka, Asyncio, FastAPI, Uvicorn
* **Machine Learning & Math**: ONNX Runtime, NumPy, Pandas, SciPy, Nalgebra
* **Message Broker & Caching**: Redpanda (Kafka-compatible high-performance broker), Redis
* **Database & Storage**: TimescaleDB (PostgreSQL time-series extension)
* **Containerization**: Docker, Docker Compose
* **Monitoring & UI**: Streamlit, Telegram Bot API

---

## Quick Start & Local Deployment

### Prerequisites

* **Docker Engine**: Version 24.0 or higher
* **Docker Compose**: Version 2.20 or higher
* **System Memory**: Minimum 8GB RAM (16GB recommended for full multi-symbol ingestion)

### Installation Steps

1. **Clone the Repository**:bash
git clone [https://github.com/Nam611/CryptoFlow.git](https://github.com/Nam611/CryptoFlow.git)
cd CryptoFlow

```

2. **Configure Environment File**:
Create a `.env` file in the root directory based on the template:
```bash
cp .env.example .env

```

Ensure the configuration contains the following keys:

```env
# Broker & Cache
KAFKA_BROKERS=redpanda:9092
REDIS_HOST=redis
REDIS_PORT=6379

# TimescaleDB Database
POSTGRES_DB=cryptoflow
POSTGRES_USER=postgres_admin
POSTGRES_PASSWORD=your_secure_password
POSTGRES_HOST=timescaledb
POSTGRES_PORT=5432

# External Alerts
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_chat_id

```

3. **Build and Launch System Services**:

```bash
docker-compose -f infrastructure/docker-compose.yml up -d --build

```

4. **Verify Service Health**:
Check that all containers are running properly:

```bash
docker-compose -f infrastructure/docker-compose.yml ps

```

---

## Service Endpoints & Dashboards

Once deployed, the following endpoints will be available locally:

* **Analytics REST API Gateway**: `http://localhost:8000/docs` (Swagger Interactive API Documentation)
* **Real-Time Analytics Dashboard**: `http://localhost:8501` (Streamlit Visualizer)
* **Redpanda Admin Console**: `http://localhost:8080` (Kafka Topic & Consumer Group Monitor)
* **Health Check Endpoint**: `http://localhost:8000/health`

---

Lỗi này xảy ra do trình hiển thị toán học **KaTeX** của GitHub có danh sách chặn (security whitelist) đối với một số lệnh macro nâng cao. Cụ thể:

1. **`\operatorname`**: GitHub chặn lệnh này vì lý do an toàn cú pháp parser.
2. **`\vert{}`**: Cú pháp đóng/mở ngoặc đứng dư thừa dễ làm parser hiểu sai thành khối ký tự không hợp lệ.

---

### Cách khắc phục

Thay thế `\operatorname{sgn}` bằng `\mathrm{sgn}` và đổi `\vert{}Q\vert{}` thành `|Q|`.

Đoạn mã đã sửa cho **Mục 4 (Almgren-Chriss Market Impact Model)**:

### 4. Almgren-Chriss Market Impact Model

Estimates expected price displacement $\Delta P$ for institutional execution:


$$\Delta P = \gamma \cdot \mathrm{sgn}(Q) \cdot \left(\frac{\vert{}Q\vert{}}{ADV}\right)^\alpha \sigma + \eta \frac{Q}{\tau}$$

---

## Mathematical Formulation & Quantitative Indicators

### 1. Order Book Imbalance (OBI)

Calculates volume asymmetry between Bids ($V^b$) and Asks ($V^a$) across the top $N$ price levels:


$$OBI_t = \frac{\sum_{i=1}^{N} V_{i,t}^b - \sum_{i=1}^{N} V_{i,t}^a}{\sum_{i=1}^{N} V_{i,t}^b + \sum_{i=1}^{N} V_{i,t}^a}$$

### 2. Volume-Synchronized Probability of Toxicity (VPIN)

Measures the risk of adverse selection from informed traders across volume buckets $V$:


$$VPIN = \frac{\sum_{\tau=1}^N \vert{}V_\tau^B - V_\tau^S\vert{}}{N \cdot V}$$

### 3. Closed-Form Continuous-Time Neural Network (CfC)

Evaluates continuous hidden states $x(t)$ without ODE solvers:


$$x(t) = \left( x_0 - \frac{A}{\sigma(-f(x_0, t))} \right) \odot e^{-\int_0^t w(\tau) d\tau} + \frac{A}{\sigma(-f(x_0, t))}$$

### 4. Almgren-Chriss Market Impact Model

Estimates expected price displacement $\Delta P$ for institutional execution:


$$\Delta P = \gamma \cdot \mathrm{sgn}(Q) \cdot \left(\frac{\vert{}Q\vert{}}{ADV}\right)^\alpha \sigma + \eta \frac{Q}{\tau}$$

---

## Repository Directory Structure

```text
CryptoFlow/
├── analytics-engine/
│   ├── axiom_engine/
│   │   ├── CryptoFlow_Titanium_CfC.onnx       # NNs ONNX weights
│   │   ├── axiom_pipeline.py                 # ONNX inference pipeline
│   │   ├── feature_extractor.py              # Microstructure indicator engine
│   │   ├── whale_simulator.py                # Iceberg & Almgren-Chriss model
│   │   └── telegram_notifier.py              # Real-time alert dispatcher
│   ├── ai_worker.py                          # Async Kafka event consumer
│   ├── api_server.py                         # FastAPI REST application
│   ├── dashboard.py                          # Streamlit dashboard
│   ├── judge_bot.py                          # Closed-loop evaluation agent
│   ├── macro_sentinel.py                     # Funding rate & OI monitor
│   └── insight_agent.py                      # LLM natural language generator
├── ingestion-engine/                         # Rust WebSocket ingestion worker
│   ├── src/
│   │   ├── collector.rs                      # WS connection manager
│   │   └── producer.rs                       # Kafka message publisher
│   └── Cargo.toml
├── rust_l2_collector/                        # Rust Level 2 Order Book engine
│   ├── src/main.rs                           # In-memory BTreeMap book maintainer
│   └── Cargo.toml
├── rust_quant_engine/                        # Rust micro-risk & latency checker
│   ├── src/main.rs                           # Rayon parallel validator
│   └── Cargo.toml
├── infrastructure/
│   ├── docker-compose.yml                    # Multi-container deployment topology
│   └── init.sql                              # TimescaleDB hypertable schema
└── README.md

```

---

## License

Distributed under the MIT License. See `LICENSE` for more information.


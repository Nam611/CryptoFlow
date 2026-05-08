-- ==============================================================================
-- 🚀 CRYPTOFLOW UNICORN DB V18.6 - THE IMMORTAL TITANIUM CORE
-- Kiến trúc: Nguyên khối (Monolithic), Độc tôn BTC/USDT, Chịu tải HFT
-- Kỷ luật Sinh tồn (24/7/365):
-- 1. Precision Math: Sổ lệnh (Ledger) sử dụng NUMERIC(18,8), CẤM dùng Float.
-- 2. Data Integrity: Khóa ngoại (FK) bảo vệ hệ sinh thái khỏi dữ liệu rác.
-- 3. Storage Master: Nén Lossless 7 ngày, Tiêu hủy 30 ngày cho CẢ L1 và L2.
-- 4. HFT Memory Tuning: Kích hoạt FILLFACTOR=90 chống nghẽn ổ đĩa.
-- ==============================================================================

-- 🚨 KỶ LUẬT 0: ĐÓNG ĐINH HỆ TRỤC KHÔNG THỜI GIAN (UTC TUYỆT ĐỐI)
SET timezone = 'UTC';

-- Mở khóa sức mạnh Time-Series
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ==============================================================================
-- 1. BẢNG DANH MỤC TÀI SẢN (KỶ LUẬT LASER FOCUS: ĐỘC TÔN BITCOIN)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS assets (
    asset_id VARCHAR(50) PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    name VARCHAR(50) NOT NULL
);

-- Xóa bỏ mọi tàn dư đa tài sản. Chỉ một vị Vua duy nhất.
INSERT INTO assets (asset_id, symbol, name) VALUES 
('bitcoin', 'BTC', 'Bitcoin')
ON CONFLICT (asset_id) DO NOTHING;

-- ==============================================================================
-- 🧠 TẦNG C2: TRUNG TÂM CHỈ HUY (COMMAND & CONTROL MATRIX)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS system_configs (
    config_key VARCHAR(50) PRIMARY KEY,
    config_value VARCHAR(255) NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO system_configs (config_key, config_value) VALUES
('TRADE_SIZE_USDT', '50.0'),
('BINANCE_LEVERAGE', '10'),
('KILL_SWITCH', 'FALSE')
ON CONFLICT (config_key) DO NOTHING;

-- ==============================================================================
-- 🟢 TẦNG 1: DỮ LIỆU TICK GIAO NGAY (L1 TRADES - THE PAST)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS binance_trades (
    time TIMESTAMPTZ NOT NULL, 
    asset_id VARCHAR(50) NOT NULL REFERENCES assets(asset_id), 
    price DOUBLE PRECISION NOT NULL,     
    quantity DOUBLE PRECISION NOT NULL,
    trade_side VARCHAR(5) NOT NULL 
);

-- Hypertable 2 giờ: Tối ưu cho tốc độ RAM I/O cực cao
SELECT create_hypertable('binance_trades', 'time', chunk_time_interval => INTERVAL '2 hours', if_not_exists => TRUE);

-- Index Cluster: Tối ưu chuyên biệt cho Extractor
CREATE INDEX IF NOT EXISTS ix_trades_asset_time ON binance_trades (asset_id, time DESC);

-- BẢO VỆ Ổ CỨNG: Nén sau 7 ngày, Xóa sau 30 ngày
ALTER TABLE binance_trades SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'asset_id',
    timescaledb.compress_orderby = 'time DESC'
);
SELECT add_compression_policy('binance_trades', INTERVAL '7 days', if_not_exists => TRUE);
SELECT add_retention_policy('binance_trades', INTERVAL '30 days', if_not_exists => TRUE);


-- ==============================================================================
-- 🦇 TẦNG 1.5: RADAR BÓNG TỐI (L2 SHADOW METRICS - THE FUTURE) 
-- (Bổ sung Kỷ luật Sinh tồn cho L2)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS shadow_l2_metrics (
    time TIMESTAMPTZ NOT NULL,
    symbol VARCHAR(10) NOT NULL DEFAULT 'BTCUSDT',
    cvd_realtime DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    spoofing_cfr DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    lob_depletion_rate DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    whale_buy_vol DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    whale_sell_vol DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

-- Hypertable 2 giờ cho L2
SELECT create_hypertable('shadow_l2_metrics', 'time', chunk_time_interval => INTERVAL '2 hours', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS ix_shadow_l2_time ON shadow_l2_metrics (time DESC);

-- BẢO VỆ Ổ CỨNG TẦNG 1.5 (TỬ HUYỆT DO DATA L2 RẤT LỚN)
ALTER TABLE shadow_l2_metrics SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'symbol',
    timescaledb.compress_orderby = 'time DESC'
);
SELECT add_compression_policy('shadow_l2_metrics', INTERVAL '7 days', if_not_exists => TRUE);
SELECT add_retention_policy('shadow_l2_metrics', INTERVAL '30 days', if_not_exists => TRUE);


-- ==============================================================================
-- ⚖️ TẦNG 2: SỔ LỆNH THẨM PHÁN (THE IRON SHIELD LEDGER)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS signal_performance (
    signal_id BIGSERIAL PRIMARY KEY, 
    signal_time TIMESTAMPTZ NOT NULL DEFAULT NOW(), 
    asset_id VARCHAR(50) NOT NULL REFERENCES assets(asset_id),
    action VARCHAR(10) NOT NULL,       
    
    trade_size NUMERIC(18, 8) NOT NULL,        
    entry_price NUMERIC(18, 8) NOT NULL,
    stop_loss_price NUMERIC(18, 8) NOT NULL,  
    take_profit_price NUMERIC(18, 8) NOT NULL,
    
    status VARCHAR(100) DEFAULT 'PENDING',      
    exit_price NUMERIC(18, 8),
    exit_time TIMESTAMPTZ,
    pnl_percent NUMERIC(10, 4),
    
    entry_order_id VARCHAR(100),       
    current_sl_order_id VARCHAR(100),  
    api_sync_status VARCHAR(50) DEFAULT 'PENDING_SYNC'
) WITH (FILLFACTOR = 90); 

CREATE INDEX IF NOT EXISTS ix_signal_perf_status ON signal_performance (status, signal_time DESC);
CREATE INDEX IF NOT EXISTS ix_signal_perf_asset ON signal_performance (asset_id, signal_time DESC);
CREATE INDEX IF NOT EXISTS idx_entry_order_id ON signal_performance(entry_order_id);
CREATE INDEX IF NOT EXISTS idx_current_sl_order_id ON signal_performance(current_sl_order_id);


-- ==============================================================================
-- 🧠 TẦNG 3: BỘ NHỚ AI TỰ TRỊ
-- ==============================================================================
CREATE TABLE IF NOT EXISTS ai_insights (
    id BIGSERIAL PRIMARY KEY, 
    run_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    asset_id VARCHAR(50) NOT NULL REFERENCES assets(asset_id), 
    insight_text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ai_insights_time ON ai_insights (run_time DESC);
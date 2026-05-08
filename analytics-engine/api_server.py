import os
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Query, Depends, HTTPException, Security
from fastapi.security.api_key import APIKeyHeader
from fastapi.responses import ORJSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import asyncpg
from asyncpg.exceptions import UndefinedTableError
from dotenv import load_dotenv

# ⚡ TITANIUM FIX: Nạp Lõi Thực thi để thực hiện Quyền Lực Cưỡng Chế
from exchange_gateway import BinanceExecutionCore

# ==============================================================================
# 0. KỶ LUẬT LOGGING & MÔI TRƯỜNG
# ==============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s : %(message)s"
)
logger = logging.getLogger("CryptoFlow_Aegis")

load_dotenv()
RAW_DB_URL = os.getenv("DATABASE_URL")
if not RAW_DB_URL:
    logger.error("❌ [TỬ HUYỆT API] Thiếu DATABASE_URL!")
    raise RuntimeError("Khởi động thất bại do thiếu cấu hình DB.")

DB_URL = RAW_DB_URL.replace("postgresql://", "postgres://") 
db_pool = None
gateway = None # Lõi Cưỡng chế Vật lý

# ==============================================================================
# 🛡️ 1. LỚP GIÁP BẢO MẬT (API KEY AUTHENTICATION)
# ==============================================================================
API_KEY = os.getenv("C2_SECRET_KEY", "cryptoflow-titanium-2026-super-secret")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_api_key(api_key: str = Security(api_key_header)):
    if api_key != API_KEY:
        logger.warning(f"⚠️ [XÂM NHẬP] Bắt quả tang request thiếu API Key!")
        raise HTTPException(
            status_code=403, 
            detail="TỬ ĐỊA: Bị từ chối truy cập. Chìa khóa C2 không hợp lệ."
        )
    return api_key

# ==============================================================================
# 🛡️ 2. KHIÊN ÉP KIỂU PYDANTIC (CHỐNG DATA POISONING)
# ==============================================================================
class MarginUpdate(BaseModel):
    margin: float = Field(..., ge=10.0, description="Vốn USDT (Bắt buộc > 10$)")

class LeverageUpdate(BaseModel):
    leverage: int = Field(..., ge=1, le=125, description="Đòn bẩy (1x - 125x)")

class KillSwitchPayload(BaseModel):
    action: str = Field(..., pattern="^(ENGAGE|DISENGAGE)$", description="Hành động: ENGAGE (Đóng băng) / DISENGAGE (Mở khóa)")


# ==============================================================================
# 3. QUẢN LÝ VÒNG ĐỜI (LIFESPAN) - KHỞI TẠO BẢNG & SÚNG C2
# ==============================================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_pool, gateway
    try:
        # Khởi tạo súng cưỡng chế (Dùng Testnet theo chuẩn hệ thống hiện tại)
        gateway = BinanceExecutionCore(is_testnet=True)
        
        db_pool = await asyncpg.create_pool(
            DB_URL, 
            min_size=5,    
            max_size=20,   
            command_timeout=5.0, 
            max_inactive_connection_lifetime=300.0 
        )
        
        async with db_pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS system_configs (
                    config_key VARCHAR(50) PRIMARY KEY,
                    config_value VARCHAR(255) NOT NULL,
                    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
            """)
        
        logger.info("🚀 [AEGIS SERVER] Động cơ Asyncpg Titanium V18.6 đã mở khóa!")
        yield
    finally:
        if gateway:
            await gateway.close_gateway()
        if db_pool:
            await db_pool.close()
            logger.info("🛑 [AEGIS SERVER] Đã đóng van Database & Gateway, Memory an toàn.")

app = FastAPI(
    title="CryptoFlow Oracle & C2 Aegis", 
    version="V18.6 Titanium",
    lifespan=lifespan,
    default_response_class=ORJSONResponse 
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================================================================
# 📡 4. ĐỘNG CƠ TRUY VẤN TELEMETRY
# ==============================================================================

@app.get("/health")
async def health_check():
    if not db_pool:
        return {"status": "error", "version": "V18.6", "message": "Pool chưa khởi tạo"}
    try:
        async with db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "ok", "version": "V18.6", "message": "Aegis API Active"}
    except Exception as e:
        return {"status": "error", "version": "V18.6", "message": "Mất kết nối Database"}

@app.get("/api/v1/oracle/microstructure")
async def get_microstructure_telemetry(asset_id: str = Query("bitcoin")):
    if not db_pool: return {"status": "error", "data": {}}
    query = """
        WITH latest_mark AS (
            SELECT MAX(time) as last_tick FROM binance_trades WHERE asset_id = $1
        )
        SELECT 
            COALESCE(last(price, time), 0)::FLOAT AS current_price,
            COALESCE(
                (SUM(CASE WHEN trade_side = 'Buy' THEN quantity ELSE 0 END) - 
                 SUM(CASE WHEN trade_side = 'Sell' THEN quantity ELSE 0 END)) / 
                 NULLIF(SUM(quantity), 0), 0
            )::FLOAT AS order_flow_toxicity,
            COUNT(*)::FLOAT AS squeeze_intensity
        FROM binance_trades
        WHERE asset_id = $1 
          AND time >= (SELECT last_tick FROM latest_mark) - INTERVAL '60 seconds';
    """
    try:
        async with db_pool.acquire() as connection:
            record = await connection.fetchrow(query, asset_id)
        if not record or record['current_price'] == 0:
            return {"status": "empty", "data": {"current_price": 0.0, "order_flow_toxicity": 0.0, "squeeze_intensity": 0.0}}
        return {"status": "success", "data": dict(record)}
    except Exception as e:
        return {"status": "error", "message": str(e), "data": {}}

@app.get("/api/v1/oracle/positions")
async def get_active_positions():
    if not db_pool: return {"status": "error", "data": []}
    query = """
        SELECT signal_id, asset_id, action, entry_price::FLOAT, stop_loss_price::FLOAT, 
               trade_size::FLOAT, signal_time, entry_order_id, current_sl_order_id
        FROM signal_performance 
        WHERE status = 'PENDING' ORDER BY signal_time DESC;
    """
    try:
        async with db_pool.acquire() as connection:
            records = await connection.fetch(query)
        return {"status": "success", "active_orders": len(records), "data": [dict(r) for r in records]}
    except Exception as e:
        return {"status": "error", "message": str(e), "data": []}

# ==============================================================================
# ⚔️ 5. TRUNG TÂM CHỈ HUY (C2 - YÊU CẦU API KEY TUYỆT ĐỐI)
# ==============================================================================

@app.post("/api/v1/config/margin", tags=["C2 Control"])
async def update_trade_margin(payload: MarginUpdate, api_key: str = Depends(verify_api_key)):
    if not db_pool: raise HTTPException(status_code=500, detail="Database Offline")
    query = """
        INSERT INTO system_configs (config_key, config_value, updated_at) 
        VALUES ('TRADE_SIZE_USDT', $1, CURRENT_TIMESTAMP)
        ON CONFLICT (config_key) 
        DO UPDATE SET config_value = EXCLUDED.config_value, updated_at = CURRENT_TIMESTAMP
    """
    try:
        async with db_pool.acquire() as conn:
            await conn.execute(query, str(payload.margin))
        logger.info(f"🎯 [C2] Đã khóa mục tiêu Vốn: {payload.margin} USDT")
        return {"status": "success", "message": f"Đã khóa mục tiêu Vốn: {payload.margin} USDT"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi truy xuất DB: {e}")

@app.post("/api/v1/config/leverage", tags=["C2 Control"])
async def update_trade_leverage(payload: LeverageUpdate, api_key: str = Depends(verify_api_key)):
    if not db_pool: raise HTTPException(status_code=500, detail="Database Offline")
    query = """
        INSERT INTO system_configs (config_key, config_value, updated_at) 
        VALUES ('BINANCE_LEVERAGE', $1, CURRENT_TIMESTAMP)
        ON CONFLICT (config_key) 
        DO UPDATE SET config_value = EXCLUDED.config_value, updated_at = CURRENT_TIMESTAMP
    """
    try:
        async with db_pool.acquire() as conn:
            await conn.execute(query, str(payload.leverage))
        logger.info(f"🎯 [C2] Đã khóa mục tiêu Đòn bẩy: {payload.leverage}x")
        return {"status": "success", "message": f"Đã khóa mục tiêu Đòn bẩy: {payload.leverage}x"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi truy xuất DB: {e}")

@app.post("/api/v1/emergency/kill-switch", tags=["C2 Emergency"])
async def trigger_kill_switch(payload: KillSwitchPayload, api_key: str = Depends(verify_api_key)):
    """NÚT BẤM TỬ THẦN ĐÃ ĐƯỢC VÁ: Đồng bộ cả Kế toán lẫn Lực lượng Vũ trang"""
    if not db_pool: raise HTTPException(status_code=500, detail="Database Offline")
    
    # 1. Khóa Chặt Cấp Số Nhân (Ghi cùng lúc KILL_SWITCH và DEFCON_LEVEL)
    status_val = "TRUE" if payload.action == "ENGAGE" else "FALSE"
    defcon_val = "1" if payload.action == "ENGAGE" else "3"
    
    query = """
        INSERT INTO system_configs (config_key, config_value, updated_at) 
        VALUES ('KILL_SWITCH', $1, CURRENT_TIMESTAMP),
               ('DEFCON_LEVEL', $2, CURRENT_TIMESTAMP)
        ON CONFLICT (config_key) 
        DO UPDATE SET config_value = EXCLUDED.config_value, updated_at = CURRENT_TIMESTAMP
    """
    try:
        async with db_pool.acquire() as conn:
            await conn.execute(query, status_val, defcon_val)
        
        # 2. Cưỡng Chế Vật Lý (Xé nát sổ lệnh Binance trực tiếp)
        if payload.action == "ENGAGE" and gateway:
            try:
                # Bypass độ trễ DB, chém trực tiếp Limit/Stoploss trên sàn
                await gateway.cancel_all_open_orders(symbol="BTCUSDT")
                logger.warning("⚔️ [AEGIS HARD-KILL] Đã TÀN SÁT toàn bộ lệnh chờ trên Binance!")
            except Exception as e:
                logger.error(f"⚠️ [CẢNH BÁO MẠNG] Lỗi khi xé lệnh trên Binance: {e}")

        msg = "🛑 [HARD-KILL ENGAGED] DEFCON 1! ĐÃ RÚT PHÍCH CẮM HỆ THỐNG!" if payload.action == "ENGAGE" else "🟢 [DISENGAGED] AI ĐƯỢC PHÉP ĐI SĂN TRỞ LẠI!"
        logger.warning(msg)
        return {"status": "success", "message": msg}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi truy xuất DB: {e}")
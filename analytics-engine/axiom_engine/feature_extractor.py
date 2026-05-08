import os
import time
import json
import numpy as np
import pandas as pd 
import logging
import asyncpg
import asyncio
from dotenv import load_dotenv
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
load_dotenv()

class FeatureExtractorAsync:
    """
    ===================================================================
    ⚙️ THE AXIOM EXTRACTOR (V18.6 - PURE BITCOIN ASYNC GUARD)
    Kiến trúc sạch (Clean Architecture):
    1. Độc Tôn: Hard-code 'bitcoin' vào SQL để ép xung Query Planner.
    2. Tối ưu Hypertable: Loại bỏ Cross Join, ép TimescaleDB dùng Chunk Exclusion.
    3. Zero-Blocking I/O: Cách ly hoàn toàn Toán học Pandas ra luồng phụ.
    4. Trả về đúng 300 frames chuẩn 3D Tensor để nạp ONNX.
    ===================================================================
    """
    def __init__(self, seq_length: int = 300, feature_dim: int = 4):
        self.seq_length = seq_length
        self.feature_dim = feature_dim
        
        raw_url = os.getenv("DATABASE_URL")
        if not raw_url:
            raise ValueError("❌ [EXTRACTOR] DATABASE_URL trống!")
        self.db_url = raw_url.replace("postgres://", "postgresql://")
        self.pool = None

    async def initialize(self):
        """Khởi tạo Hồ bơi kết nối tốc độ cao"""
        if not self.pool:
            self.pool = await asyncpg.create_pool(
                self.db_url, min_size=2, max_size=10, command_timeout=5.0
            )

    async def close(self):
        if self.pool: await self.pool.close()

    def _process_dataframe_math(self, records: list) -> dict:
        """
        🚨 LÕI CÁCH LY (CPU-BOUND): Nơi chứa các phép toán Pandas/Numpy.
        Được thiết kế để chạy độc lập trên Thread phụ, không chặn Event Loop.
        """
        df = pd.DataFrame([dict(r) for r in records])
        
        if df.empty or df['current_price'].isnull().all():
            return None

        # Lấp lỗ hổng dữ liệu (Forward Fill / Backward Fill)
        df['current_price'] = df['current_price'].ffill().bfill()
        
        # 🧮 KỸ THUẬT ĐẶC TRƯNG TOÁN HỌC (Feature Engineering)
        vwap = df['total_dollar_volume'] / df['total_coin_volume'].replace(0, np.nan)
        df['topological_void_depth'] = ((df['current_price'] - vwap) / vwap) * 100
        df['topological_void_depth'] = df['topological_void_depth'].fillna(0)
        
        df['order_flow_toxicity'] = (df['buy_vol'] - df['sell_vol']) / df['total_coin_volume'].replace(0, np.nan)
        df['order_flow_toxicity'] = df['order_flow_toxicity'].fillna(0)

        # Trích xuất 4 Features thô
        features = df[['current_price', 'squeeze_intensity', 'topological_void_depth', 'order_flow_toxicity']].values
        
        # ✂️ KỶ LUẬT TENSOR: Ép đúng 300 dòng (Padding/Truncation)
        if len(features) > self.seq_length:
            features = features[-self.seq_length:]
        elif len(features) < self.seq_length:
            pad_size = self.seq_length - len(features)
            pad_matrix = np.tile(features[0], (pad_size, 1))
            features = np.vstack((pad_matrix, features))

        current_price_val = float(features[-1][0]) 

        # Đóng gói Tensor 3D (1, 300, 4)
        tensor_matrix = features.reshape(1, self.seq_length, self.feature_dim).astype(np.float32)
        
        return {
            "feature_matrix": tensor_matrix,
            "current_price": current_price_val
        }

    async def extract_realtime_matrix(self):
        """Hút dữ liệu tốc độ cao (Chỉ Bitcoin) mà không làm đóng băng Event Loop"""
        if not self.pool: await self.initialize()

        # 🚨 FIX SQL: Triệt tiêu Cross Join. Truy vấn thẳng vào binance_trades để tối ưu Index
        query = """
        WITH latest_mark AS (
            SELECT MAX(time) as last_tick FROM binance_trades WHERE asset_id = 'bitcoin'
        ),
        time_grid AS (
            SELECT generate_series(
                time_bucket('1 second', (SELECT last_tick FROM latest_mark)) - INTERVAL '299 seconds',
                time_bucket('1 second', (SELECT last_tick FROM latest_mark)),
                INTERVAL '1 second'
            ) AS bucket_time
        ),
        raw_ticks AS (
            SELECT 
                time_bucket('1 second', time) as bucket,
                last(price, time) as tick_close,
                COUNT(*) as squeeze_intensity,
                SUM(price * quantity) as total_dollar_volume,
                SUM(quantity) as total_coin_volume,
                SUM(CASE WHEN trade_side = 'Buy' THEN quantity ELSE 0 END) as buy_vol,
                SUM(CASE WHEN trade_side = 'Sell' THEN quantity ELSE 0 END) as sell_vol
            FROM binance_trades
            WHERE asset_id = 'bitcoin' 
              AND time >= (SELECT last_tick FROM latest_mark) - INTERVAL '300 seconds'
            GROUP BY bucket
        )
        SELECT 
            g.bucket_time, t.tick_close as current_price,
            COALESCE(t.squeeze_intensity, 0) as squeeze_intensity,
            COALESCE(t.total_dollar_volume, 0) as total_dollar_volume,
            COALESCE(t.total_coin_volume, 0) as total_coin_volume,
            COALESCE(t.buy_vol, 0) as buy_vol,
            COALESCE(t.sell_vol, 0) as sell_vol
        FROM time_grid g
        LEFT JOIN raw_ticks t ON g.bucket_time = t.bucket
        ORDER BY g.bucket_time ASC;
        """
        
        try:
            # Tác vụ I/O: Chạy trên Async Loop
            async with self.pool.acquire() as conn:
                records = await conn.fetch(query)
        except Exception as e:
            logging.error(f"❌ [EXTRACTOR LỖI DB]: {e}")
            return None

        if not records: return None

        # 🚀 TỐI ƯU HÓA ASYNC: Ném khối lượng công việc của Pandas sang Thread phụ
        result_payload = await asyncio.to_thread(self._process_dataframe_math, records)
        
        return result_payload
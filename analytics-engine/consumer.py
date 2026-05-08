import os
import json
import sys
import time
import asyncio
from datetime import datetime, timezone
from confluent_kafka import Consumer as KafkaConsumer, KafkaException
import asyncpg
from dotenv import load_dotenv

load_dotenv()
os.environ['PYTHONUNBUFFERED'] = '1'

# =====================================================================
# 🛡️ LÕI KẾT NỐI BỌC THÉP (ASYNC POOLING V18.6)
# =====================================================================
class AsyncDatabasePool:
    def __init__(self):
        url = os.environ.get("DATABASE_URL")
        if not url:
            print("❌ [TỬ HUYỆT]: DATABASE_URL không tồn tại!", flush=True)
            sys.exit(1)
        self.url = url.replace("postgres://", "postgresql://")
        self.pool = None
        self.valid_assets = set()

    async def initialize(self):
        try:
            # Khởi tạo Pool siêu tốc
            self.pool = await asyncpg.create_pool(
                self.url,
                min_size=2,
                max_size=10,
                command_timeout=5.0
            )
            # Nạp Hộ tịch Token lên RAM
            async with self.pool.acquire() as conn:
                records = await conn.fetch("SELECT asset_id FROM assets")
                self.valid_assets = {record['asset_id'] for record in records}
            
            print(f"🗄️ [DB POOL] Đã nạp {len(self.valid_assets)} Hộ tịch Token vào Lõi RAM (Asyncpg)!", flush=True)
        except Exception as e:
            print(f"❌ [CRITICAL] Khởi tạo Hồ bơi DB thất bại: {e}", flush=True)
            sys.exit(1)

    async def close(self):
        if self.pool:
            await self.pool.close()

# =====================================================================
# ⚙️ HỆ THỐNG XẢ ĐẬP CƯỠNG CHẾ (POSTGRESQL COPY PROTOCOL)
# =====================================================================
async def flush_to_db(db: AsyncDatabasePool, consumer: KafkaConsumer, batch_spot: list):
    if not batch_spot: return
        
    try:
        async with db.pool.acquire() as conn:
            # 🚀 VŨ KHÍ TỐI THƯỢNG: COPY PROTOCOL (NHANH GẤP 10 LẦN INSERT)
            await conn.copy_records_to_table(
                'binance_trades',
                records=batch_spot,
                columns=['time', 'asset_id', 'price', 'quantity', 'trade_side']
            )
            
        # 🚨 KỶ LUẬT ZERO-BLOCKING: Commit bất đồng bộ (Fire-and-forget), không chờ broker phản hồi!
        consumer.commit(asynchronous=True)
        batch_spot.clear()
        
    except Exception as e:
        print(f"\n❌ [DB CRITICAL CRASH] Sập mảng lưu trữ: {e}", flush=True)
        print("🚨 KÍCH HOẠT QUY TRÌNH TỰ SÁT (FAIL-FAST) ĐỂ BẢO TOÀN DỮ LIỆU. DOCKER SẼ RESTART!", flush=True)
        sys.exit(1)

# =====================================================================
# 🚀 VÒNG LẶP LÕI (ASYNC MATRIX HARVESTER V18.6)
# =====================================================================
async def consume_loop():
    db = AsyncDatabasePool()
    await db.initialize()
    valid_assets = db.valid_assets

    conf = {
        'bootstrap.servers': os.environ.get('KAFKA_BROKER', 'redpanda:29092'),
        'group.id': 'cryptoflow_v18_harvester', 
        'auto.offset.reset': 'latest',
        'enable.auto.commit': False,
        'session.timeout.ms': 10000 
    }
    
    try:
        consumer = KafkaConsumer(conf)
    except KafkaException as e:
        print(f"❌ [KAFKA CRITICAL] Không thể kết nối Broker: {e}", flush=True)
        sys.exit(1)

    topic_name = os.environ.get('KAFKA_TOPIC', 'binance_trades') 
    consumer.subscribe([topic_name])
    print(f"🎧 [KAFKA] Đã cắm ống nghe vào SIÊU ĐƯỜNG ỐNG: [{topic_name}]", flush=True)

    batch_spot = []
    last_flush = time.time()
    BATCH_SIZE_LIMIT = 2000  # Nâng hạn mức lên 2000 nhờ tốc độ của COPY Protocol
    TIME_FLUSH_LIMIT = 0.5   # 500ms

    try:
        while True:
            # 🚨 KỶ LUẬT KIẾN TRÚC: Chọc trực tiếp vào Buffer lõi C, không block, không tạo Thread rác
            msg = consumer.poll(0)
            
            if msg is None:
                # Nhường lại Event Loop cho hệ thống hô hấp, tránh treo 100% CPU
                await asyncio.sleep(0.001)
                
                # Vẫn phải kiểm tra timeout flush ngay cả khi không có data mới
                if batch_spot and (time.time() - last_flush > TIME_FLUSH_LIMIT):
                    await flush_to_db(db, consumer, batch_spot)
                    last_flush = time.time()
                continue

            if msg.error():
                print(f"⚠️ [KAFKA CẢNH BÁO] {msg.error()}", flush=True)
                continue

            try:
                data = json.loads(msg.value().decode('utf-8'))
                if data.get('event_type') == 'liquidation': continue
                    
                asset = data.get('asset_id')
                ts = data.get('timestamp')

                # 🛡️ LÁ CHẮN TỬ HUYỆT RAM
                if not asset or not ts or asset not in valid_assets: 
                    continue

                if 'price' in data and 'quantity' in data:
                    raw_side = data.get('trade_side', 'Buy').lower().capitalize()
                    dt = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc)
                    
                    batch_spot.append((
                        dt, 
                        str(asset), 
                        float(data['price']), 
                        float(data['quantity']), 
                        raw_side
                    ))
            except Exception:
                continue # Bypass rác

            # Xả đập theo khối lượng
            if len(batch_spot) >= BATCH_SIZE_LIMIT:
                await flush_to_db(db, consumer, batch_spot)
                last_flush = time.time()

    except KeyboardInterrupt:
        print("\n🛑 Nhận tín hiệu ngừng (SIGINT). Tiến hành đóng băng hệ thống...", flush=True)
    finally:
        if batch_spot:
            print(f"💾 Đang lưu nốt {len(batch_spot)} ticks cuối cùng vào Database...", flush=True)
            await flush_to_db(db, consumer, batch_spot)
            
        consumer.close()    
        await db.close()
        print("✅ Đã dọn dẹp mặt trận hoàn tất. Tạm biệt!", flush=True)

def main():
    print("=" * 70, flush=True)
    print("🚀 [CryptoFlow] KHỞI ĐỘNG CONSUMER V18.6 (TITANIUM HARVESTER)", flush=True)
    print("⚡ Cốt lõi: Asyncpg COPY Protocol | Zero-Threading I/O", flush=True)
    print("=" * 70, flush=True)
    
    # Kích hoạt Ma trận Bất đồng bộ
    asyncio.run(consume_loop())

if __name__ == "__main__":
    main()
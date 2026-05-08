import os
import random
import requests
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

class WhaleSimulator:
    """
    ===================================================================
    🐋 THE MEGALODON SIMULATOR (V15.0 - BITCOIN ONLY EDITION)
    Hầm Gió Khí Động Học: Giả lập Cá mập xả hàng để Test AI Oracle.
    TUYỆT ĐỐI KHÔNG CHẠY TRONG MÔI TRƯỜNG LIVE PRODUCTION!
    ===================================================================
    """
    def __init__(self):
        raw_url = os.getenv("DATABASE_URL", "postgresql://admin:password@localhost:5432/cryptoflow")
        self.engine = create_engine(raw_url.replace("postgres://", "postgresql://"))
        print("🚀 [CRASH TEST] Hầm Gió Giả Lập đã sẵn sàng...", flush=True)

    def get_live_btc_price(self) -> float:
        """Lấy giá BTC Real-time làm điểm bắt đầu xả hàng"""
        try:
            res = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=3)
            return float(res.json()['price'])
        except Exception:
            return 80000.0 # Giá giả định nếu rớt mạng

    def trigger_bitcoin_flash_crash(self, event_count: int = 50):
        """Bơm một chuỗi lệnh xả khốc liệt tạo Squeeze và OFT âm cực đại"""
        base_price = self.get_live_btc_price()
        print(f"🎯 [TARGET LOCK] BITCOIN - Giá khởi điểm: {base_price:.2f}$")
        print(f"🔥 [ATTACK] Xé toạc sổ lệnh với {event_count} lệnh BÁN THÁO liên hoàn...")
        
        now = datetime.now(timezone.utc)
        current_price = base_price
        
        with self.engine.begin() as conn:
            for i in range(event_count):
                # Mỗi lệnh cách nhau 0.1 giây (Mô phỏng HFT xả hàng)
                event_time = now - timedelta(seconds=(event_count - i) * 0.1)
                
                # Trượt giá từ 10$ đến 50$ mỗi tick
                price_gap = random.uniform(10.0, 50.0) 
                current_price -= price_gap
                
                # Khối lượng khổng lồ: 5 BTC đến 20 BTC mỗi lệnh
                fake_qty = round(random.uniform(5.0, 20.0), 2)
                
                params = {
                    "t": event_time, 
                    "asset": "bitcoin", 
                    "p": round(current_price, 2),
                    "qty": fake_qty
                }
                
                # 1. TẠO THANH LÝ TRẢ MÁU (Tăng Squeeze Intensity)
                query_liq = text("""
                    INSERT INTO binance_liquidations (time, asset_id, side, price, quantity)
                    VALUES (:t, :asset, 'SELL', :p, :qty)
                """)
                conn.execute(query_liq, params)
                
                # 2. TẠO TRADE BÁN CHỦ ĐỘNG (Tạo OFT cực độ)
                # Chú ý: Ở đây ta ép trade_side='Sell' (như định dạng chuẩn) để đẩy OFT xuống âm
                query_trade = text("""
                    INSERT INTO binance_trades (time, asset_id, price, quantity, trade_side)
                    VALUES (:t, :asset, :p, :qty, 'Sell')
                """)
                try:
                    conn.execute(query_trade, params)
                except Exception:
                    # Tương thích ngược nếu DB chưa có cột trade_side
                    query_trade_fallback = text("""
                        INSERT INTO binance_trades (time, asset_id, price, quantity)
                        VALUES (:t, :asset, :p, :qty)
                    """)
                    conn.execute(query_trade_fallback, params)
        
        print(f"✅ [SUCCESS] BITCOIN ĐÃ SẬP! Rơi tự do từ {base_price:.2f}$ xuống {current_price:.2f}$!")
        print(f"👉 Bây giờ hãy chạy 'python axiom_pipeline.py' để xem Oracle phản ứng thế nào!\n")

if __name__ == "__main__":
    print("="*60)
    print("🚨 KÍCH HOẠT SỰ KIỆN THIÊN NGA ĐEN (CHỈ DÀNH CHO TEST)")
    print("="*60)
    
    sim = WhaleSimulator()
    # Kích hoạt 50 lệnh xả tháo chạy cực mạnh
    sim.trigger_bitcoin_flash_crash(event_count=50)
import os
import pandas as pd
import asyncio
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

class DatabaseMRI:
    """
    ===================================================================
    🩺 THE MRI SCANNER (V18.5 - TITANIUM ECOSYSTEM AUDIT)
    Cập nhật Tầng 5: Tích hợp giám sát Trạm Chỉ Huy C2 (Command Center).
    ===================================================================
    """
    def __init__(self):
        raw_url = os.getenv("DATABASE_URL", "postgresql://admin:password@localhost:5432/cryptoflow")
        self.engine = create_engine(
            raw_url.replace("postgres://", "postgresql://"),
            connect_args={"connect_timeout": 3}
        )

    def run_full_scan(self):
        print("=" * 70)
        print("🩺 [MRI SCANNER] KIỂM TOÁN TỔNG THỂ HỆ SINH THÁI V18.5 TITANIUM")
        print("=" * 70)

        try:
            with self.engine.connect() as conn:
                # -------------------------------------------------------
                # 1️⃣ ĐO NHỊP TIM DỮ LIỆU (RUST L2 COLLECTOR LATENCY)
                # -------------------------------------------------------
                print("\n1️⃣ ĐO NHỊP TIM DỮ LIỆU (Tốc độ Cập nhật của Tầng Hút):")
                query_lag = text("""
                    SELECT 
                        MAX(time) as last_tick,
                        EXTRACT(EPOCH FROM (NOW() AT TIME ZONE 'UTC' - MAX(time))) as lag_seconds
                    FROM binance_trades;
                """)
                lag_result = conn.execute(query_lag).fetchone()
                
                if lag_result and lag_result[0]:
                    last_tick = lag_result[0]
                    lag_sec = float(lag_result[1])
                    status = "✅ [TUYỆT HẢO]" if lag_sec < 2.0 else "⚠️ [TRỄ NHỊP]" if lag_sec < 10.0 else "❌ [CHẾT LÂM SÀNG]"
                    print(f" ├─ Tick cuối cùng được ghi: {last_tick}")
                    print(f" └─ Độ trễ so với Hiện tại : {lag_sec:.2f} giây -> {status}")
                else:
                    print(" ❌ [CHÍ MẠNG] CHƯA CÓ GIỌT MÁU NÀO TRONG DATABASE!")
                    return

                # -------------------------------------------------------
                # 2️⃣ KIỂM TRA MẬT ĐỘ GIAO DỊCH (ANCHORED SQUEEZE INTENSITY)
                # -------------------------------------------------------
                print("\n2️⃣ KIỂM TRA ÁP LỰC DÒNG TIỀN (5 Phút hoạt động cuối cùng):")
                query_spot = text("""
                    WITH latest_mark AS (
                        SELECT MAX(time) as anchor_time FROM binance_trades
                    )
                    SELECT 
                        trade_side as "Hành Động", 
                        COUNT(*) as "Số Lượng Tick (Squeeze)", 
                        SUM(quantity * price) as "Tổng Khối Lượng ($)"
                    FROM binance_trades, latest_mark
                    WHERE time >= latest_mark.anchor_time - INTERVAL '5 minutes'
                    GROUP BY trade_side;
                """)
                df_spot = pd.read_sql(query_spot, conn)
                
                if df_spot.empty:
                    print(" ❌ MẤT MÁU! Không có giao dịch Spot nào được ghi nhận.")
                else:
                    df_spot['Tổng Khối Lượng ($)'] = df_spot['Tổng Khối Lượng ($)'].apply(lambda x: f"${x:,.2f}")
                    print(df_spot.to_string(index=False))

                # -------------------------------------------------------
                # 3️⃣ KIỂM TRA SỔ TAY THẨM PHÁN (STRICT FINANCIAL MATH)
                # -------------------------------------------------------
                print("\n3️⃣ KIỂM TRA HIỆU SUẤT THE IRON SHIELD (signal_performance):")
                query_perf = text("""
                    SELECT 
                        status as "Trạng Thái Báo Cáo", 
                        COUNT(*) as "Số Lệnh", 
                        SUM((pnl_percent / 100.0) * trade_size) as "Tổng Lợi Nhuận ($)"
                    FROM signal_performance
                    WHERE status != 'PENDING'
                    GROUP BY status;
                """)
                df_perf = pd.read_sql(query_perf, conn)
                
                if df_perf.empty:
                    print(" 💤 Thẩm phán chưa đóng/chốt lệnh nào.")
                else:
                    df_perf['Tổng Lợi Nhuận ($)'] = df_perf['Tổng Lợi Nhuận ($)'].apply(lambda x: f"{x:+.2f} USD")
                    print(df_perf.to_string(index=False))

                # -------------------------------------------------------
                # 🚨 4️⃣ KIỂM TOÁN TÍNH ĐỒNG BỘ API (V18.5 BINANCE DELEGATION)
                # -------------------------------------------------------
                print("\n4️⃣ KIỂM TOÁN LÕI THỰC THI (API BINANCE SYNC):")
                query_api = text("""
                    SELECT 
                        COUNT(*) as total_pending,
                        COUNT(entry_order_id) as synced_entry,
                        COUNT(current_sl_order_id) as synced_sl
                    FROM signal_performance 
                    WHERE status = 'PENDING';
                """)
                api_res = conn.execute(query_api).fetchone()
                
                if api_res:
                    total_pending = api_res[0]
                    synced_entry = api_res[1]
                    synced_sl = api_res[2]
                    
                    if total_pending == 0:
                        print(" 💤 Không có vị thế nào đang mở trên sàn.")
                    else:
                        print(f" ├─ Tổng lệnh đang gồng (DB)    : {total_pending} lệnh")
                        print(f" ├─ Đã xác nhận Entry (Binance) : {synced_entry}/{total_pending}")
                        print(f" └─ Đã kích hoạt Khiên (Binance) : {synced_sl}/{total_pending}")
                        
                        if synced_entry < total_pending or synced_sl < total_pending:
                            print(" ❌ [BÁO ĐỘNG ĐỎ] PHÁT HIỆN LỆNH ẢO: Có lệnh trong DB nhưng không có ID từ sàn Binance!")
                        else:
                            print(" ✅ [BỌC THÉP TỐI ĐA] 100% Lệnh đang gồng đều được neo chặt bằng API Binance.")

                # -------------------------------------------------------
                # 🛡️ 5️⃣ KIỂM TRA TRẠM CHỈ HUY C2 (V18.5 COMMAND CENTER)
                # -------------------------------------------------------
                print("\n5️⃣ KIỂM TOÁN TRẠM CHỈ HUY C2 (SYSTEM CONFIGS):")
                query_c2 = text("SELECT config_key as \"Cấu Hình\", config_value as \"Giá Trị Hiện Tại\", updated_at as \"Lần Cập Nhật Cuối\" FROM system_configs;")
                try:
                    df_c2 = pd.read_sql(query_c2, conn)
                    if df_c2.empty:
                        print(" ⚠️ Chưa có cấu hình C2 nào được ghi nhận. Hệ thống đang dùng thông số mặc định.")
                    else:
                        print(df_c2.to_string(index=False))
                except Exception as e:
                    print(f" ⚠️ [C2 LỖI] Bảng system_configs chưa được khởi tạo: {e}")

        except Exception as e:
            print(f"\n❌ [CRITICAL ERROR] Hệ thống MRI bị từ chối truy cập: {e}")
            print("👉 Vui lòng kiểm tra lại Docker Container của TimescaleDB!")
        finally:
            self.engine.dispose()

if __name__ == "__main__":
    mri_scanner = DatabaseMRI()
    mri_scanner.run_full_scan()
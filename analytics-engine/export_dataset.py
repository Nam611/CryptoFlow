import os
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from datetime import datetime

# 1. CẤU HÌNH MÔI TRƯỜNG KỶ LUẬT
load_dotenv()
raw_url = os.environ.get("DATABASE_URL", "postgresql://admin:supersecretpassword@localhost:5432/cryptoflow")
engine = create_engine(raw_url.replace("postgres://", "postgresql://"))

current_time = datetime.now().strftime("%Y%m%d_%H%M")

def export_qtof_dataset():
    print("🚀 [CRYPTOFLOW V15.2] Khởi động động cơ trích xuất dữ liệu LNN...")
    
    try:
        # ==========================================
        # BƯỚC 1: TRÍCH XUẤT ĐÁP ÁN (TẬP Y - LABELS)
        # ==========================================
        print("⚖️ Đang mở Sổ Sinh Tử của Vị Thẩm Phán...")
        query_y = text("""
            SELECT 
                signal_id, asset_id, action, entry_price, 
                status, pnl_percent, signal_time, exit_time
            FROM signal_performance
            WHERE status LIKE 'WIN%' OR status LIKE 'LOSS%'
            ORDER BY signal_time ASC
        """)
        df_y = pd.read_sql(query_y, engine)
        file_y = f"LNN_Labels_Y_{current_time}.csv"
        df_y.to_csv(file_y, index=False)
        print(f"✅ Đã xuất {len(df_y)} nhãn WIN/LOSS tuyệt đối -> {file_y}")

        # ==========================================
        # BƯỚC 2: TRÍCH XUẤT VI MÔ (TẬP X - FEATURES)
        # Nén 4.3 triệu tick thành các nến 1-GIÂY cho LNN
        # ==========================================
        print("⏳ Đang nén 4.3 triệu Tick Data thành chuỗi thời gian 1-Giây (Micro-structure)...")
        query_x = text("""
            SELECT 
                time_bucket('1 second', time) AS bucket_time,
                asset_id,
                FIRST_VALUE(price) OVER w AS open_price,
                MAX(price) OVER w AS high_price,
                MIN(price) OVER w AS low_price,
                LAST_VALUE(price) OVER w AS close_price,
                SUM(quantity) OVER w AS volume,
                COUNT(*) OVER w AS trade_count
            FROM binance_trades
            WINDOW w AS (PARTITION BY asset_id, time_bucket('1 second', time))
            ORDER BY bucket_time ASC
        """)
        
        # Vì dữ liệu rất lớn, chúng ta dùng chunksize để không làm nổ RAM máy tính
        chunks = pd.read_sql(query_x, engine, chunksize=100000)
        file_x = f"LNN_Features_X_{current_time}.csv"
        
        # Ghi nối tiếp vào file CSV
        first_chunk = True
        total_rows = 0
        for chunk in chunks:
            # Drop duplicates do Window Function tạo ra nhiều dòng trùng trong 1 giây
            chunk = chunk.drop_duplicates(subset=['bucket_time', 'asset_id'])
            chunk.to_csv(file_x, mode='w' if first_chunk else 'a', header=first_chunk, index=False)
            first_chunk = False
            total_rows += len(chunk)

        file_size_mb = os.path.getsize(file_x) / (1024 * 1024)
        print(f"✅ Đã xuất {total_rows:,} dòng dữ liệu 1-Giây -> {file_x} ({file_size_mb:.2f} MB)")
        
        # ==========================================
        print("🎉 KIỆT TÁC HOÀN THÀNH!")
        print("🔥 Hãy cầm 2 file CSV này ném lên Kaggle. Hệ sinh thái QTOF đã sẵn sàng tiến hóa!")

    except Exception as e:
        print(f"❌ [LỖI NGHIÊM TRỌNG]: {e}")

if __name__ == "__main__":
    export_qtof_dataset()
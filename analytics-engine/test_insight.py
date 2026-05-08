import pandas as pd
from insight_agent import generate_market_insight

print("🧪 [TEST SCRIPT] Đang nặn ra một con Cá Voi giả lập...")

# 1. Tạo dữ liệu giả lập: Cá voi đang xả hàng Bitcoin bí mật
mock_data = {
    'asset_id': ['bitcoin', 'ethereum'],
    'cluster_id': [1, 2],  # Khác -1 để báo hiệu đây là hành vi dị thường
    'volume_delta': [2500000, 1200000],  # Lực xả cực mạnh (Delta dương)
    'buy_pressure_pct': [0.15, 0.20],    # Lực mua yếu ớt
    'price_spread_pct': [0.1, 0.2],      # Giá hầu như không đổi (Giữ giá để xả)
    'open_interest': [50000000, 20000000],
    'squeeze_fuel': [0.2, 0.3]
}

# Biến nó thành DataFrame (Định dạng máu của hệ thống)
df_mock = pd.DataFrame(mock_data)

print("🚀 [TEST SCRIPT] Bơm máu vào Thùy Trán Insight Agent...")

# 2. Ép Bộ não phải chạy và sinh báo cáo
generate_market_insight(df_mock)

print("✅ [TEST SCRIPT] Đã rút chìa khóa. Hoàn tất kiểm tra!")
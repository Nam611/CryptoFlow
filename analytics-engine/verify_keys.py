import os
import time
import hmac
import hashlib
from urllib.parse import urlencode
import requests
from dotenv import load_dotenv

# 1. Đọc trực tiếp từ file .env hiện tại
load_dotenv()

API_KEY = os.getenv("BINANCE_TESTNET_API_KEY", "").strip()
SECRET_KEY = os.getenv("BINANCE_TESTNET_SECRET_KEY", "").strip()

if not API_KEY or not SECRET_KEY:
    print("❌ [TỬ HUYỆT] Chưa tìm thấy API Key hoặc Secret Key trong file .env!")
    print("👉 Hãy kiểm tra lại file .env của bạn.")
    exit(1)

BASE_URL = "https://testnet.binancefuture.com"
ENDPOINT = "/fapi/v2/balance"

def verify_binance_keys():
    print("=" * 60)
    print("🔍 [MICRO-PROBE] KIỂM TOÁN VŨ KHÍ BINANCE TESTNET")
    print("=" * 60)
    print(f"🔑 API Key đang test: {API_KEY[:8]}...{API_KEY[-4:]}")
    
    # Băm mã hóa chuẩn chữ ký Phố Wall
    params = {"timestamp": int(time.time() * 1000)}
    query_string = urlencode(params)
    signature = hmac.new(
        SECRET_KEY.encode('utf-8'),
        query_string.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()

    params['signature'] = signature
    headers = {'X-MBX-APIKEY': API_KEY}

    try:
        # Bắn request tốc độ cao
        response = requests.get(f"{BASE_URL}{ENDPOINT}", headers=headers, params=params, timeout=5)
        
        if response.status_code == 200:
            balances = response.json()
            usdt_balance = next((b for b in balances if b['asset'] == 'USDT'), None)
            
            print("\n✅ [THÀNH CÔNG] KHÓA BẢO MẬT HỢP LỆ 100%!")
            print("🚀 Cổng kết nối với Máy chủ Binance Futures đã thông suốt.")
            
            if usdt_balance:
                print(f"💰 Số dư USDT hiện tại: {float(usdt_balance['balance']):,.2f} USDT")
                if float(usdt_balance['balance']) < 100:
                    print("⚠️ [CẢNH BÁO] Số dư của bạn hơi thấp để test hệ thống HFT. Hãy nạp thêm tiền ảo trên Binance Testnet!")
        
        elif response.status_code == 401:
            print("\n❌ [TỬ HUYỆT 401] SAI CHÌA KHÓA!")
            print("Lý do: API Key hoặc Secret Key của bạn KHÔNG ĐÚNG, hoặc bạn copy dư dấu cách (space).")
            print(f"Chi tiết từ sàn: {response.json().get('msg')}")
        
        else:
            print(f"\n⚠️ [LỖI KHÔNG XÁC ĐỊNH] HTTP {response.status_code}")
            print(f"Chi tiết: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ [LỖI MẠNG] Không thể kết nối đến máy chủ Binance. Vui lòng kiểm tra lại Internet: {e}")

if __name__ == "__main__":
    verify_binance_keys()
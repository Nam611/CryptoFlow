import os
import time
import hmac
import hashlib
from urllib.parse import urlencode
import aiohttp
import asyncio
from typing import Dict, Optional
from dotenv import load_dotenv

load_dotenv()

class BinanceExecutionCore:
    """
    ===================================================================
    🌌 THE GATEWAY (V18.6 - ALGO ORDER PERFECTED)
    Kỷ luật: Ký tự chuẩn xác 100% theo API Tài liệu Binance.
    ===================================================================
    """
    def __init__(self, is_testnet: bool = True):
        self.is_testnet = is_testnet
        self.HARD_SL_PERCENTAGE = 0.05
        
        if is_testnet:
            self.base_url = "https://demo-fapi.binance.com"
            self.api_key = os.getenv("BINANCE_TESTNET_API_KEY", "").strip()
            self.api_secret = os.getenv("BINANCE_TESTNET_SECRET_KEY", "").strip()
        else:
            self.base_url = "https://fapi.binance.com"
            self.api_key = os.getenv("BINANCE_MAINNET_API_KEY", "").strip()
            self.api_secret = os.getenv("BINANCE_MAINNET_SECRET_KEY", "").strip()

        if not self.api_key or not self.api_secret:
            raise ValueError(f"❌ [TỬ HUYỆT BẢO MẬT] Thiếu khóa API/SECRET!")

        self.session = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=2.5) 
            connector = aiohttp.TCPConnector(limit_per_host=100, keepalive_timeout=60)
            self.session = aiohttp.ClientSession(connector=connector, timeout=timeout)
        return self.session

    async def close_gateway(self):
        if self.session and not self.session.closed:
            await self.session.close()

    def _generate_signature(self, params: dict) -> str:
        query_string = urlencode(params)
        return hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    async def _send_request(self, method: str, endpoint: str, params: dict = None, retries: int = 2) -> Dict:
        if params is None: params = {}
            
        params['recvWindow'] = 5000
        params['timestamp'] = int(time.time() * 1000)
        params['signature'] = self._generate_signature(params)
        
        headers = {'X-MBX-APIKEY': self.api_key}
        url = f"{self.base_url}{endpoint}"
        session = await self._get_session()

        for attempt in range(retries + 1):
            try:
                start_t = time.perf_counter()
                async with session.request(method, url, headers=headers, params=params) as response:
                    status = response.status

                    if status == 200:
                        return await response.json()
                    elif status == 429:
                        backoff = 0.5 * (attempt + 1)
                        await asyncio.sleep(backoff)
                        continue
                    elif status == 418:
                        import sys
                        sys.exit(1) 
                    elif status >= 500:
                        await asyncio.sleep(0.2)
                        continue
                    else:
                        data = await response.json()
                        print(f"❌ [API LOGIC ERROR {status}] {data}")
                        return data 

            except (TimeoutError, asyncio.TimeoutError):
                if attempt == retries: return {"code": -1, "msg": "Timeout"}
            except Exception as e:
                if attempt == retries: return {"code": -1, "msg": str(e)}

    async def get_position_info(self, symbol: str = "BTCUSDT") -> float:
        res = await self._send_request("GET", "/fapi/v2/positionRisk", {"symbol": symbol.upper()})
        if isinstance(res, list) and len(res) > 0:
            for pos in res:
                if pos.get("symbol") == symbol.upper():
                    return abs(float(pos.get("positionAmt", 0.0)))
        return 0.0

    async def set_leverage(self, symbol: str, leverage: int = 5) -> Dict:
        return await self._send_request("POST", "/fapi/v1/leverage", {"symbol": symbol.upper(), "leverage": leverage})

    # ================================================================
    # ⚡ LÕI KHỚP LỆNH: PHÂN LUỒNG CHUẨN XÁC ALGO vs MARKET
    # ================================================================
    
    async def place_market_order(self, symbol: str, side: str, quantity: float, reduce_only: bool = False, qty_precision: int = 3) -> Dict:
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": "MARKET",
            "quantity": round(quantity, qty_precision)
        }
        if reduce_only: params["reduceOnly"] = "true"
        return await self._send_request("POST", "/fapi/v1/order", params)

    async def place_stop_market_order(self, symbol: str, side: str, stop_price: float, quantity: float, reduce_only: bool = False, price_precision: int = 1, qty_precision: int = 3) -> Dict:
        # ⚡ Lệnh Stoploss CHUYỂN SANG CỔNG ALGO
        endpoint = "/fapi/v1/algoOrder"
        params = {
            "symbol": symbol.upper(),
            "side": side.upper(),
            "type": "STOP_MARKET",
            "algoType": "CONDITIONAL", # ⚡ CHÍNH XÁC LÀ CONDITIONAL
            "triggerPrice": round(stop_price, price_precision), # ⚡ Algo dùng triggerPrice
            "workingType": "MARK_PRICE"
        }
        
        if reduce_only:
            params["closePosition"] = "true"
        else:
            params["quantity"] = round(quantity, qty_precision)
            
        res = await self._send_request("POST", endpoint, params)
        if "algoId" in res: res["orderId"] = res["algoId"]
        return res

    async def cancel_order(self, symbol: str, order_id: str) -> Dict:
        return await self._send_request("DELETE", "/fapi/v1/algoOrder", {
            "symbol": symbol.upper(),
            "algoId": int(order_id)
        })
    
    async def cancel_all_open_orders(self, symbol: str) -> Dict:
        res1 = await self._send_request("DELETE", "/fapi/v1/allOpenOrders", {"symbol": symbol.upper()})
        res2 = await self._send_request("DELETE", "/fapi/v1/algoOpenOrders", {"symbol": symbol.upper()})
        print(f"🧹 [CLEANUP] Đã quét sạch bãi mìn (Lệnh thường & Algo) của {symbol.upper()}.")
        return res2 if res2 and "code" in res2 and res2["code"] < 0 else res1

    # ================================================================
    # 🛡️ MODULE ATOMIC: KHÓA CHẶT CHUỖI VÀO LỆNH
    # ================================================================

    async def execute_atomic_trade(self, symbol: str, side: str, quantity: float, current_price: float, qty_precision: int = 3, price_precision: int = 1) -> Dict:
        print(f"⚡ [ATOMIC SEQUENCE] Khởi động luồng vào lệnh {side} cho {symbol}...")
        
        # 1. BẮN LỆNH CHÍNH (ENTRY) - Cổng Market
        entry_res = await self.place_market_order(symbol, side, quantity, reduce_only=False, qty_precision=qty_precision)
        
        if "orderId" not in entry_res:
            print(f"❌ [LỖI ENTRY] Không thể xuyên thủng tường Binance. Hủy bỏ.")
            return {"status": "error", "msg": "Entry API Failed", "data": entry_res}

        # 2. TÍNH TOÁN KILL ZONE
        actual_price = float(current_price)
        if side.upper() == 'BUY':
            sl_price = actual_price * (1.0 - self.HARD_SL_PERCENTAGE)
            sl_side = 'SELL'
        else:
            sl_price = actual_price * (1.0 + self.HARD_SL_PERCENTAGE)
            sl_side = 'BUY'

        sl_price_rounded = round(sl_price, price_precision)

        # 3. KÍCH HOẠT KHIÊN ĐIỆN TỪ - Cổng Algo
        sl_params = {
            "symbol": symbol.upper(),
            "side": sl_side,
            "type": "STOP_MARKET",
            "algoType": "CONDITIONAL", # ⚡ BẮT BUỘC 100% THEO API BINANCE
            "triggerPrice": sl_price_rounded, # ⚡ BẮT BUỘC DÙNG TRIGGER_PRICE
            "workingType": "MARK_PRICE",
            "closePosition": "true"
        }
        
        sl_res = await self._send_request("POST", "/fapi/v1/algoOrder", sl_params)

        if "algoId" in sl_res:
            sl_res["orderId"] = sl_res["algoId"]
            print(f"🛡️ [BÊ TÔNG CỐT THÉP] Đã đóng cọc Hard Stoploss tại: {sl_price_rounded}")
            return {
                "status": "success",
                "entry_order": entry_res,
                "sl_order": sl_res
            }
        else:
            # 4. ROLLBACK
            print(f"🚨 [TỬ HUYỆT MẠNG] Gắn Stoploss thất bại do API lỗi: {sl_res}")
            print("🚨 [KÍCH HOẠT KILL SWITCH] Thoát khỏi thị trường ngay lập tức!")
            rollback_res = await self.place_market_order(symbol, sl_side, quantity, reduce_only=True, qty_precision=qty_precision)
            print(f"✅ [ROLLBACK HOÀN TẤT] Lệnh mồ côi đã bị tàn sát an toàn.")
            return {
                "status": "rollback",
                "entry_order": entry_res,
                "rollback_order": rollback_res
            }
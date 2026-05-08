import os
import sys
import time
import asyncio
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from axiom_engine.axiom_pipeline import AxiomPipelineAsync 
from insight_agent import generate_market_insight 
from axiom_engine.telegram_notifier import send_telegram_alert
from exchange_gateway import BinanceExecutionCore

load_dotenv()
os.environ['PYTHONUNBUFFERED'] = '1'

class AxiomCoreWorkerAsync:
    def __init__(self):
        print("="*65, flush=True)
        print("🌌 [AXIOM CORE V18.6 TITANIUM] HỆ THẦN KINH TRUNG ƯƠNG SẴN SÀNG", flush=True)
        print("⚡ Kỷ luật: Atomic Execution | Zero-Blocking | MACRO DEFCON LOCK", flush=True)
        print("="*65, flush=True)
        
        self.pipeline = AxiomPipelineAsync()
        self.radar_thread_id = os.getenv("THREAD_ALPHA_RADAR", "").strip()
        
        self.asset_internal = 'bitcoin'
        self.binance_symbol = 'BTCUSDT'
        
        raw_url = os.getenv("DATABASE_URL")
        if not raw_url:
            print("❌ [TỬ HUYỆT] DATABASE_URL không tồn tại!")
            sys.exit(1)
            
        db_url = raw_url.replace("postgres://", "postgresql://")
        self.db_engine = create_engine(db_url, pool_size=10, max_overflow=20)
        
        self.gateway = BinanceExecutionCore(is_testnet=True)

        # 🧠 CACHE C2
        self.cache_ttl_seconds = 10.0 
        self._cached_margin = float(os.getenv("TRADE_SIZE_USDT", 50.0))
        self._cached_leverage = int(os.getenv("BINANCE_LEVERAGE", 10))
        self._cached_defcon = 3 
        self._last_sync_time = 0.0

    def _check_open_positions(self) -> int:
        try:
            with self.db_engine.connect() as conn:
                query = text("SELECT COUNT(*) FROM signal_performance WHERE asset_id = :asset AND status = 'PENDING'")
                return conn.execute(query, {"asset": self.asset_internal}).scalar()
        except Exception:
            return 999 

    async def _sync_command_center(self):
        """🚨 ĐỒNG BỘ DEFCON TỪ SENTINEL"""
        current_time = time.time()
        if current_time - self._last_sync_time > self.cache_ttl_seconds:
            def fetch_configs():
                configs = {"margin": None, "leverage": None, "defcon": 3}
                try:
                    with self.db_engine.connect() as conn:
                        res = conn.execute(text("SELECT config_key, config_value FROM system_configs WHERE config_key IN ('TRADE_SIZE_USDT', 'BINANCE_LEVERAGE', 'DEFCON_LEVEL')")).fetchall()
                        for key, val in res:
                            if key == 'TRADE_SIZE_USDT': configs["margin"] = float(val)
                            if key == 'BINANCE_LEVERAGE': configs["leverage"] = int(val)
                            if key == 'DEFCON_LEVEL': configs["defcon"] = int(val)
                except Exception:
                    pass
                return configs

            db_configs = await asyncio.to_thread(fetch_configs)
            if db_configs["margin"] is not None: self._cached_margin = db_configs["margin"]
            if db_configs["leverage"] is not None: self._cached_leverage = db_configs["leverage"]
            if db_configs["defcon"] is not None: self._cached_defcon = db_configs["defcon"]
            self._last_sync_time = time.time()

    def _apply_iron_shield(self, prob: float, current_price: float, raw_action: str) -> dict:
        # ⚡ TITANIUM FIX: Đưa ngưỡng WinProb về thực tế HFT (55%)
        if prob < 55.0:
            return {"status": "HOLD", "reason": f"WinProb {prob:.1f}% < 55.0% (Lợi thế toán học thấp)"}

        margin_usdt = self._cached_margin
        leverage = self._cached_leverage

        target_notional = margin_usdt * leverage
        if target_notional < 105.0:
            return {"status": "HOLD", "reason": f"Notional {target_notional}$ quá nhỏ (<105$). Cấm bắn."}

        quantity = round(target_notional / current_price, 3)
        action = raw_action.replace("FIRE ", "").strip()
        
        if "LONG" in action:
            final_action, entry_side = "LONG", "BUY"
        elif "SHORT" in action:
            final_action, entry_side = "SHORT", "SELL"
        else:
            return {"status": "HOLD", "reason": "Action Invalid"}

        return {
            "status": "EXECUTE", "action": final_action, "trade_size_usd": margin_usdt,
            "quantity": quantity, "entry_side": entry_side
        }

    async def execute_quantum_scan(self):
        await self._sync_command_center()
        
        # =========================================================
        # 🚨 KỶ LUẬT THÉP: KHÓA MÕM AI KHI CÓ BÃO (DEFCON 1 HOẶC 2)
        # =========================================================
        if self._cached_defcon < 3:
            status_text = f"DEFCON {self._cached_defcon} - BÃO VĨ MÔ ĐANG TỚI!"
            sys.stdout.write(f"\r🛑 [C2 LOCK] AI WORKER BỊ KHÓA. {status_text}   ")
            sys.stdout.flush()
            return 
            
        try:
            open_orders = await asyncio.to_thread(self._check_open_positions)
            if open_orders > 0:
                sys.stdout.write(f"\r📡 [RADAR] ĐANG GỒNG {open_orders} LỆNH. Khóa cò.   ")
                sys.stdout.flush()
                return 

            result = await self.pipeline.analyze_asset_jump_risk()
            
            price = result.get('current_price', 0)
            prob = result.get('win_probability', 0.0)
            raw_decision = result.get('oracle_decision', 'PASS')

            print(f"\n📡 [RADAR] {self.binance_symbol} | Giá: ${price:,.2f} | Win: {prob:.1f}% | AI: {raw_decision}", flush=True)

            shield = self._apply_iron_shield(prob, price, raw_decision)

            if shield["status"] == "HOLD":
                # ⚡ TITANIUM FIX: Không im lặng, báo cáo lý do Khiên chặn lệnh
                print(f"🛡️ [SHIELD BLOCKED] Đã khóa cò: {shield.get('reason')}", flush=True)
                return
            
            print(f"🔥 [BINANCE STRIKE] Nã đạn Nguyên tử vào {self.binance_symbol}...", flush=True)

            atomic_res = await self.gateway.execute_atomic_trade(
                symbol=self.binance_symbol,
                side=shield["entry_side"],
                quantity=shield["quantity"],
                current_price=price
            )

            if not atomic_res or atomic_res.get("status") != "success":
                print(f"❌ [ATOMIC REJECTED] Lệnh bị hủy hoặc Rollback an toàn.", flush=True)
                return

            entry_id = str(atomic_res["entry_order"]["orderId"])
            sl_id = str(atomic_res["sl_order"]["orderId"])
            hard_sl_price = float(atomic_res["sl_order"].get("stopPrice", 0.0))

            def save_trade():
                with self.db_engine.begin() as conn:
                    conn.execute(text("""
                        INSERT INTO signal_performance 
                        (signal_time, asset_id, action, trade_size, entry_price, stop_loss_price, take_profit_price, status, entry_order_id, current_sl_order_id)
                        VALUES (NOW(), :asset, :action, :size, :price, :sl, :tp, 'PENDING', :e_id, :sl_id)
                    """), {
                        "asset": self.asset_internal, "action": shield["action"], "size": shield["trade_size_usd"],
                        "price": price, "sl": hard_sl_price, "tp": 0.0, 
                        "e_id": entry_id, "sl_id": sl_id
                    })
            await asyncio.to_thread(save_trade)

            alert_msg = (
                f"🟢 <b>[ATOMIC STRIKE - {shield['action']}]</b>\n"
                f"Tài sản: <b>{self.binance_symbol}</b>\n"
                f"Giá: ${price:,.2f} | Xác suất: {prob:.1f}%\n"
                f"ID Entry: <code>{entry_id}</code>\n"
                f"🛡️ Hard SL (5%): {hard_sl_price}"
            )
            asyncio.create_task(send_telegram_alert(alert_msg, self.radar_thread_id))
            
            result['trade_size'] = shield['trade_size_usd']
            result['stop_loss'] = hard_sl_price
            result['oracle_decision'] = f"FIRE {shield['action']}" 
            result['execution_status'] = "EXECUTED" 
            result['llm_strict_directive'] = (
                f"HỆ THỐNG ĐĐA KHỚP LỆNH {shield['action']} THÀNH CÔNG (ID: {entry_id}). "
                f"Đã được bọc thép bằng Hard Stoploss nguyên tử tại {hard_sl_price}. "
                f"Giải thích logic vì sao {prob:.1f}% là cơ hội tốt."
            ) 
            
            asyncio.create_task(generate_market_insight(result))

        except Exception as e:
            print(f"\n❌ [CRITICAL ERROR] Lỗi hệ thống khi quét {self.binance_symbol}: {e}", flush=True)

async def main():
    worker = AxiomCoreWorkerAsync()
    print("🚀 Động cơ Async V18.6 Titanium bắt đầu tuần tra sổ lệnh...\n", flush=True)
    await worker.pipeline.initialize()
    
    try:
        while True:
            await worker.execute_quantum_scan()
            await asyncio.sleep(2) 
    except KeyboardInterrupt:
        await worker.gateway.close_gateway()
        print("\nTạm biệt Co-founder!")
    except Exception as e:
        print(f"\n❌ [FATAL] Sập nguồn: {e}", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
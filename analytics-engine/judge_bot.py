import os
import sys
import math
import time
import asyncio
from datetime import datetime, timezone
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

from exchange_gateway import BinanceExecutionCore
from insight_agent import generate_exit_insight
from axiom_engine.telegram_notifier import send_telegram_alert 

load_dotenv()
os.environ['PYTHONUNBUFFERED'] = '1'

class TheExecutionerAsync:
    def __init__(self):
        print("=" * 65, flush=True)
        print("⚖️ [THE JUDGE V18.6 TITANIUM] LÕI THỰC THI ĐỘC TÔN BTC/USDT", flush=True)
        print("⚡ Kỷ luật: Strict Ledger | Zero-Blocking | MACRO AWARENESS", flush=True)
        print("=" * 65, flush=True)
        
        raw_url = os.getenv("DATABASE_URL", "postgresql://admin:supersecretpassword@timescaledb:5432/cryptoflow")
        self.engine = create_engine(raw_url.replace("postgres://", "postgresql://"), pool_size=10)
        self.insight_thread_id = os.getenv("THREAD_INSIGHT", "").strip()
        
        self.gateway = BinanceExecutionCore(is_testnet=True)
        self.execution_queue = asyncio.Queue()

        self.in_flight_tasks = set()
        
        self.current_defcon = 3 
        self.last_c2_sync = 0.0
        self.c2_sync_interval = 1.0 

        self.MAX_HOLD_MINUTES = 60    
        self.INITIAL_SL_PCT = -0.50   
        self.BREAKEVEN_TRIGGER = 0.40 
        self.BREAKEVEN_SECURE = 0.15  
        self.HIT_RUN_TRIGGER = 0.30   
        self.HIT_RUN_VELOCITY = 5     
        self.HIT_RUN_DROP = 0.15      
        self.GREED_ACTIVATION = 0.80  
        self.GREED_BASE_DROP = 0.40   
        self.GREED_PENALTY_K = 0.6    

        self.highest_pnl = {}
        self.current_floor_sl_pct = {} 
        self.current_sl_price = {} 

    def _to_binance_symbol(self, asset_id: str) -> str:
        return "BTCUSDT" 

    async def _sync_c2_command(self):
        now = time.time()
        if now - self.last_c2_sync > self.c2_sync_interval:
            def fetch_defcon():
                try:
                    with self.engine.connect() as conn:
                        res = conn.execute(text("SELECT config_value FROM system_configs WHERE config_key = 'DEFCON_LEVEL'")).scalar()
                        return int(res) if res else 3
                except: return 3
            self.current_defcon = await asyncio.to_thread(fetch_defcon)
            self.last_c2_sync = time.time()

    def _get_market_state(self, conn, asset_ids: set) -> dict:
        if not asset_ids: return {}
        query = text("""
            SELECT asset_id, last(price, time) as current_price,
                   COUNT(*) FILTER (WHERE time >= NOW() - INTERVAL '10 seconds') as velocity
            FROM binance_trades
            WHERE asset_id = ANY(:assets) AND time >= NOW() - INTERVAL '1 minute'
            GROUP BY asset_id
        """)
        result = conn.execute(query, {"assets": list(asset_ids)}).fetchall()
        return {row.asset_id: {"price": float(row.current_price), "velocity": int(row.velocity)} for row in result}

    def _calculate_target_sl_pct(self, current_highest: float, time_held: float, velocity: int) -> float:
        time_decay = min(time_held / self.MAX_HOLD_MINUTES, 1.0)
        target_sl_pct = self.INITIAL_SL_PCT + (time_decay * 0.40) 
        if current_highest >= self.BREAKEVEN_TRIGGER: target_sl_pct = max(target_sl_pct, self.BREAKEVEN_SECURE) 
        if current_highest >= self.HIT_RUN_TRIGGER and velocity < self.HIT_RUN_VELOCITY:
            target_sl_pct = max(target_sl_pct, current_highest - self.HIT_RUN_DROP) 
        if current_highest >= self.GREED_ACTIVATION:
            dynamic_drop = self.GREED_BASE_DROP * math.exp(-self.GREED_PENALTY_K * current_highest)
            target_sl_pct = max(target_sl_pct, current_highest - dynamic_drop) 
        return target_sl_pct

    def _price_from_pct(self, entry: float, pct: float, action: str) -> float:
        if action == 'LONG': return round(entry * (1 + pct / 100.0), 1)
        else: return round(entry * (1 - pct / 100.0), 1)

    async def watcher_task(self):
        print("👁️ [WATCHER] Radar phân tích bắt đầu quét...", flush=True)
        while True:
            try:
                await self._sync_c2_command() 

                def fetch_data():
                    with self.engine.begin() as conn:
                        signals = conn.execute(text("""
                            SELECT signal_id, asset_id, action, entry_price, trade_size, 
                                   signal_time, entry_order_id, current_sl_order_id
                            FROM signal_performance WHERE status = 'PENDING'
                        """)).fetchall()
                        if not signals: return None, None
                        assets = {sig.asset_id for sig in signals}
                        states = self._get_market_state(conn, assets)
                        return signals, states

                pending_signals, market_states = await asyncio.to_thread(fetch_data)

                if not pending_signals:
                    status_text = f"Cảnh giác mức: DEFCON {self.current_defcon}"
                    sys.stdout.write(f"\r💤 [WATCHER] Trống trải. {status_text}   ")
                    sys.stdout.flush()
                    await asyncio.sleep(1)
                    continue

                now_utc = datetime.now(timezone.utc)
                ticker_status = []

                for signal in pending_signals:
                    sig_id, asset, action, raw_entry, raw_size, sig_time, entry_id, current_sl_id = signal
                    
                    if sig_id in self.in_flight_tasks:
                        continue

                    state = market_states.get(asset)
                    if not state: continue 
                    
                    current_price = float(state["price"])
                    velocity = int(state["velocity"])
                    entry = float(raw_entry)
                    size = float(raw_size)
                    
                    pnl_pct = ((current_price - entry) / entry) * 100.0 if action == 'LONG' else ((entry - current_price) / entry) * 100.0

                    current_highest = self.highest_pnl.get(sig_id, -999.0)
                    if pnl_pct > current_highest:
                        self.highest_pnl[sig_id] = pnl_pct
                        current_highest = pnl_pct

                    time_held = (now_utc - (sig_time.replace(tzinfo=timezone.utc) if sig_time.tzinfo is None else sig_time)).total_seconds() / 60.0

                    current_floor_pct = self.current_floor_sl_pct.get(sig_id, self.INITIAL_SL_PCT)
                    last_sl_price = self.current_sl_price.get(sig_id, entry)

                    # =======================================================
                    # 🚨 GIAO THỨC TÂM BÃO (DEFCON 1: MACRO BLOODBATH)
                    # =======================================================
                    if self.current_defcon == 1:
                        if pnl_pct < self.BREAKEVEN_SECURE:
                            self.in_flight_tasks.add(sig_id)
                            await self.execution_queue.put({
                                "type": "FORCE_CLOSE", "sig_id": sig_id, "asset": asset, "action": action,
                                "size": size, "old_sl_id": current_sl_id, "reason": "MACRO_BLOODBATH", 
                                "pnl": pnl_pct, "current_highest": current_highest,
                                "exit_price": current_price, "sl_pct": current_floor_pct, "sl_price": last_sl_price # ⚡ ĐÃ VÁ: Truyền đủ Data
                            })
                        else:
                            safe_sl_pct = max(self.BREAKEVEN_SECURE, pnl_pct - 0.2) 
                            if safe_sl_pct > current_floor_pct + 0.05:
                                new_sl_price = self._price_from_pct(entry, safe_sl_pct, action)
                                self.in_flight_tasks.add(sig_id) 
                                await self.execution_queue.put({
                                    "type": "UPDATE_SL", "sig_id": sig_id, "asset": asset, "action": action,
                                    "size": size, "old_sl_id": current_sl_id, "new_sl_price": new_sl_price,
                                    "target_pct": safe_sl_pct, "current_highest": current_highest
                                })
                                self.current_floor_sl_pct[sig_id] = safe_sl_pct
                                self.current_sl_price[sig_id] = new_sl_price
                                print(f"🎢 [DEFCON 1] Lệnh {sig_id} đang lãi {pnl_pct:+.2f}%. Thắt dây an toàn!")
                        continue

                    # =======================================================
                    # 🟢 GIAO THỨC BÌNH THƯỜNG (TIME_LIMIT & TRAILING)
                    # =======================================================
                    if time_held >= self.MAX_HOLD_MINUTES:
                        self.in_flight_tasks.add(sig_id)
                        await self.execution_queue.put({
                            "type": "FORCE_CLOSE", "sig_id": sig_id, "asset": asset, "action": action,
                            "size": size, "old_sl_id": current_sl_id, "reason": "TIME_LIMIT_REACHED", 
                            "pnl": pnl_pct, "current_highest": current_highest,
                            "exit_price": current_price, "sl_pct": current_floor_pct, "sl_price": last_sl_price # ⚡ ĐÃ VÁ
                        })
                        continue

                    target_sl_pct = self._calculate_target_sl_pct(current_highest, time_held, velocity)
                    new_sl_price = self._price_from_pct(entry, target_sl_pct, action)
                    price_step = abs(new_sl_price - last_sl_price)

                    if (last_sl_price == entry or price_step >= 10.0) and (target_sl_pct > current_floor_pct + 0.05):
                        self.in_flight_tasks.add(sig_id) 
                        await self.execution_queue.put({
                            "type": "UPDATE_SL", "sig_id": sig_id, "asset": asset, "action": action,
                            "size": size, "old_sl_id": current_sl_id, "new_sl_price": new_sl_price,
                            "target_pct": target_sl_pct, "current_highest": current_highest
                        })
                        self.current_floor_sl_pct[sig_id] = target_sl_pct
                        self.current_sl_price[sig_id] = new_sl_price

                    icon = "🟢" if pnl_pct > 0 else "🔴"
                    shield = "🛡️" if target_sl_pct >= self.BREAKEVEN_SECURE else ""
                    ticker_status.append(f"BTC_{action} {shield}[Max: {current_highest:+.2f}% | Live: {icon}{pnl_pct:+.2f}% | SL: {target_sl_pct:+.2f}%]")

                if ticker_status:
                    if self.current_defcon == 1:
                        sys.stdout.write(f"\r🚨 [DEFCON 1] ĐANG QUẢN TRỊ TÂM BÃO...   ")
                    else:
                        sys.stdout.write("\r👀 [WATCHER] " + " | ".join(ticker_status) + "   ")
                    sys.stdout.flush()

                await asyncio.sleep(0.5) 

            except Exception as e:
                print(f"\n❌ [WATCHER FATAL] Lỗi não bộ: {e}")
                await asyncio.sleep(2)

    async def executor_task(self):
        print("⚡ [EXECUTOR] Tay súng HFT đã lên nòng...", flush=True)
        while True:
            try:
                task = await self.execution_queue.get()
                sig_id = task["sig_id"]
                binance_sym = "BTCUSDT"
                
                valid_sl = task.get("old_sl_id") and str(task["old_sl_id"]) not in ['None', '', 'PENDING_SL']

                if task["type"] == "UPDATE_SL":
                    close_side = "SELL" if task["action"] == "LONG" else "BUY"
                    if valid_sl:
                        try:
                            await self.gateway.cancel_order(symbol=binance_sym, order_id=task["old_sl_id"])
                        except Exception: pass
                    
                    res = await self.gateway.place_stop_market_order(
                        symbol=binance_sym, side=close_side, stop_price=task["new_sl_price"], 
                        quantity=task["size"], reduce_only=True
                    )

                    if "orderId" in res:
                        def update_db():
                            with self.engine.begin() as conn:
                                conn.execute(text("UPDATE signal_performance SET current_sl_order_id = :id WHERE signal_id = :sig"), 
                                            {"id": str(res["orderId"]), "sig": sig_id})
                        await asyncio.to_thread(update_db)
                    
                    self.in_flight_tasks.discard(sig_id)

                elif task["type"] == "FORCE_CLOSE":
                    print(f"\n🛑 [EXECUTOR] CƯỠNG CHẾ ĐÓNG LỆNH {sig_id}: {task['reason']}")
                    
                    print(f"🧹 [CLEANUP] Khởi động Nuclear Wipe: Hủy toàn bộ lệnh chờ của {binance_sym}...")
                    try: await self.gateway.cancel_all_open_orders(symbol=binance_sym)
                    except Exception: pass

                    actual_pos_amt = await self.gateway.get_position_info(binance_sym)
                    
                    # ⚡ ĐÃ VÁ LỖI TRỐNG SỔ CÁI: Xử lý giá trị PnL và Exit Price cuối cùng
                    final_exit_price = task.get("exit_price", 0.0)
                    final_pnl_pct = task.get("pnl", 0.0)

                    if actual_pos_amt <= 0.0:
                        # ⚡ ĐÃ VÁ NỘI CHIẾN: Giải quyết xung đột giữa Sentinel và Judge Bot
                        if task['reason'] == "MACRO_BLOODBATH":
                            print("⚠️ [AUDIT] Vị thế = 0. Đã được Hard-Kill bởi Sentinel (Bão Vĩ Mô).")
                            db_status = "CLOSED_PANIC"
                        else:
                            print("⚠️ [AUDIT] Vị thế = 0. Đã bị sàn quét Stoploss an toàn.")
                            db_status = "CLOSED_BY_EXCHANGE_SL"
                            # Nếu dính SL, PnL cuối cùng chính là mốc SL chúng ta đã đặt
                            final_pnl_pct = task.get("sl_pct", final_pnl_pct)
                            final_exit_price = task.get("sl_price", final_exit_price)
                        res = {"orderId": "EXCHANGE_CLEARED"} 
                    else:
                        close_side = "SELL" if task["action"] == "LONG" else "BUY"
                        res = await self.gateway.place_market_order(
                            symbol=binance_sym, side=close_side, quantity=actual_pos_amt, reduce_only=True
                        )
                        if "orderId" in res:
                            db_status = "CLOSED_PANIC" if task['reason'] == "MACRO_BLOODBATH" else "CLOSED_TIME_LIMIT"
                        else:
                            db_status = "CLOSED_ERROR_API"
                            print(f"❌ [API REJECTED] Sàn từ chối đóng lệnh: {res}")

                    # ⚡ ĐÃ VÁ LỖI KẾ TOÁN: Update toàn bộ thông số để Dashboard hiển thị Lịch sử
                    def close_db():
                        with self.engine.begin() as conn:
                            conn.execute(text("""
                                UPDATE signal_performance 
                                SET status = :st, exit_time = NOW(), exit_price = :ep, pnl_percent = :pnl 
                                WHERE signal_id = :sig
                            """), {"st": db_status, "ep": final_exit_price, "pnl": final_pnl_pct, "sig": sig_id})
                    await asyncio.to_thread(close_db)
                    
                    if sig_id in self.highest_pnl: del self.highest_pnl[sig_id]
                    if sig_id in self.current_floor_sl_pct: del self.current_floor_sl_pct[sig_id]
                    if sig_id in self.current_sl_price: del self.current_sl_price[sig_id]
                    
                    if "orderId" in res:
                        icon = "🏆" if final_pnl_pct > 0 else "🩸"
                        alert_msg = (
                            f"{icon} <b>[TITANIUM EXIT - {db_status}]</b>\n"
                            f"├ Hành động: <b>{task['action']} {binance_sym}</b>\n"
                            f"├ Lý do: {task['reason']}\n"
                            f"├ Lợi nhuận: <b>{final_pnl_pct:+.2f}%</b>\n"
                            f"├ Giá thoát (Est): <b>${final_exit_price:,.2f}</b>\n"
                            f"└ ID Thoát: <code>{res['orderId']}</code>"
                        )
                        asyncio.create_task(send_telegram_alert(alert_msg, self.insight_thread_id))
                        
                        exit_data = {
                            "asset": task["asset"], "action": task["action"],
                            "pnl_pct": final_pnl_pct, "pnl_usd": (final_pnl_pct / 100.0) * task.get("size", 0.0),
                            "verdict": task["reason"], "max_pnl": task.get("current_highest", final_pnl_pct)
                        }
                        asyncio.create_task(generate_exit_insight(exit_data))

                    self.in_flight_tasks.discard(sig_id)
                
                self.execution_queue.task_done()
                
            except Exception as e:
                print(f"\n❌ [EXECUTOR FATAL] Súng kẹt đạn: {e}")
                if 'sig_id' in locals(): self.in_flight_tasks.discard(sig_id)

    async def run_matrix(self):
        await asyncio.gather(self.watcher_task(), self.executor_task())

if __name__ == "__main__":
    judge = TheExecutionerAsync()
    try:
        asyncio.run(judge.run_matrix())
    except KeyboardInterrupt:
        print("\n🛑 Ngắt hệ thống. Đang đóng Session API...")
        asyncio.run(judge.gateway.close_gateway())
        print("Tạm biệt Co-founder!")
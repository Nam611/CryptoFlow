import os
import sys
import time
import asyncio
import aiohttp
import asyncpg
import re
from datetime import datetime, timezone
from dotenv import load_dotenv

from axiom_engine.telegram_notifier import send_telegram_alert

load_dotenv()
os.environ['PYTHONUNBUFFERED'] = '1'

class MacroSentinelAsync:
    """
    ===================================================================
    👁️ THE MACRO SENTINEL (V18.6 TITANIUM - WALL STREET DUAL CORE)
    Lõi 1: FMP (Quét bão định kỳ CPI, FOMC - 6h/lần). Chuẩn Phố Wall.
    Lõi 2: RAW RSS FIREHOSE (Quét Thiên Nga Đen - 10s/lần). ZERO API KEY.
    Lõi 3 (NEW): HARD-KILL AUTHORITY - Tự động kích hoạt C2 Kill-Switch.
    Kỷ luật: Zero-Blocking, Quantum Regex, Cưỡng chế Vật lý.
    ===================================================================
    """
    def __init__(self):
        print("="*70, flush=True)
        print("🛡️ [MACRO SENTINEL] TRẠM GÁC LÕI KÉP & ĐỘNG CƠ CƯỠNG CHẾ ĐÃ KHỞI ĐỘNG", flush=True)
        print("⚡ Kỷ luật: Tiên Tri (Pre-Cog) + Rút Phích Cắm (Hard-Kill)", flush=True)
        print("="*70, flush=True)
        
        raw_url = os.getenv("DATABASE_URL")
        if not raw_url:
            raise ValueError("❌ [TỬ HUYỆT] DATABASE_URL trống!")
        self.db_url = raw_url.replace("postgres://", "postgresql://")
        
        # Cấu hình The Aegis (C2) để thực hiện Hard-Kill
        self.c2_api_url = os.getenv("API_URL", "http://api:8000")
        self.c2_secret = os.getenv("C2_SECRET_KEY", "cryptoflow-titanium-2026-super-secret")
        
        self.pool = None
        self.fmp_key = os.getenv("FMP_API_KEY", "").strip()
        self.c2_thread_id = os.getenv("THREAD_ALPHA_RADAR", "").strip()
        
        self.today_events = []
        self.last_fmp_fetch = 0.0
        
        self.rss_feeds = [
            "https://cointelegraph.com/rss",
            "https://www.coindesk.com/arc/outboundfeeds/rss/"
        ]
        self.processed_titles = set()
        
        self.current_defcon = 3
        self.panic_defcon_expires = 0.0 

        # 🚨 TỪ ĐIỂN TỬ THẦN (DOOMSDAY DICTIONARY V2 - THE SCALPEL)
        self.doomsday_patterns = [
            re.compile(r'\b(sec|doj|fbi)\b.*\b(sues|charges|investigates|subpoenas|seizes|delists)\b', re.IGNORECASE),
            re.compile(r'\b(binance|coinbase|tether|usdt)\b.*\b(hacked|stolen|exploited|breach|insolvent|halts withdrawals)\b', re.IGNORECASE),
            re.compile(r'\b(us|german|government)\b.*\b(sells|moves|transfers|dumps)\b.*\b(bitcoin|btc)\b', re.IGNORECASE),
            re.compile(r'\b(declares war|launches missiles|missile strike|military strike|assassinated|nuclear launch)\b', re.IGNORECASE),
            re.compile(r'\b(elon musk|musk)\b.*\b(sold|dumps|liquidates)\b', re.IGNORECASE)
        ]

    async def initialize(self):
        if not self.pool:
            try:
                self.pool = await asyncpg.create_pool(
                    self.db_url, min_size=1, max_size=5, command_timeout=5.0
                )
                print("🗄️ [SENTINEL] Đã kết nối thành công tới Lõi TimescaleDB.", flush=True)
            except Exception as e:
                print(f"❌ [SENTINEL FATAL] Lỗi DB: {e}", flush=True)
                sys.exit(1)

    async def execute_hard_kill(self, trigger_reason: str):
        """Bypass Database: Bắn trực tiếp lệnh khóa tài khoản vào hệ thống API"""
        print(f"\n☠️ [HARD-KILL INITIATED] Cưỡng chế rút phích cắm: {trigger_reason}", flush=True)
        headers = {"X-API-Key": self.c2_secret}
        payload = {"action": "ENGAGE"}
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3.0)) as session:
                async with session.post(f"{self.c2_api_url}/api/v1/emergency/kill-switch", headers=headers, json=payload) as res:
                    if res.status == 200:
                        print("✅ [HARD-KILL SUCCESS] Hệ thống đã bị đóng băng an toàn.", flush=True)
                    else:
                        print(f"⚠️ [HARD-KILL WARNING] Lỗi API C2 (Mã: {res.status})", flush=True)
        except Exception as e:
            print(f"⚠️ [HARD-KILL WARNING] Không thể kết nối tới C2 (The Aegis): {e}", flush=True)

    async def broadcast_defcon(self, level: int, reason: str = ""):
        try:
            async with self.pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO system_configs (config_key, config_value, updated_at) 
                    VALUES ('DEFCON_LEVEL', $1, NOW())
                    ON CONFLICT (config_key) DO UPDATE SET config_value = $1, updated_at = NOW();
                    """, 
                    str(level)
                )
            
            if level == 1:
                msg = f"🔴 <b>[DEFCON 1 - PANIC] TÂM BÃO:</b>\n{reason}\nKhóa mở lệnh mới. Tàn sát vị thế hoặc Thắt dây an toàn!"
            elif level == 2:
                msg = f"🟡 <b>[DEFCON 2] Bão đến trong 15p:</b>\n{reason}\nThiết quân luật."
            else:
                msg = f"🟢 <b>[DEFCON 3] Cảnh báo đã gỡ.</b>\nHệ thống ONNX trở lại bình thường."
                
            asyncio.create_task(send_telegram_alert(msg, self.c2_thread_id))
        except Exception as e:
            print(f"❌ [SENTINEL DB ERROR] Lỗi ghi đè DEFCON: {e}", flush=True)

    # ============================================================
    # 🌪️ LÕI 1: BÃO ĐỊNH KỲ (FINANCIAL MODELING PREP) - Quét 6h/lần
    # ============================================================
    async def task_scheduled_storm(self):
        while True:
            if not self.fmp_key:
                await asyncio.sleep(60)
                continue

            now = time.time()
            if now - self.last_fmp_fetch >= 21600 or not self.today_events:
                today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')
                url = f"https://financialmodelingprep.com/api/v3/economic_calendar?from={today_str}&to={today_str}&apikey={self.fmp_key}"
                try:
                    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5.0)) as session:
                        async with session.get(url) as response:
                            if response.status == 200:
                                data = await response.json()
                                high_impact = [e for e in data if e.get('currency') == 'USD' and e.get('impact') == 'High']
                                
                                self.today_events = []
                                for evt in high_impact:
                                    evt_time = datetime.strptime(evt['date'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
                                    self.today_events.append({"name": evt['event'], "time": evt_time})
                                self.last_fmp_fetch = now
                except Exception:
                    pass

            now_utc = datetime.now(timezone.utc)
            new_defcon = 3
            trigger_event = None
            
            for evt in self.today_events:
                time_diff = (evt["time"] - now_utc).total_seconds() / 60.0
                if -5.0 <= time_diff <= 2.0:
                    new_defcon = 1
                    trigger_event = evt
                    break
                if 2.0 < time_diff <= 15.0:
                    new_defcon = 2
                    trigger_event = evt
                    break

            if time.time() < self.panic_defcon_expires:
                new_defcon = 1

            # Kích hoạt thay đổi Trạng thái và Cưỡng chế
            if new_defcon != self.current_defcon:
                reason = f"{trigger_event['name']}" if trigger_event else "Bão đi qua"
                
                # NẾU TRƯỢT VÀO TÂM BÃO (DEFCON 1) -> HARD KILL NGAY LẬP TỨC
                if new_defcon == 1 and self.current_defcon != 1:
                    await self.execute_hard_kill(f"Bão Vĩ Mô Lõi 1: {reason}")
                
                if new_defcon != 1 or time.time() >= self.panic_defcon_expires:
                    await self.broadcast_defcon(new_defcon, reason)
                
                self.current_defcon = new_defcon

            await asyncio.sleep(10)

    # ============================================================
    # ⚡ LÕI 2: BÃO ĐỘT XUẤT (RAW RSS FIREHOSE) - Quét 10s/lần
    # ============================================================
    async def task_unscheduled_black_swan(self):
        while True:
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5.0)) as session:
                    for feed_url in self.rss_feeds:
                        async with session.get(feed_url) as response:
                            if response.status == 200:
                                xml_data = await response.text()
                                titles = re.findall(r'<title>(.*?)</title>', xml_data, re.IGNORECASE)
                                
                                for raw_title in titles[:5]:
                                    clean_title = raw_title.replace('<![CDATA[', '').replace(']]>', '').strip()
                                    
                                    if clean_title in self.processed_titles:
                                        continue
                                    
                                    self.processed_titles.add(clean_title)
                                    if len(self.processed_titles) > 200:
                                        self.processed_titles.pop()
                                    
                                    is_doomsday = False
                                    for pattern in self.doomsday_patterns:
                                        if pattern.search(clean_title):
                                            is_doomsday = True
                                            break
                                    
                                    if is_doomsday:
                                        print(f"\n💀 [BLACK SWAN DETECTED - RAW FEED] {clean_title}", flush=True)
                                        
                                        # KÍCH HOẠT QUYỀN LỰC CƯỠNG CHẾ VẬT LÝ
                                        await self.execute_hard_kill(f"Thiên Nga Đen Lõi 2: {clean_title}")
                                        
                                        self.panic_defcon_expires = time.time() + 1800
                                        self.current_defcon = 1
                                        await self.broadcast_defcon(1, f"TIN SỐC KHẨN CẤP: {clean_title}")
                                    else:
                                        sys.stdout.write(f"\r📰 [LÕI 2] Đang quét: {clean_title[:50]}...   ")
                                        sys.stdout.flush()
            except Exception:
                pass
                
            await asyncio.sleep(10)

    async def run_radar(self):
        await self.initialize()
        await asyncio.gather(
            self.task_scheduled_storm(),
            self.task_unscheduled_black_swan()
        )

async def main():
    sentinel = MacroSentinelAsync()
    try:
        await sentinel.run_radar()
    except KeyboardInterrupt:
        print("\n🛑 Tắt Trạm Gác Vĩ Mô.", flush=True)
    finally:
        if sentinel.pool:
            await sentinel.pool.close()

if __name__ == "__main__":
    asyncio.run(main())
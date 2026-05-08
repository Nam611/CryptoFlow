import os
import asyncio
import aiohttp
from dotenv import load_dotenv

# =====================================================================
# 🌌 THE QUANTUM POSTMAN (V18.6 TITANIUM - PURE ASYNC)
# Kỷ luật Kiến trúc:
# 1. Zero-Thread: Trở thành Async Native, không dùng to_thread.
# 2. Asyncio Queue: Băng chuyền lượng tử, hấp thụ bão tin nhắn.
# 3. Smart Rate-Limit: Tự động sleep khi dính 429, không rớt đạn.
# =====================================================================
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip().strip('"').strip("'")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip().strip('"').strip("'")

_telegram_queue = None
_telegram_task = None
_session = None

async def _telegram_worker():
    """Sát thủ chạy ngầm: Tuần tự hút đạn từ Queue và bắn đi."""
    global _session
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    timeout = aiohttp.ClientTimeout(total=3.0)
    
    # Khởi tạo Session duy nhất bên trong luồng Async
    _session = aiohttp.ClientSession(timeout=timeout)
    
    try:
        while True:
            payload = await _telegram_queue.get()
            try:
                async with _session.post(url, json=payload) as response:
                    if response.status != 200:
                        text = await response.text()
                        print(f"❌ [Telegram LỖI] HTTP {response.status}: {text}", flush=True)
                        
                        # 🚨 KỶ LUẬT RATE LIMIT 429
                        if response.status == 429:
                            try:
                                json_res = await response.json()
                                retry_after = json_res.get("parameters", {}).get("retry_after", 1.0)
                            except:
                                retry_after = 2.0
                            print(f"⚠️ [Telegram 429] Nóng nòng súng! Làm nguội {retry_after}s...", flush=True)
                            await asyncio.sleep(retry_after)
                            
            except Exception as e:
                print(f"❌ [Telegram MẠNG]: Đứt kết nối -> {e}", flush=True)
            finally:
                _telegram_queue.task_done()
    finally:
        if _session and not _session.closed:
            await _session.close()

async def send_telegram_alert(message: str, thread_id: str = None):
    """
    🚀 KHẨU PHÁO BÓNG MA (ASYNC NATIVE):
    Chỉ việc quăng đạn vào Queue trong 0.00001 giây và rời đi.
    """
    if not BOT_TOKEN or not CHAT_ID: 
        return

    global _telegram_queue, _telegram_task
    
    # Khởi tạo Băng chuyền 1 lần duy nhất
    if _telegram_queue is None:
        _telegram_queue = asyncio.Queue(maxsize=100)
        _telegram_task = asyncio.create_task(_telegram_worker())

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }
    
    if thread_id:
        try: payload["message_thread_id"] = int(thread_id)
        except: pass

    try:
        _telegram_queue.put_nowait(payload)
    except asyncio.QueueFull:
        print("⚠️ [Telegram CẢNH BÁO] Băng chuyền đầy! Hủy tin để cứu RAM.", flush=True)
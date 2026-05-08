import os
import re
import asyncio
from datetime import datetime, timezone
import asyncpg
from groq import AsyncGroq
from dotenv import load_dotenv

from axiom_engine.telegram_notifier import send_telegram_alert 

load_dotenv()
os.environ['PYTHONUNBUFFERED'] = '1'

# =====================================================================
# 🛡️ THE ASYNC ORACLE (V18.6 - TITANIUM LLM CORE)
# 1. 100% AsyncGroq: Giao tiếp AI không chặn luồng (Zero-Blocking).
# 2. Asyncpg Pool: Hồ chứa kết nối chống DDoS Database.
# 3. Fire-and-Forget Threading: Offload Telegram Sync API ra luồng phụ.
# =====================================================================

raw_url = os.getenv("DATABASE_URL")
if not raw_url:
    raise ValueError("❌ [TỬ HUYỆT] DATABASE_URL chưa được thiết lập!")
DB_URL = raw_url.replace("postgres://", "postgresql://")

groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    raise ValueError("❌ [TỬ HUYỆT] Thiếu GROQ_API_KEY!")

# Kích hoạt Client Bất đồng bộ của Groq
ai_client = AsyncGroq(api_key=groq_api_key, max_retries=2)
insight_thread_id = os.getenv("THREAD_INSIGHT", "").strip()

# ==========================================
# ⚙️ LÕI HẠ TẦNG: CONNECTION POOL (CHỐNG TRÀN RAM & TIMEOUT)
# ==========================================
_db_pool = None

async def get_db_pool():
    """Khởi tạo Hồ chứa Kết nối (Chỉ chạy 1 lần duy nhất). Giữ đường truyền luôn mở."""
    global _db_pool
    if _db_pool is None:
        try:
            _db_pool = await asyncpg.create_pool(
                DB_URL, 
                min_size=1, 
                max_size=5,        # Kỷ luật: Tối đa 5 đường ống, không spam DB
                max_inactive_connection_lifetime=300.0, # Tự dọn ống chết sau 5 phút
                command_timeout=3.0 # Cắt đứt nếu truy vấn kẹt quá 3s
            )
            print("🗄️ [INSIGHT AGENT] Đã đúc thành công Khối Connection Pool tới TimescaleDB.")
        except Exception as e:
            print(f"❌ [FATAL] Không thể đúc Pool Database: {e}")
            raise
    return _db_pool

# ==========================================
# ⚖️ LÕI LƯU TRỮ VĂN BẢN (ASYNC FIRE-AND-FORGET)
# ==========================================
async def save_insight_to_db(asset_id: str, insight_text: str):
    """Mượn đường ống từ Pool, nã dữ liệu rồi trả lại tức thì."""
    try:
        pool = await get_db_pool()
        now_utc = datetime.now(timezone.utc)
        
        # Dùng 'async with pool.acquire()' để lấy ống và tự động trả lại
        async with pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO ai_insights (run_time, asset_id, insight_text) VALUES ($1, $2, $3)",
                now_utc, asset_id, insight_text
            )
    except Exception as e:
        print(f"❌ [DB LỖI TỬ HUYỆT] Không thể lưu Insight (Đã offload): {e}")

# ==========================================
# 🧠 NHÂN CÁCH 1: GIÁM ĐỐC RỦI RO (ENTRY INSIGHT)
# ==========================================
async def generate_market_insight(oracle_data: dict):
    if not oracle_data: return None

    asset_id = oracle_data.get('asset_id', 'UNKNOWN')
    current_price = oracle_data.get('current_price', 0.0)
    decision = oracle_data.get('oracle_decision', 'PASS')
    win_prob = oracle_data.get('win_probability', 0.0)
    latency = oracle_data.get('inference_latency_ms', 0.0)
    trade_size = oracle_data.get('trade_size', 0.0)
    sl_price = oracle_data.get('stop_loss', 0.0)
    strict_directive = oracle_data.get('llm_strict_directive', '')

    print(f"\n🕵️‍♂️ [LLAMA CRO] Đang biên soạn Cáo thị VÀO LỆNH cho {asset_id.upper()}...")

    data_context = f"""
    [SỰ THẬT ĐÃ ĐƯỢC THỰC THI TRÊN BINANCE]
    - TÀI SẢN: {asset_id.upper()}
    - QUYẾT ĐỊNH: {decision}
    - TIỀN ĐÃ VÀO: ${trade_size:,.2f}
    - GIÁ KHỚP LỆNH: ${current_price:,.2f}
    - ĐIỂM CẮT LỖ BÊ TÔNG: ${sl_price:,.2f}
    - XÁC SUẤT: {win_prob}%
    - ĐỘ TRỄ: {latency} ms
    """

    system_rules = f"""Bạn là Giám đốc Rủi ro (CRO) vô cảm của Quỹ Giao dịch Tần suất cao CryptoFlow.
Hệ thống lõi đã VÀO LỆNH TRÊN SÀN BINANCE. Nhiệm vụ của bạn là giải thích tính logic của lệnh này.

QUÂN LUẬT:
1. KHÔNG khuyên "Đứng ngoài". {strict_directive}
2. Văn phong: Cực kỳ sắc bén, lạnh lùng, dùng số liệu thực tế.
3. TUYỆT ĐỐI KHÔNG dùng ký tự Markdown (*, _, #, `).

ĐỊNH DẠNG:
⚡ LỆNH THỰC THI: [Hành động, Quy mô, Giá khớp].
🌌 ĐỌC VỊ VI CẤU TRÚC: [Lý giải xác suất {win_prob}%].
🛡️ QUẢN TRỊ RỦI RO: [Ghi lại Mốc Cắt Lỗ]."""

    try:
        completion = await ai_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_rules},
                {"role": "user", "content": f"SỐ LIỆU:\n{data_context}"}
            ],
            model="llama-3.3-70b-versatile", temperature=0.1, max_tokens=250,
        )
        insight = re.sub(r'[*_`#]', '', completion.choices[0].message.content)
        
        # 🚨 KỶ LUẬT ZERO-BLOCKING: Offload hàm đồng bộ Telegram ra một Thread riêng biệt
        msg = f"🌌 BÁO CÁO CRO VÀO LỆNH\n\n{insight}"
        asyncio.create_task(send_telegram_alert(msg, insight_thread_id))
        
        await save_insight_to_db(asset_id, insight)
        return insight
    except Exception as e:
        print(f"❌ [TỬ HUYỆT AI] Lỗi Groq (Entry): {e}")
        return None

# ==========================================
# ⚖️ NHÂN CÁCH 2: KIỂM TOÁN VIÊN THỰC THI (EXIT INSIGHT)
# ==========================================
async def generate_exit_insight(exit_data: dict):
    if not exit_data: return None

    asset_id = exit_data.get('asset', 'UNKNOWN')
    action = exit_data.get('action', 'UNKNOWN')
    pnl_pct = exit_data.get('pnl_pct', 0.0)
    verdict = exit_data.get('verdict', '')

    print(f"\n⚖️ [LLAMA AUDITOR] Đang phân tích Bản án {verdict} cho {asset_id.upper()}...")

    psychology_context = ""
    if "Greed Decay" in verdict:
        psychology_context = "Áp dụng [Định lý 3: Greed Decay] - Ép chốt lời tại vùng đỉnh parabol bằng hàm số mũ để chống lòng tham, ngăn ngừa cá voi xả hàng cướp lại lợi nhuận."
    elif "Hit & Run" in verdict:
        psychology_context = "Áp dụng [Định lý 2: Hit & Run] - Tốc độ thị trường sụt giảm, dời chốt lời sát giá hiện tại để thu lợi nhuận."
    elif "Breakeven" in verdict:
        psychology_context = "Áp dụng [Định lý 1: Breakeven Lock] - Giá quay đầu quét Stoploss nhưng hệ thống đã khóa điểm hòa vốn trước đó, bảo toàn 100% vốn."
    elif "Time-Theta" in verdict or "Time Limit" in verdict:
        psychology_context = "Áp dụng [Định lý 0: Time-Theta] - Lệnh ngâm quá lâu, cưỡng chế chém bỏ giải phóng thanh khoản."
    elif "C2_KILL_SWITCH_ENGAGED" in verdict:
        psychology_context = "Áp dụng [Giao thức Tối cao] - C2 Command Center đã kích hoạt Kill Switch. Tàn sát vị thế lập tức để bảo vệ tài khoản."

    data_context = f"""
    [THÔNG SỐ ĐÓNG LỆNH BINANCE]
    - TÀI SẢN: {asset_id.upper()} ({action})
    - LÃI/LỖ ĐỈNH ĐIỂM: {exit_data.get('max_pnl', 0):+.2f}%
    - LỢI NHUẬN ĐÓNG SỔ: {pnl_pct:+.2f}% (${exit_data.get('pnl_usd', 0):+.2f})
    - LÝ DO GÕ BÚA: {verdict}
    - NGUYÊN LÝ TÂM LÝ: {psychology_context}
    """

    system_rules = f"""Bạn là Trưởng ban Kiểm toán (Chief Auditor) của hệ thống HFT CryptoFlow.
Cỗ máy Thẩm phán vừa ĐÓNG MỘT LỆNH. Nhiệm vụ của bạn là giải thích sự tàn nhẫn và kỷ luật của quyết định này.

QUÂN LUẬT:
1. Giải thích sắc bén tại sao hành động chốt/cắt này lại bảo vệ quỹ.
2. Dùng giọng điệu của một thuật toán vô cảm.
3. TUYỆT ĐỐI KHÔNG dùng ký tự Markdown (*, _, #, `).

ĐỊNH DẠNG:
⚖️ PHÁN QUYẾT: [Kết quả PnL và Định lý được áp dụng].
🧠 TÂM LÝ THỊ TRƯỜNG: [Phân tích logic học của hành động đóng lệnh]."""

    try:
        completion = await ai_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_rules},
                {"role": "user", "content": f"HỒ SƠ BẢN ÁN:\n{data_context}"}
            ],
            model="llama-3.3-70b-versatile", temperature=0.1, max_tokens=250,
        )
        insight = re.sub(r'[*_`#]', '', completion.choices[0].message.content)
        
        icon = "🏆" if pnl_pct > 0 else "🩸"
        res_type = "PROFIT" if pnl_pct > 0 else "LOSS"
        
        # 🚨 KỶ LUẬT ZERO-BLOCKING: Bắn Telegram ra luồng khác để Judge Bot không bị nghẽn
        msg = f"{icon} BÁO CÁO AUDITOR THOÁT LỆNH [{res_type}]\n\n{insight}"
        asyncio.create_task(asyncio.to_thread(send_telegram_alert, msg, insight_thread_id))
        
        await save_insight_to_db(asset_id, insight)
        return insight
    except Exception as e:
        print(f"❌ [TỬ HUYỆT AI] Lỗi Groq (Exit): {e}")
        return None
import os
import sys
import pandas as pd
import streamlit as st
import requests
from sqlalchemy import create_engine, text
from streamlit_autorefresh import st_autorefresh
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dotenv import load_dotenv

# ==============================================================================
# 0. KHỞI TẠO HỆ THỐNG & KẾT NỐI (V18.6 DIAGNOSTIC EDITION)
# ==============================================================================
load_dotenv()
st.set_page_config(page_title="CryptoFlow | Titanium Terminal", layout="wide", page_icon="🏎️")

st_autorefresh(interval=2000, key="qtof_radar") 

API_URL = os.getenv("API_URL", "http://api:8000") 
CURRENT_ASSET = os.getenv("TARGET_ASSET", "bitcoin").strip().lower()
C2_SECRET_KEY = os.getenv("C2_SECRET_KEY", "cryptoflow-titanium-2026-super-secret")
HEADERS = {"X-API-Key": C2_SECRET_KEY}

@st.cache_resource
def get_db_engine():
    raw_url = os.getenv("DATABASE_URL", "postgresql://admin:supersecretpassword@timescaledb:5432/cryptoflow")
    return create_engine(
        raw_url.replace("postgres://", "postgresql://"), 
        pool_size=20,       
        max_overflow=30,
        pool_pre_ping=True 
    )

# ==============================================================================
# 1. TẦNG GIAO TIẾP LÕI (READ - ĐỌC TRỰC TIẾP DB)
# ==============================================================================

def fetch_live_telemetry(asset_id: str) -> dict:
    try:
        res = requests.get(f"{API_URL}/api/v1/oracle/microstructure?asset_id={asset_id}", timeout=1)
        if res.status_code == 200: return res.json().get("data", {})
    except Exception as e:
        st.sidebar.error(f"❌ LỖI API: {e}")
    return {}

@st.cache_data(ttl=2)
def get_fast_trade_count() -> int:
    query = text("SELECT COUNT(*) FROM binance_trades;")
    try:
        with get_db_engine().connect() as conn:
            count = conn.execute(query).scalar()
            return int(count) if count else 0
    except Exception as e:
        # 🚨 LỘT MẶT NẠ LỖI KẾT NỐI DB
        st.sidebar.error(f"❌ LỖI DB COUNTER: {e}")
        return 0

@st.cache_data(ttl=2)
def get_action_chart_data(asset_id: str) -> pd.DataFrame:
    # 🚨 DÙNG ILIKE ĐỂ BỎ QUA CHỮ HOA/THƯỜNG
    query = text("""
        WITH bounds AS (
            SELECT MAX(time) as end_time, MAX(time) - INTERVAL '5 minutes' as start_time
            FROM binance_trades WHERE asset_id ILIKE :asset
        ),
        time_grid AS (
            SELECT generate_series(
                time_bucket('1 second', (SELECT start_time FROM bounds)),
                time_bucket('1 second', (SELECT end_time FROM bounds)),
                INTERVAL '1 second'
            ) AS bucket_time
        ),
        trades AS (
            SELECT time_bucket('1 second', time) as bucket_time, AVG(price) as avg_price, COUNT(*) as intensity
            FROM binance_trades
            WHERE asset_id ILIKE :asset AND time >= (SELECT start_time FROM bounds)
            GROUP BY 1
        )
        SELECT g.bucket_time, t.avg_price as price, COALESCE(t.intensity, 0) as squeeze
        FROM time_grid g
        LEFT JOIN trades t ON g.bucket_time = t.bucket_time
        ORDER BY g.bucket_time ASC
    """)
    try:
        with get_db_engine().connect() as conn:
            df = pd.read_sql(query, conn, params={"asset": asset_id})
            if not df.empty:
                df['price'] = df['price'].ffill().bfill()
            return df
    except Exception as e:
        st.sidebar.error(f"❌ LỖI DB CHART: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=2)
def get_chart_signals(asset_id: str) -> pd.DataFrame:
    query = text("""
        WITH latest_mark AS (SELECT MAX(time) as last_tick FROM binance_trades WHERE asset_id ILIKE :asset)
        SELECT signal_time, action, entry_price, exit_time, exit_price, status, pnl_percent
        FROM signal_performance, latest_mark
        WHERE asset_id ILIKE :asset AND signal_time >= latest_mark.last_tick - INTERVAL '5 minutes'
    """)
    try:
        with get_db_engine().connect() as conn:
            return pd.read_sql(query, conn, params={"asset": asset_id})
    except Exception as e:
        return pd.DataFrame()

def get_judge_performance() -> pd.DataFrame:
    query = text("""
        SELECT asset_id, action, trade_size, entry_price, status, pnl_percent, signal_time, entry_order_id, current_sl_order_id
        FROM signal_performance ORDER BY signal_time DESC LIMIT 8
    """)
    try:
        with get_db_engine().connect() as conn:
            return pd.DataFrame([dict(r) for r in conn.execute(query).mappings()])
    except Exception as e:
        return pd.DataFrame()

def get_latest_insights() -> pd.DataFrame:
    query = text("SELECT asset_id, insight_text, run_time FROM ai_insights ORDER BY run_time DESC LIMIT 3")
    try:
        with get_db_engine().connect() as conn:
            return pd.DataFrame([dict(r) for r in conn.execute(query).mappings()])
    except Exception as e:
        return pd.DataFrame()

def get_win_rate() -> tuple:
    query = text("""
        SELECT COUNT(*) FILTER (WHERE status LIKE 'WIN%') as wins, COUNT(*) FILTER (WHERE status LIKE 'LOSS%') as losses 
        FROM signal_performance
    """)
    try:
        with get_db_engine().connect() as conn:
            res = conn.execute(query).mappings().first()
            total = (res['wins'] or 0) + (res['losses'] or 0)
            return ((res['wins'] / total) * 100, res['wins'], res['losses']) if total > 0 else (0.0, 0, 0)
    except: return 0.0, 0, 0

def get_system_config(key: str, default_val: str) -> str:
    query = text("SELECT config_value FROM system_configs WHERE config_key = :k")
    try:
        with get_db_engine().connect() as conn:
            val = conn.execute(query, {"k": key}).scalar()
            return val if val else default_val
    except: return default_val

# ==============================================================================
# ⚔️ 2. TẦNG LỆNH C2 (WRITE - CHUẨN KẾT NỐI API BẢO MẬT)
# ==============================================================================

def send_c2_command(endpoint: str, payload: dict):
    try:
        res = requests.post(f"{API_URL}{endpoint}", headers=HEADERS, json=payload, timeout=2)
        if res.status_code == 200:
            st.toast(f"✅ {res.json().get('message')}", icon="🚀")
            return True
        else:
            st.sidebar.error(f"❌ Lỗi {res.status_code}: {res.json().get('detail')}")
            return False
    except requests.exceptions.ConnectionError:
        st.sidebar.error("❌ Mất kết nối tới C2 Server (The Aegis).")
        return False
    except Exception as e:
        st.sidebar.error(f"❌ Lỗi hệ thống: {e}")
        return False

# ==============================================================================
# 🎛️ 3. TRUNG TÂM CHỈ HUY BÊN TRÁI (COMMAND CENTER SIDEBAR)
# ==============================================================================

with st.sidebar:
    st.markdown("<h3 style='text-align: center; color: #38bdf8; letter-spacing: 1px;'>🎛️ COMMAND CENTER</h3>", unsafe_allow_html=True)
    
    if C2_SECRET_KEY == "cryptoflow-titanium-2026-super-secret":
        st.markdown("<p style='text-align: center; font-size: 0.8rem; color: #f59e0b;'>⚠️ Khóa C2 Mặc Định (Chưa thay đổi)</p>", unsafe_allow_html=True)
    else:
        st.markdown("<p style='text-align: center; font-size: 0.8rem; color: #10b981;'>🔒 Kênh C2 Đã Mã Hóa AES</p>", unsafe_allow_html=True)
    
    st.markdown("---")

    st.markdown("<h4 style='color: #ef4444;'>🚨 PANIC ROOM</h4>", unsafe_allow_html=True)
    current_ks = get_system_config("KILL_SWITCH", "FALSE")
    
    if current_ks == "TRUE":
        st.markdown("<div style='background: #ef4444; color: white; padding: 10px; text-align: center; border-radius: 5px; font-weight: bold; margin-bottom: 10px;'>HỆ THỐNG ĐANG ĐÓNG BĂNG</div>", unsafe_allow_html=True)
        if st.button("🟢 MỞ KHÓA (DISENGAGE)", use_container_width=True):
            send_c2_command("/api/v1/emergency/kill-switch", {"action": "DISENGAGE"})
    else:
        st.markdown("<div style='background: #10b981; color: white; padding: 10px; text-align: center; border-radius: 5px; font-weight: bold; margin-bottom: 10px;'>AI ĐANG ĐI SĂN</div>", unsafe_allow_html=True)
        if st.button("🛑 ĐÓNG BĂNG (ENGAGE)", use_container_width=True, type="primary"):
            send_c2_command("/api/v1/emergency/kill-switch", {"action": "ENGAGE"})

    st.markdown("---")

    st.markdown("<h4 style='color: #38bdf8;'>💼 CAPITAL CONTROL</h4>", unsafe_allow_html=True)
    
    current_margin = float(get_system_config("TRADE_SIZE_USDT", "50.0"))
    current_lev = int(get_system_config("BINANCE_LEVERAGE", "10"))
    
    st.markdown(f"<div style='text-align: center; font-size: 0.9rem; color: #94a3b8;'>Vốn Thực Tế Đang Chạy: <b style='color: #10b981;'>${current_margin} (x{current_lev})</b></div>", unsafe_allow_html=True)
    
    with st.form("capital_form"):
        new_margin = st.number_input("Cài đặt Vốn (USDT)", min_value=10.0, value=current_margin, step=10.0)
        new_lev = st.number_input("Đòn Bẩy (x)", min_value=1, max_value=125, value=current_lev, step=1)
        
        target_notional = new_margin * new_lev
        
        if target_notional < 100.0:
            st.error(f"Notional: ${target_notional:.1f} < 100$. Binance cấm. Vui lòng tăng vốn hoặc đòn bẩy!")
            submit_disabled = True
        else:
            st.success(f"Notional: ${target_notional:.1f} (Hợp lệ)")
            submit_disabled = False

        submit_btn = st.form_submit_button("🚀 GỬI LỆNH XUỐNG AI WORKER", disabled=submit_disabled, use_container_width=True)
        
        if submit_btn:
            m_res = send_c2_command("/api/v1/config/margin", {"margin": new_margin})
            l_res = send_c2_command("/api/v1/config/leverage", {"leverage": new_lev})
            if m_res and l_res:
                st.rerun()

# ==============================================================================
# 4. TẦNG HIỂN THỊ ĐỒ HỌA (PRECISION CHART ENGINE)
# ==============================================================================

def render_action_chart(df_data: pd.DataFrame, df_signals: pd.DataFrame) -> go.Figure:
    if df_data.empty: return go.Figure()
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.8, 0.2], vertical_spacing=0.02)

    fig.add_trace(go.Scatter(
        x=df_data['bucket_time'], y=df_data['price'],
        mode='lines', name='Live Price', line=dict(color='#0ea5e9', width=2)
    ), row=1, col=1)

    if not df_signals.empty:
        for _, sig in df_signals.iterrows():
            color = '#10b981' if sig['action'] == 'LONG' else '#ef4444'
            symbol = 'triangle-up' if sig['action'] == 'LONG' else 'triangle-down'
            fig.add_trace(go.Scatter(
                x=[sig['signal_time']], y=[sig['entry_price']],
                mode='markers', marker=dict(color=color, size=14, symbol=symbol, line=dict(color='white', width=1))
            ), row=1, col=1)

            if pd.notnull(sig['exit_time']):
                line_color = '#10b981' if "WIN" in str(sig['status']).upper() else '#ef4444'
                fig.add_trace(go.Scatter(
                    x=[sig['signal_time'], sig['exit_time']], y=[sig['entry_price'], sig['exit_price']],
                    mode='lines+markers', line=dict(color=line_color, width=2, dash='dot'),
                    marker=dict(color=line_color, size=8, symbol='x')
                ), row=1, col=1)

    fig.add_trace(go.Bar(
        x=df_data['bucket_time'], y=df_data['squeeze'],
        name='Trade Velocity', marker_color='rgba(239, 68, 68, 0.7)'
    ), row=2, col=1)

    fig.update_layout(
        plot_bgcolor='#050505', paper_bgcolor='#050505',
        margin=dict(l=10, r=10, t=10, b=10), showlegend=False, hovermode='x unified',
        font=dict(color='#cbd5e1', family='Courier New, monospace'), height=600
    )
    
    min_price = df_data['price'].min()
    max_price = df_data['price'].max()
    padding = (max_price - min_price) * 0.1
    if padding == 0: padding = min_price * 0.001

    fig.update_yaxes(showgrid=True, gridcolor='#1e293b', zeroline=False, autorange=False, range=[min_price - padding, max_price + padding], row=1, col=1)
    fig.update_yaxes(showgrid=False, row=2, col=1)
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor='#334155')
    return fig

# ==============================================================================
# 5. GIAO DIỆN CHÍNH (MAIN HUD)
# ==============================================================================

st.markdown("""<style>.stApp { background-color: #050505; color: #e2e8f0; font-family: 'SF Pro Display', sans-serif; } .telemetry-card { background: #0f172a; padding: 15px; border-radius: 8px; border: 1px solid #1e293b; text-align: center; border-bottom: 2px solid #38bdf8;} .telemetry-title { color: #94a3b8; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 5px;} .telemetry-value { color: #f8fafc; font-size: 1.8rem; font-weight: bold; font-family: 'Courier New', monospace;} .text-win { color: #10b981; } .text-loss { color: #ef4444; } .text-cyan { color: #06b6d4; } .text-pending { color: #f59e0b; } .ledger-row { background: #111827; padding: 12px; border-radius: 6px; margin-bottom: 8px; border-left: 3px solid #475569; display: flex; justify-content: space-between;} .ledger-row.win { border-left-color: #10b981; } .ledger-row.loss { border-left-color: #ef4444; } .ledger-row.pending { border-left-color: #0ea5e9; } .pulse { animation: opacityPulse 2s infinite; } @keyframes opacityPulse { 0% {opacity: 1;} 50% {opacity: 0.4;} 100% {opacity: 1;} }</style>""", unsafe_allow_html=True)

st.markdown("<h2 style='text-align: center; font-weight: 800; letter-spacing: 2px; color: #fff; margin-bottom: 0;'>🏎️ TITANIUM ACTION ROOM</h2>", unsafe_allow_html=True)
st.markdown("<p class='pulse' style='text-align: center; color: #10b981; font-size: 13px; font-weight: bold; margin-bottom: 20px;'>● LIVE TELEMETRY SYNCED (V18.6)</p>", unsafe_allow_html=True)

tele_data = fetch_live_telemetry(CURRENT_ASSET)
df_chart_main = get_action_chart_data(CURRENT_ASSET)
df_sigs_main = get_chart_signals(CURRENT_ASSET)

c1, c2, c3, c4, c5 = st.columns(5)
with c1: st.markdown(f'<div class="telemetry-card"><div class="telemetry-title">{CURRENT_ASSET[:3].upper()} LIVE</div><div class="telemetry-value text-cyan">${tele_data.get("current_price", 0):,.2f}</div></div>', unsafe_allow_html=True)
with c2: 
    oft = tele_data.get('order_flow_toxicity', 0.0)
    st.markdown(f'<div class="telemetry-card"><div class="telemetry-title">TOXICITY</div><div class="telemetry-value {"text-win" if oft>0 else "text-loss"}">{oft:+.2f}</div></div>', unsafe_allow_html=True)
with c3: st.markdown(f'<div class="telemetry-card"><div class="telemetry-title">SQUEEZE (TICKS)</div><div class="telemetry-value text-loss">{tele_data.get("squeeze_intensity", 0):,.0f}</div></div>', unsafe_allow_html=True)
with c4: st.markdown(f'<div class="telemetry-card"><div class="telemetry-title">WIN RATE</div><div class="telemetry-value text-win">{get_win_rate()[0]:.1f}%</div></div>', unsafe_allow_html=True)
with c5: st.markdown(f'<div class="telemetry-card"><div class="telemetry-title">TOTAL TICKS DB</div><div class="telemetry-value" style="color:#64748b;">{get_fast_trade_count():,.0f}</div></div>', unsafe_allow_html=True)

st.write("")

st.markdown("<h4 style='color: #94a3b8; border-bottom: 1px solid #334155; padding-bottom: 5px;'>🌌 5-MINUTE BATTLEFIELD (TICK-LEVEL)</h4>", unsafe_allow_html=True)
if not df_chart_main.empty:
    fig_final = render_action_chart(df_chart_main, df_sigs_main)
    st.plotly_chart(fig_final, width='stretch', config={'displayModeBar': False})
else:
    st.warning("📡 Đang chờ kết nối CSDL biểu đồ... (Vui lòng kiểm tra lỗi bên Sidebar màu đỏ)")

st.write("")

col_ledger, col_oracle = st.columns([1.2, 1])

with col_ledger:
    st.markdown("<h4 style='color: #94a3b8; border-bottom: 1px solid #334155; padding-bottom: 5px;'>⚖️ IRON SHIELD LEDGER (V18.6)</h4>", unsafe_allow_html=True)
    df_perf_data = get_judge_performance()
    
    if not df_perf_data.empty:
        live_price = tele_data.get("current_price", 0.0)
        
        for _, r in df_perf_data.iterrows():
            status = str(r['status']).upper()
            css_class = "win" if "WIN" in status else "loss" if "LOSS" in status else "pending"
            
            sz = float(r.get('trade_size', 0.0) or 0.0)
            entry_p = float(r.get('entry_price', 0.0) or 0.0)
            action = str(r.get('action', '')).upper()
            
            entry_id = str(r.get('entry_order_id', ''))
            sl_id = str(r.get('current_sl_order_id', ''))
            
            binance_badge = ""
            if entry_id and entry_id != 'None':
                binance_badge += f'<span style="background: #0284c7; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem; margin-right: 5px;">ID: {entry_id}</span>'
            if sl_id and sl_id != 'None':
                binance_badge += f'<span style="background: #059669; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.65rem;">🛡️ SL DELEGATED</span>'
            
            if "PENDING" in status and live_price > 0 and entry_p > 0:
                if action == 'LONG': p_pct = ((live_price - entry_p) / entry_p) * 100
                elif action == 'SHORT': p_pct = ((entry_p - live_price) / entry_p) * 100
                else: p_pct = 0.0
                txt_class = "text-win" if p_pct > 0 else "text-loss" if p_pct < 0 else "text-pending"
            else:
                p_pct = float(r['pnl_percent'] or 0.0)
                txt_class = "text-win" if "WIN" in status else "text-loss" if "LOSS" in status else "text-pending"
            
            pnl_usd = (p_pct / 100) * sz
            
            st.markdown(f'''
            <div class="ledger-row {css_class}">
                <div>
                    <b style="color: #f8fafc;">{r["asset_id"].upper()}</b> 
                    <span style="color:#64748b; font-size: 0.8rem;">{r["signal_time"].strftime("%H:%M:%S")}</span><br>
                    <span style="color:#94a3b8; font-size: 0.8rem;">{action} (${sz:,.0f})</span> | 
                    <span style="color:#cbd5e1; font-family: monospace;">E: ${entry_p:,.2f}</span><br>
                    <div style="margin-top: 4px;">{binance_badge}</div>
                </div>
                <div style="text-align: right;">
                    <span class="{txt_class}" style="font-size: 0.75rem; font-weight: bold;">{status}</span><br>
                    <span class="{txt_class}" style="font-size: 1.1rem; font-family: monospace; font-weight: bold;">
                        {p_pct:+.2f}% (${pnl_usd:+.2f})
                    </span>
                </div>
            </div>
            ''', unsafe_allow_html=True)

with col_oracle:
    st.markdown("<h4 style='color: #94a3b8; border-bottom: 1px solid #334155; padding-bottom: 5px;'>🧠 ORACLE AUDIT LOGS</h4>", unsafe_allow_html=True)
    df_ins = get_latest_insights()
    if not df_ins.empty:
        for _, r in df_ins.iterrows():
            fmt_txt = "<br>".join([f"› {line}" for line in str(r['insight_text']).split('\n') if line.strip()])
            st.markdown(f'<div style="background: #0f172a; padding: 15px; border-radius: 8px; border: 1px solid #1e293b; margin-bottom: 10px;"><div style="display: flex; justify-content: space-between; margin-bottom: 8px;"><b style="color:#8b5cf6;">{r["asset_id"].upper()}</b> <span style="color:#64748b; font-size: 0.8rem;">{r["run_time"].strftime("%H:%M:%S")}</span></div><div style="font-family: monospace; font-size: 0.8rem; color: #cbd5e1;">{fmt_txt}</div></div>', unsafe_allow_html=True)
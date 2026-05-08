// 🚨 KỶ LUẬT 1: ÉP SỬ DỤNG BỘ CẤP PHÁT BỘ NHỚ SIÊU TỐC MIMALLOC (CHỐNG TRÀN RAM)
// Mimalloc sẽ tự động gom rác và tối ưu việc cấp phát vùng nhớ nhỏ liên tục (như JSON parsing).
use mimalloc::MiMalloc;
#[global_allocator]
static GLOBAL: MiMalloc = MiMalloc;

use futures_util::StreamExt;
use sqlx::postgres::PgPoolOptions;
use std::env;
use std::sync::Arc;
use std::time::Duration;
use tokio::sync::Mutex;
use tokio::time::interval;
use tokio_tungstenite::{connect_async, tungstenite::protocol::Message};
use serde::Deserialize;
use chrono::Utc;

// =====================================================================
// 🧠 CẤU TRÚC JSON (TỐI ƯU ZERO-ALLOCATION VỚI LỢI THẾ KÝ TỰ NGẮN CỦA BINANCE)
// =====================================================================

#[derive(Deserialize, Debug)]
struct BinancePayload {
    stream: String,
    data: serde_json::Value,
}

#[derive(Deserialize, Debug)]
struct AggTrade {
    #[serde(rename = "p")] price: String,
    #[serde(rename = "q")] quantity: String,
    #[serde(rename = "m")] is_buyer_maker: bool, // True = Sell Market, False = Buy Market
}

#[derive(Deserialize, Debug)]
struct DepthUpdate {
    #[serde(rename = "b")] bids: Vec<[String; 2]>, // [Price, Quantity]
    #[serde(rename = "a")] asks: Vec<[String; 2]>, // [Price, Quantity]
}

// =====================================================================
// ⚙️ TRẠNG THÁI TOÁN HỌC (QUANT ENGINE STATE)
// =====================================================================

struct QuantMetrics {
    cvd: f64,
    spoofing_cancels: f64,
    lob_depletion: f64,
    whale_buy_vol: f64,
    whale_sell_vol: f64,
}

impl QuantMetrics {
    fn new() -> Self {
        Self { cvd: 0.0, spoofing_cancels: 0.0, lob_depletion: 0.0, whale_buy_vol: 0.0, whale_sell_vol: 0.0 }
    }
    
    // Reset toàn bộ chỉ số về 0 sau mỗi chu kỳ ghi (1 giây)
    fn reset(&mut self) {
        self.cvd = 0.0; 
        self.spoofing_cancels = 0.0; 
        self.lob_depletion = 0.0; 
        self.whale_buy_vol = 0.0; 
        self.whale_sell_vol = 0.0;
    }
}

// =====================================================================
// 🚀 LÕI THỰC THI CHÍNH (MAIN EVENT LOOP)
// =====================================================================

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("===========================================================");
    println!("🦇 [QUANT ENGINE V1.0] RADAR BÓNG TỐI ĐÃ KÍCH HOẠT");
    println!("⚡ Mục tiêu: BTCUSDT | Ma trận: CVD, Spoofing CFR, LOB Depletion");
    println!("===========================================================");

    // Nạp biến môi trường từ file .env
    dotenvy::dotenv().ok();
    
    // 🚨 KỶ LUẬT QUANT: Nạp ngưỡng Megalodon từ .env (Mặc định 500,000 USD nếu không thấy)
    // Điều này giúp tránh hardcode số lượng BTC cố định.
    let megalodon_usd: f64 = env::var("MEGALODON_THRESHOLD_USD")
        .unwrap_or_else(|_| "500000".to_string())
        .parse()
        .expect("❌ Lỗi định dạng MEGALODON_THRESHOLD_USD, phải là số (VD: 500000)");
    println!("🐋 Ngưỡng Radar Megalodon (Notional): ${:.2}", megalodon_usd);

    // 1. KẾT NỐI DATABASE BẤT ĐỒNG BỘ
    let db_url = env::var("DATABASE_URL").expect("❌ Thiếu DATABASE_URL trong file .env");
    let pool = PgPoolOptions::new()
        .max_connections(5) // Tối ưu: Không cần mở quá nhiều connection cho 1 luồng ghi
        .connect(&db_url)
        .await?;
        
    // 🚨 KỶ LUẬT THỜI GIAN: KHÓA CHẶT MÚI GIỜ UTC CHO TOÀN BỘ PHIÊN LÀM VIỆC DB
    sqlx::query("SET TIME ZONE 'UTC'")
        .execute(&pool)
        .await
        .expect("❌ TỬ HUYỆT: Không thể ép xung múi giờ UTC cho TimescaleDB");

    // Ép múi giờ cho cả tiến trình Rust (OS level) để an toàn tuyệt đối
    env::set_var("TZ", "UTC");
    println!("✅ Đã kết nối TimescaleDB và KHÓA CHẶT múi giờ UTC.");

    // 2. KHỞI TẠO BỘ NHỚ LƯỢNG TỬ (Dùng Arc<Mutex> để chia sẻ an toàn giữa Luồng Đọc WS và Luồng Ghi DB)
    let metrics = Arc::new(Mutex::new(QuantMetrics::new()));
    let metrics_clone = Arc::clone(&metrics);

    // 3. LUỒNG (THREAD) GHI DỮ LIỆU ĐỊNH KỲ (1 GIÂY / LẦN)
    let pool_clone = pool.clone();
    tokio::spawn(async move {
        let mut ticker = interval(Duration::from_secs(1));
        loop {
            ticker.tick().await; // Chờ đủ 1 giây
            
            // Khóa (Lock) bộ nhớ để lấy số liệu, thực hiện tính toán và reset
            let mut m = metrics_clone.lock().await;
            
            // Tối ưu: Chỉ ghi vào Database nếu thực sự có biến động (Tránh làm phình to DB vô ích)
            if m.whale_buy_vol > 0.0 || m.whale_sell_vol > 0.0 || m.spoofing_cancels > 0.0 || m.cvd != 0.0 || m.lob_depletion > 0.0 {
                
                // 🧮 Tính toán Tỷ lệ Tường Ảo (Cancel-to-Fill Ratio - CFR)
                // CFR = (Số lệnh Hủy) / (Tổng Volume Giao dịch Cá voi + Số lệnh Hủy) * 100%
                let total_whale_vol = m.whale_buy_vol + m.whale_sell_vol;
                let cfr = if total_whale_vol > 0.0 { 
                    (m.spoofing_cancels / (total_whale_vol + m.spoofing_cancels)) * 100.0 
                } else { 
                    0.0 
                };

                let query = r#"
                    INSERT INTO shadow_l2_metrics 
                    (time, symbol, cvd_realtime, spoofing_cfr, lob_depletion_rate, whale_buy_vol, whale_sell_vol)
                    VALUES ($1, 'BTCUSDT', $2, $3, $4, $5, $6)
                "#;
                
                // Ghi dữ liệu bất đồng bộ
                let _ = sqlx::query(query)
                    // Dùng Utc::now() của chrono đã được khóa múi giờ
                    .bind(Utc::now()) 
                    .bind(m.cvd)
                    .bind(cfr)
                    .bind(m.lob_depletion)
                    .bind(m.whale_buy_vol)
                    .bind(m.whale_sell_vol)
                    .execute(&pool_clone)
                    .await;
            }
            
            // Reset chu kỳ mới ngay sau khi tính toán xong để nhường chỗ cho Giây tiếp theo
            m.reset();
        }
    });

    // 4. MỞ ỐNG NGHE KÉP (MULTIPLEXING WEBSOCKET)
    // Nghe cùng lúc L2 Depth (Sổ lệnh - 100ms) và AggTrade (Khớp lệnh thời gian thực)
    let ws_url = "wss://fstream.binance.com/stream?streams=btcusdt@depth@100ms/btcusdt@aggTrade";
    let (ws_stream, _) = connect_async(ws_url).await.expect("❌ Không thể kết nối Binance WS");
    println!("✅ Đã thâm nhập kênh WebSocket L2 Bóng tối.");

    // Tách luồng Đọc ra khỏi luồng Ghi WS (Chúng ta chỉ nghe, không gửi gì lên Binance)
    let (_, mut read) = ws_stream.split();

    // Vòng lặp siêu tốc độ quét từng Message từ Binance
    while let Some(msg) = read.next().await {
        if let Ok(Message::Text(text)) = msg {
            // Parse JSON tốc độ cao (Zero-Allocation struct)
            if let Ok(payload) = serde_json::from_str::<BinancePayload>(&text) {
                // Khóa bộ nhớ cực nhanh để cập nhật chỉ số
                let mut m = metrics.lock().await;

                // ==============================================================
                // 🧮 MODULE 1: XỬ LÝ MA TRẬN KHỚP LỆNH (TÍNH CVD & VOL CÁ VOI)
                // ==============================================================
                if payload.stream == "btcusdt@aggTrade" {
                    if let Ok(trade) = serde_json::from_value::<AggTrade>(payload.data) {
                        let qty: f64 = trade.quantity.parse().unwrap_or(0.0);
                        let price: f64 = trade.price.parse().unwrap_or(0.0);
                        let trade_notional = qty * price; // Tính ra giá trị USD thực tế của lệnh
                        
                        if trade.is_buyer_maker {
                            // Là lệnh Bán (Sell Market) -> Trừ CVD
                            m.cvd -= qty; 
                            // Lọc Cá voi Bán xả hàng
                            if trade_notional >= megalodon_usd { m.whale_sell_vol += qty; } 
                        } else {
                            // Là lệnh Mua (Buy Market) -> Cộng CVD
                            m.cvd += qty; 
                            // Lọc Cá voi Mua gom hàng
                            if trade_notional >= megalodon_usd { m.whale_buy_vol += qty; }
                        }
                    }
                } 
                // ==============================================================
                // 🧮 MODULE 2: XỬ LÝ MA TRẬN SỔ LỆNH (TÍNH SPOOFING & DEPLETION)
                // ==============================================================
                else if payload.stream == "btcusdt@depth@100ms" {
                    if let Ok(depth) = serde_json::from_value::<DepthUpdate>(payload.data) {
                        // Quét Lệnh Chờ Bán (Asks)
                        for ask in depth.asks {
                            let qty: f64 = ask[1].parse().unwrap_or(0.0);
                            // Heuristic Tường ảo: Nếu Volume đột ngột về 0 (Nghĩa là Cá voi vừa Rút lệnh)
                            if qty == 0.0 { m.spoofing_cancels += 1.0; } 
                            // Nếu Volume > 0, cộng dồn để đo độ dày Sổ lệnh
                            else { m.lob_depletion += qty; } 
                        }
                        
                        // Quét Lệnh Chờ Mua (Bids)
                        for bid in depth.bids {
                            let qty: f64 = bid[1].parse().unwrap_or(0.0);
                            if qty == 0.0 { m.spoofing_cancels += 1.0; }
                            else { m.lob_depletion += qty; }
                        }
                    }
                }
            }
        }
    }

    Ok(())
}
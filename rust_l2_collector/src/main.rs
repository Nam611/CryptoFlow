use futures_util::StreamExt;
use rdkafka::producer::{FutureProducer, FutureRecord};
use rdkafka::ClientConfig;
use serde::Deserialize;
use std::env;
use std::time::Duration;
use tokio::time::sleep;
use tokio_tungstenite::{connect_async, tungstenite::protocol::Message};

// 🚨 KÍCH HOẠT ĐỘNG CƠ QUẢN TRỊ RAM CỦA MICROSOFT (Tối đa hóa tốc độ HFT)
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

// ==============================================================================
// 🛡️ ZERO-ALLOCATION STRUCT (KỶ LUẬT BỘ NHỚ TUYỆT ĐỐI)
// Dùng Lifetime <'a> để mượn trực tiếp dữ liệu (Borrowing) từ chuỗi JSON gốc.
// KHÔNG tốn 1 byte nào để cấp phát String mới cho Price và Quantity!
// ==============================================================================
#[derive(Deserialize)]
struct BinanceTrade<'a> {
    #[serde(rename = "E")]
    event_time: u64,
    #[serde(rename = "p")]
    price: &'a str,
    #[serde(rename = "q")]
    quantity: &'a str,
    #[serde(rename = "m")]
    is_buyer_maker: bool,
}

#[tokio::main]
async fn main() {
    println!("============================================================");
    println!("🚀 [CRYPTOFLOW RUST L2 SNIPER V15.1] THE TITANIUM CORE");
    println!("⚡ Kỷ luật: Zero-Allocation | Mimalloc | Auto-Healing | Non-Blocking");
    println!("============================================================");

    let broker = env::var("KAFKA_BROKER").unwrap_or_else(|_| "redpanda:29092".to_string());
    let topic = env::var("KAFKA_TOPIC").unwrap_or_else(|_| "binance_trades".to_string());

    // 1. SÚNG BẮN TỈA KAFKA (THREAD-SAFE & CLONABLE)
    let producer: FutureProducer = ClientConfig::new()
        .set("bootstrap.servers", &broker)
        .set("message.timeout.ms", "5000")
        
        // 🚨 KỶ LUẬT RAM & Ổ CỨNG THEO LỆNH TỔNG CÔNG TRÌNH SƯ:
        .set("queue.buffering.max.kbytes", "10240") // ÉP CHẶT: Chỉ cho phép dùng tối đa 10MB RAM để làm hàng đợi tạm.
        .set("queue.buffering.max.ms", "1")         // Trễ 1ms là phải xả ngay lập tức xuống mạng.
        .set("linger.ms", "0")                      // Không chờ đợi gộp lô (batching) trong RAM.
        
        // Giao toàn bộ gánh nặng lưu trữ cho Ổ cứng thông qua Redpanda
        .create()
        .expect("❌ [CRITICAL] Lỗi khởi tạo Kafka Producer!");

    println!("✅ [KAFKA] Súng đã lên nòng. Topic: [{}]", topic);

    let ws_url = "wss://stream.binance.com:9443/ws/btcusdt@trade";

    // 2. KỶ LUẬT TỰ PHỤC HỒI (AUTO-RECONNECT LOOP)
    loop {
        println!("📡 [RADAR] Đang khóa mục tiêu vào: {}", ws_url);

        let ws_stream = match connect_async(ws_url).await {
            Ok((stream, _)) => stream,
            Err(e) => {
                eprintln!("❌ [WS ERROR] Không thể kết nối Binance: {}. Thử lại sau 2s...", e);
                sleep(Duration::from_secs(2)).await;
                continue; // Lặp lại việc kết nối
            }
        };

        println!("🟢 [SPOT ENGINE] Mạch máu Bitcoin Spot đã thông. RÚT MÁU!");
        let (_, mut read) = ws_stream.split();

        // 3. VÒNG LẶP SINH TỬ (HOT LOOP)
        while let Some(message) = read.next().await {
            match message {
                Ok(Message::Text(text)) => {
                    // Dùng from_str kết hợp Lifetime 'a để mượn (Borrow) thẳng từ &text
                    if let Ok(trade) = serde_json::from_str::<BinanceTrade>(&text) {
                        
                        let trade_side = if trade.is_buyer_maker { "Sell" } else { "Buy" };

                        let payload = format!(
                            r#"{{"asset_id":"bitcoin","timestamp":{},"price":"{}","quantity":"{}","trade_side":"{}"}}"#,
                            trade.event_time, trade.price, trade.quantity, trade_side
                        );

                        // 🚨 FIRE AND FORGET: Bắn vào Kafka mà không bắt luồng WebSocket phải chờ!
                        let record = FutureRecord::to(&topic)
                            .payload(&payload)
                            .key("bitcoin");
                        
                        // Không dùng .await ở đây. Bơm thẳng vào hàng đợi của thư viện C bên dưới rdkafka.
                        let _ = producer.send_result(record);
                    }
                }
                Ok(Message::Ping(_)) | Ok(Message::Pong(_)) => {}
                Ok(Message::Close(_)) => {
                    println!("🛑 [BINANCE] Sàn đã chủ động đóng kết nối!");
                    break; // Phá vỡ vòng lặp đọc để kích hoạt vòng lặp Auto-Reconnect bên ngoài
                }
                Err(e) => {
                    eprintln!("❌ [WS ERROR] Đứt gãy luồng dữ liệu: {}", e);
                    break; // Phá vỡ vòng lặp đọc để Auto-Reconnect
                }
                _ => {}
            }
        }

        // Chống Spam Request nếu sàn Binance ban IP
        println!("⏳ [RECOVERY] Đang tái khởi động kết nối sau 1 giây...");
        sleep(Duration::from_secs(1)).await;
    }
}
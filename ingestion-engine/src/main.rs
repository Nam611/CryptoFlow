mod models;
mod collector;
mod producer;

// 🚀 ĐẶT Ở ĐÂY: Kích hoạt bộ cấp phát RAM siêu tốc độ của Microsoft cho HFT
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

use collector::BinanceStreamer;
use producer::StreamProducer;
use log::{info, warn};
use dotenv::dotenv;

// 🚀 TỐI ƯU TOKIO: Ép xung Multi-thread Runtime cho HFT
#[tokio::main(flavor = "multi_thread", worker_threads = 4)]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // 1. Kích hoạt môi trường
    dotenv().ok();
    env_logger::init();
    
    info!("{}", "=".repeat(50));
    info!("🚀 [CryptoFlow Ingestion] CORE ENGINE BOOT SEQUENCE");
    info!("⚡ Kiến trúc: Zero-Allocation | HFT Optimized");
    info!("{}", "=".repeat(50));

    // 2. Cấu hình linh hoạt
    let brokers = std::env::var("KAFKA_BROKERS")
        .unwrap_or_else(|_| "redpanda:29092".to_string());
        
    let topic = std::env::var("KAFKA_TOPIC")
        .unwrap_or_else(|_| "binance_trades".to_string());

    info!("🔌 Hướng ngắm: Broker [{}] - Topic [{}]", brokers, topic);

    // 3. Lên nòng Động cơ
    let producer = StreamProducer::new(&brokers, &topic);
    let shutdown_signal = tokio::signal::ctrl_c();

    // 4. Vận hành Song song (Lõi WebSocket & Lõi Cảm biến ngắt)
    tokio::select! {
        _ = BinanceStreamer::run(&producer) => {
            warn!("⚠️ Động cơ WebSocket bị thủng lưới và sập!");
        },
        _ = shutdown_signal => {
            warn!("\n🛑 NHẬN TÍN HIỆU SHUTDOWN (SIGINT) TỪ OS!");
        }
    }

    // 🛡️ 5. CHỐT CHẶN SINH TỬ: THỰC SỰ XẢ BỘ ĐỆM
    // Không bao giờ để mất dù chỉ 1 tick giá đang đọng trong RAM
    producer.flush_buffer();

    info!("✅ Hệ thống Rust Ingestion hạ cánh an toàn. Đã ngắt mạch!");
    Ok(())
    
}
use crate::models::{CombinedFuturesPayload, CombinedPayload, FuturesData, NormalizedFutures, NormalizedTrade, TradeSide, NormalizedLiquidation};
use crate::producer::StreamProducer;
use futures_util::{StreamExt, future::join_all}; 
use log::{error, info, warn};
use std::time::{SystemTime, UNIX_EPOCH};
use tokio::time::{sleep, timeout, Duration};
use tokio_tungstenite::{connect_async, tungstenite::protocol::Message};
use url::Url;
use serde::Deserialize;

// 🎯 TỐI ƯU 1: HẰNG SỐ TĨNH (ZERO HEAP ALLOCATION)
const TARGET_ASSET: &str = "bitcoin";
const SPOT_ROUTING_KEY: &str = "bitcoin";
const FUTURES_ROUTING_KEY: &str = "futures_bitcoin";

const SPOT_WS_URL: &str = "wss://stream.binance.com:9443/stream?streams=btcusdt@trade";
const FUTURES_WS_URL: &str = "wss://fstream.binance.com/stream?streams=btcusdt@markPrice/btcusdt@forceOrder";

// 🚨 KỶ LUẬT HFT: Ngưỡng sinh tử của kết nối. Nếu 15 giây không có data -> Mạng đã chết lâm sàng
const SILENT_DROP_TIMEOUT_SECS: u64 = 15;
const HTTP_TIMEOUT_SECS: u64 = 5;

#[derive(Deserialize)]
struct BinanceOiResponse {
    #[serde(rename = "openInterest")]
    open_interest: String,
    time: Option<u64>,
}

pub struct BinanceStreamer;

impl BinanceStreamer {
    pub async fn run(producer: &StreamProducer) {
        info!("{}", "=".repeat(60));
        info!("🚀 [CRYPTOFLOW SNIPER] KÍCH HOẠT LÕI HẤP THỤ BẤT TỬ (V17.0)!");
        info!("⚡ Zero-Allocation | Anti-Silent-Drop | 15s Timeout Reaper");
        info!("{}", "=".repeat(60));
        
        tokio::join!(
            Self::run_spot_engine(producer),
            Self::run_futures_ws_engine(producer),
            Self::run_oi_rest_radar(producer)
        );
    }

    async fn run_spot_engine(producer: &StreamProducer) {
        let url = Url::parse(SPOT_WS_URL).expect("Sai định dạng URL Spot");
        
        loop {
            match connect_async(url.clone()).await {
                Ok((ws_stream, _)) => {
                    info!("✅ [SPOT ENGINE] Mạch máu Bitcoin Spot đã thông.");
                    let (_, mut read) = ws_stream.split();
                    
                    // 🛡️ LƯỠI HÁI THỜI GIAN: Bọc lệnh đọc bằng Timeout
                    loop {
                        match timeout(Duration::from_secs(SILENT_DROP_TIMEOUT_SECS), read.next()).await {
                            Ok(Some(Ok(Message::Text(text)))) => {
                                if let Ok(wrapper) = serde_json::from_str::<CombinedPayload>(&text) {
                                    let trade = wrapper.data;
                                    let price = trade.price.parse().unwrap_or(0.0);
                                    let quantity = trade.quantity.parse().unwrap_or(0.0);
                                    
                                    if price <= 0.0 || quantity <= 0.0 { continue; }

                                    let normalized = NormalizedTrade {
                                        asset_id: TARGET_ASSET, 
                                        price,
                                        quantity,
                                        timestamp: trade.trade_time,
                                        trade_side: if trade.is_buyer_maker { TradeSide::Sell } else { TradeSide::Buy },
                                    };
                                    
                                    if let Ok(payload) = serde_json::to_string(&normalized) {
                                        producer.send_data(SPOT_ROUTING_KEY, &payload).await;
                                    }
                                }
                            }
                            Ok(Some(Ok(Message::Ping(_)))) | Ok(Some(Ok(Message::Pong(_)))) => {
                                // Binance gửi nhịp tim. Tungstenite tự động trả lời. Bỏ qua.
                            }
                            Ok(Some(Ok(Message::Close(_)))) => {
                                warn!("⚠️ [SPOT] Binance chủ động đóng kết nối. Đang reset...");
                                break;
                            }
                            Ok(Some(Err(e))) => {
                                error!("❌ [SPOT LỖI GIAO THỨC] {}. Tái nối mạch!", e);
                                break;
                            }
                            Ok(None) => {
                                error!("❌ [SPOT LỖI LUỒNG] Luồng dữ liệu bị cạn kiệt (EOF).");
                                break;
                            }
                            Err(_) => {
                                // 🚨 CHỐT CHẶN BÓNG ĐÈ (SILENT DEATH KILLED HERE)
                                error!("💀 [SPOT FATAL] SILENT DROP PHÁT HIỆN! 15 giây không có tín hiệu. Cắt cầu dao ép khởi động lại!");
                                break; 
                            }
                            _ => {} 
                        }
                    }
                }
                Err(e) => error!("❌ [SPOT] Lỗi kết nối Socket gốc: {}", e),
            }
            
            warn!("🔄 [SPOT] Chờ 3 giây để khôi phục áp suất mạng...");
            sleep(Duration::from_secs(3)).await; 
        }
    }

    async fn run_futures_ws_engine(producer: &StreamProducer) {
        let url = Url::parse(FUTURES_WS_URL).expect("Sai định dạng URL Futures");
        
        loop {
            match connect_async(url.clone()).await {
                Ok((ws_stream, _)) => {
                    info!("✅ [FUTURES ENGINE] Radar Thanh Lý & MarkPrice đã lên nòng!");
                    let (_, mut read) = ws_stream.split();
                    
                    loop {
                        match timeout(Duration::from_secs(SILENT_DROP_TIMEOUT_SECS), read.next()).await {
                            Ok(Some(Ok(Message::Text(text)))) => {
                                if let Ok(wrapper) = serde_json::from_str::<CombinedFuturesPayload>(&text) {
                                    match wrapper.data {
                                        FuturesData::MarkPrice(mp) => {
                                            let norm = NormalizedFutures {
                                                asset_id: TARGET_ASSET,
                                                open_interest: 0.0,
                                                funding_rate: mp.funding_rate.parse().unwrap_or(0.0),
                                                timestamp: mp.event_time,
                                                event_type: "funding",
                                            };
                                            if let Ok(payload) = serde_json::to_string(&norm) {
                                                producer.send_data(FUTURES_ROUTING_KEY, &payload).await;
                                            }
                                        }
                                        FuturesData::ForceOrder(fo) => {
                                            let price = fo.order.price.parse().unwrap_or(0.0);
                                            let quantity = fo.order.quantity.parse().unwrap_or(0.0);
                                            
                                            if price <= 0.0 || quantity <= 0.0 { continue; }

                                            let norm = NormalizedLiquidation {
                                                asset_id: TARGET_ASSET,
                                                event_type: "liquidation",
                                                side: fo.order.side, 
                                                quantity,
                                                price,
                                                timestamp: fo.event_time,
                                            };
                                            
                                            info!("💥 [LIQUIDATION KILLED] BITCOIN | {:?} BỊ LUỘC | Trị giá: ${:.2}", 
                                                    norm.side, (norm.quantity * norm.price));

                                            if let Ok(payload) = serde_json::to_string(&norm) {
                                                producer.send_data(FUTURES_ROUTING_KEY, &payload).await;
                                            }
                                        }
                                    }
                                }
                            }
                            Ok(Some(Ok(Message::Ping(_)))) | Ok(Some(Ok(Message::Pong(_)))) => {}
                            Ok(Some(Ok(Message::Close(_)))) => { break; }
                            Ok(Some(Err(e))) => {
                                error!("❌ [FUTURES LỖI GIAO THỨC] {}. Reset radar...", e);
                                break;
                            }
                            Ok(None) => { break; }
                            Err(_) => {
                                // 🚨 CHỐT CHẶN BÓNG ĐÈ FUTURES
                                error!("💀 [FUTURES FATAL] SILENT DROP PHÁT HIỆN! 15s im lặng tuyệt đối. Chém đứt luồng kết nối!");
                                break;
                            }
                            _ => {}
                        }
                    }
                }
                Err(e) => error!("❌ [FUTURES] Kết nối thất bại: {}", e),
            }
            sleep(Duration::from_secs(3)).await;
        }
    }

    async fn run_oi_rest_radar(producer: &StreamProducer) {
        info!("📡 [OI RADAR] Radar Open Interest tối ưu hóa RAM kích hoạt!");
        
        // 🛡️ ÉP CHUẨN: Client HTTP bắt buộc phải có giới hạn Timeout, không cho phép treo luồng
        let client = reqwest::Client::builder()
            .timeout(Duration::from_secs(HTTP_TIMEOUT_SECS))
            .build()
            .expect("Không thể tạo HTTP Client");
            
        let symbols = ["BTCUSDT"];

        loop {
            let fetches = symbols.iter().map(|&symbol| {
                let client = &client;
                async move {
                    let url = format!("https://fapi.binance.com/fapi/v1/openInterest?symbol={}", symbol);
                    if let Ok(resp) = client.get(&url).send().await {
                        if let Ok(data) = resp.json::<BinanceOiResponse>().await {
                            let oi_val: f64 = data.open_interest.parse().unwrap_or(0.0);
                            
                            if oi_val > 0.0 {
                                let current_time = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_millis() as u64;
                                let timestamp = data.time.unwrap_or(current_time);

                                return Some(NormalizedFutures {
                                    asset_id: TARGET_ASSET, 
                                    open_interest: oi_val,
                                    funding_rate: 0.0, 
                                    timestamp,
                                    event_type: "oi",
                                });
                            }
                        }
                    }
                    None
                }
            });

            let results = join_all(fetches).await;

            for norm_opt in results {
                if let Some(norm) = norm_opt {
                    if let Ok(payload) = serde_json::to_string(&norm) {
                        producer.send_data(FUTURES_ROUTING_KEY, &payload).await;
                    }
                }
            }
            
            sleep(Duration::from_secs(10)).await;
        }
    }
}
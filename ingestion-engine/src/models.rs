use serde::{Deserialize, Serialize};

// =====================================================================
// 🛡️ PHẦN 1: ĐỊNH DẠNG THÔ TỪ BINANCE (ZERO-FAT PARSING)
// =====================================================================

#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq)]
#[serde(rename_all = "UPPERCASE")]
pub enum TradeSide { Buy, Sell }

#[derive(Debug, Deserialize)]
pub struct BinanceTrade {
    // ĐÃ XÓA `symbol`: Ép Serde bỏ qua việc cấp phát RAM cho mã token
    #[serde(rename = "p")] pub price: String,
    #[serde(rename = "q")] pub quantity: String,
    #[serde(rename = "T")] pub trade_time: i64,
    #[serde(rename = "m")] pub is_buyer_maker: bool,
}

#[derive(Debug, Deserialize)]
pub struct CombinedPayload {
    // ĐÃ XÓA `stream`: Ép Serde bỏ qua việc phân tích tên luồng
    pub data: BinanceTrade, 
}

// --- FUTURES WEBSOCKET ---
#[derive(Debug, Deserialize)]
pub struct BinanceMarkPrice {
    // ĐÃ XÓA `symbol`
    #[serde(rename = "r")] pub funding_rate: String,
    #[serde(rename = "E")] pub event_time: u64,
}

#[derive(Debug, Deserialize)]
pub struct ForceOrderData {
    // ĐÃ XÓA `symbol`
    #[serde(rename = "S")] pub side: TradeSide, 
    #[serde(rename = "q")] pub quantity: String,
    #[serde(rename = "p")] pub price: String,
}

#[derive(Debug, Deserialize)]
pub struct BinanceForceOrder {
    #[serde(rename = "E")] pub event_time: u64,
    #[serde(rename = "o")] pub order: ForceOrderData,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "e")] 
pub enum FuturesData {
    #[serde(rename = "markPriceUpdate")]
    MarkPrice(BinanceMarkPrice),
    
    #[serde(rename = "forceOrder")] 
    ForceOrder(BinanceForceOrder),
}

#[derive(Debug, Deserialize)]
pub struct CombinedFuturesPayload {
    // ĐÃ XÓA `stream`
    pub data: FuturesData,
}

// =====================================================================
// 💎 PHẦN 2: ĐỘNG CƠ CHUẨN HÓA (ZERO-ALLOCATION TO KAFKA)
// =====================================================================

#[derive(Debug, Serialize)]
pub struct NormalizedTrade {
    pub asset_id: &'static str, 
    pub price: f64,
    pub quantity: f64,
    pub timestamp: i64,
    pub trade_side: TradeSide,
}

#[derive(Debug, Serialize)]
pub struct NormalizedFutures {
    pub asset_id: &'static str, 
    pub open_interest: f64,
    pub funding_rate: f64,
    pub timestamp: u64,
    pub event_type: &'static str, 
}

#[derive(Debug, Serialize)]
pub struct NormalizedLiquidation {
    pub asset_id: &'static str, 
    pub event_type: &'static str, 
    pub side: TradeSide,          
    pub quantity: f64,
    pub price: f64,
    pub timestamp: u64,
}
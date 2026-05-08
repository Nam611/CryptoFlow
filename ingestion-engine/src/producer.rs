use rdkafka::config::ClientConfig;
// ĐÃ SỬA LỖI TRAIT: Import thêm Trait Producer để sử dụng hàm flush()
use rdkafka::producer::{FutureProducer, FutureRecord, Producer};
use log::{info, warn};

// =====================================================================
// 🚀 TRẠM BƠM SIÊU TỐC (HFT STREAM PRODUCER - ZERO I/O BLOCKING)
// =====================================================================
pub struct StreamProducer {
    producer: FutureProducer,
    topic: String,
}

impl StreamProducer {
    /// Khởi tạo kết nối đến Kafka/Redpanda với cấu hình "Ép xung" tuyệt đối
    pub fn new(brokers: &str, topic: &str) -> Self {
        let producer: FutureProducer = ClientConfig::new()
            .set("bootstrap.servers", brokers)
            .set("acks", "1") // Chỉ đợi Leader xác nhận
            .set("message.timeout.ms", "5000") 
            .set("queue.buffering.max.ms", "5") // Đẩy lô dữ liệu cực nhanh mỗi 5ms
            .set("socket.keepalive.enable", "true") 
            .set("queue.buffering.max.messages", "250000") 
            .set("queue.buffering.max.kbytes", "256000") // 256MB RAM tối đa
            .set("batch.size", "65536") // 64KB mỗi lô nén
            .set("compression.type", "lz4")
            .create()
            .expect("❌ Lỗi TỬ HUYỆT: Không thể khởi tạo Động cơ Kafka/Redpanda");

        info!("✅ Khởi tạo thành công Trạm bơm dữ liệu SOTA tại topic: [{}]", topic);
        
        Self {
            producer,
            topic: topic.to_string(),
        }
    }

    /// Đẩy dữ liệu siêu tốc. 
    pub async fn send_data(&self, key: &str, payload: &str) {
        let record = FutureRecord::to(&self.topic)
            .payload(payload)
            .key(key);

        match self.producer.send_result(record) {
            Ok(_) => {}, 
            Err((e, _)) => {
                warn!("⚠️ [KAFKA OVERLOAD] Hàng đợi đầy, rớt tick: {:?}", e);
            }
        }
    }

    /// 🛡️ ÉP XẢ BỘ ĐỆM (FLUSH) TRƯỚC KHI TẮT MÁY
    pub fn flush_buffer(&self) {
        use std::time::Duration;
        log::warn!("⏳ Kích hoạt lệnh xả đáy! Đang ép Kafka đẩy nốt dữ liệu trong RAM...");
        // Gọi hàm flush từ Trait Producer
        self.producer.flush(Duration::from_secs(3)).expect("Flush thất bại!"); 
        log::info!("✅ Xả bộ đệm hoàn tất. RAM đã sạch!");
    }
}
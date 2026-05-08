# ==========================================
# ☢️ STAGE 1: LÒ PHẢN ỨNG (BUILDER)
# ==========================================
FROM rust:slim-bookworm AS builder

WORKDIR /app

# 1. NẠP VŨ KHÍ BIÊN DỊCH (Đã lược bỏ CMake/Kafka vì Radar L2 ghi thẳng TimescaleDB, tối ưu tốc độ build)
RUN apt-get update && apt-get install -y --no-install-recommends \
    pkg-config \
    libssl-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 2. KỶ LUẬT CACHE (Tiết kiệm hàng phút build thư viện)
COPY Cargo.toml Cargo.loc* ./
RUN mkdir src && echo "fn main() { println!(\"Dummy\"); }" > src/main.rs
RUN cargo build --release
RUN rm -rf src

# 3. ĐÚC MÃ MÁY TITANIUM RADAR
COPY . .
RUN touch src/main.rs
RUN cargo build --release

# ==========================================
# 🛡️ STAGE 2: VIÊN ĐẠN BẠC (SECURE RUNNER)
# ==========================================
FROM debian:bookworm-slim

WORKDIR /app

# 1. KHIÊN BẢO MẬT & RUNTIME TỐI GIẢN
RUN addgroup --system crypto_group && adduser --system --group crypto_user \
    && apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        openssl \
        tzdata \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# 2. TRUYỀN TỐNG (Copy cả Binary và file cấu hình môi trường)
COPY --from=builder --chown=crypto_user:crypto_group /app/target/release/rust_quant_engine ./
COPY --chown=crypto_user:crypto_group .env ./

# 3. ÉP QUYỀN TỬ TÙ VÀ KHÓA THỜI GIAN
USER crypto_user
ENV TZ=UTC

# 4. KÍCH NỔ ĐỘNG CƠ RADAR
CMD ["./rust_quant_engine"]
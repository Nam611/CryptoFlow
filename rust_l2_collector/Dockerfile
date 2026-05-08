# ==========================================
# ☢️ STAGE 1: LÒ PHẢN ỨNG (BUILDER)
# ==========================================
FROM rust:slim-bookworm AS builder

WORKDIR /app

# 1. NẠP VŨ KHÍ BIÊN DỊCH C/C++ 
RUN apt-get update && apt-get install -y --no-install-recommends \
    pkg-config \
    libssl-dev \
    cmake \
    build-essential \
    zlib1g-dev \
    libcurl4-openssl-dev \
    libsasl2-dev \
    && rm -rf /var/lib/apt/lists/*

# 2. KỶ LUẬT CACHE
COPY Cargo.toml Cargo.loc* ./
RUN mkdir src && echo "fn main() { println!(\"Dummy\"); }" > src/main.rs
RUN cargo build --release
RUN rm -rf src

# 3. ĐÚC MÃ MÁY TITANIUM L2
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
        zlib1g \
        tzdata \
        libcurl4 \
        libsasl2-2 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# 2. TRUYỀN TỐNG (🚨 ĐÃ ĐỔI TÊN THÀNH rust_l2_collector)
COPY --from=builder --chown=crypto_user:crypto_group /app/target/release/rust_l2_collector ./

# 3. ÉP QUYỀN TỬ TÙ
USER crypto_user
ENV TZ=UTC

# 4. KÍCH NỔ ĐỘNG CƠ L2
CMD ["./rust_l2_collector"]
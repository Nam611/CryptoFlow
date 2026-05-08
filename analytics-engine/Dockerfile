# ==========================================
# STAGE 1: XƯỞNG ĐÚC CƠ KHÍ (BUILDER)
# ==========================================
FROM python:3.12.3-slim AS builder

WORKDIR /app

# 1. Nạp vũ khí biên dịch C cơ bản (Chỉ giữ lại gcc cho confluent-kafka)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 2. ĐÓNG GÓI BÁNH XE (Wheels): Ép tất cả thư viện thành mã máy
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /app/wheels -r requirements.txt

# ==========================================
# STAGE 2: SÁT THỦ ĐỊNH LƯỢNG (PRODUCTION RUNNER)
# ==========================================
FROM python:3.12.3-slim

WORKDIR /app

# 1. KỶ LUẬT MÔI TRƯỜNG THÉP (Bảo vệ I/O, Độ trễ & Thời gian)
ENV PYTHONDONTWRITEBYTECODE=1 
ENV PYTHONUNBUFFERED=1
ENV TZ=UTC

# 2. KHIÊN BẢO MẬT TỐI THƯỢNG (Chống Hack quyền Root)
RUN addgroup --system cryptoflow_group && adduser --system --group cryptoflow_user

# 3. Cài đặt thư viện thực thi C lõi (libpq5 cho Database, libgomp1 cho Não bộ ONNX)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 4. KỶ LUẬT ZERO-FAT: Moi thư viện đã được đúc sẵn từ Xưởng sang
COPY --from=builder /app/wheels /wheels
COPY --from=builder /app/requirements.txt .

# 5. Cài đặt tốc độ ánh sáng & Dọn rác Wheels ngay lập tức
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

# 6. BƠM MÃ NGUỒN VÀ PHÂN QUYỀN TRONG CÙNG 1 NHỊP THỞ (Tối ưu hóa Docker Layer)
COPY --chown=cryptoflow_user:cryptoflow_group . .

# 7. KHÓA CỬA LỒNG KÍNH (Tước đoạt quyền Root vĩnh viễn)
USER cryptoflow_user

# Mặc định kích nổ Cố vấn AI (Radar Worker)
CMD ["python", "ai_worker.py"]
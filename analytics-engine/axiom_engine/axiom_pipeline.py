import os
import time
import json
import numpy as np
import asyncio
import onnxruntime as ort

# Gọi bản Extractor mới (Đã Async Hóa)
from axiom_engine.feature_extractor import FeatureExtractorAsync

class AxiomPipelineAsync:
    """
    ===================================================================
    🌌 THE AXIOM PIPELINE: ĐƯỜNG ỐNG SIÊU DẪN (V18.6 TITANIUM + KINETIC SHIELD)
    Kiến trúc Kỷ luật:
    1. Độc tôn BTC: Loại bỏ biến asset_id, triệt tiêu IF/ELSE kiểm tra.
    2. Zero-Blocking ONNX: Cách ly lõi C++ (CPU-Bound) ra luồng phụ.
    3. Bộ lọc Ngoại lai (Kinetic Shield): Thuật toán Log Returns phủ quyết AI 
       khi có Thiên nga đen (Chuẩn bị nền tảng toán học cho ONNX 2026).
    ===================================================================
    """
    def __init__(self):
        print("⚙️ [AXIOM PIPELINE] Khởi động Đường ống Siêu dẫn V18.6 (Hardcoded BTC)...", flush=True)
        
        self.extractor = FeatureExtractorAsync(seq_length=300)
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        model_path = os.path.join(current_dir, "CryptoFlow_Titanium_CfC.onnx")
        constants_path = os.path.join(current_dir, "axiom_universe_constants.json") 
        
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"❌ [TỬ HUYỆT] KHÔNG TÌM THẤY BỘ NÃO ONNX TẠI: {model_path}")
        if not os.path.exists(constants_path):
            raise FileNotFoundError(f"❌ [TỬ HUYỆT] KHÔNG TÌM THẤY BỘ CONSTANTS TẠI: {constants_path}")
            
        # Nạp Thông số Chuẩn hóa
        with open(constants_path, "r") as f:
            data = json.load(f)
            self.means = np.array(data.get("means", [0,0,0,0]), dtype=np.float32)
            self.stds = np.array(data.get("stds", [1,1,1,1]), dtype=np.float32)
        print("✅ [AXIOM] Đã nạp thành công Ma trận hằng số Chuẩn hóa.", flush=True)

        # 💎 KỶ LUẬT PHẦN CỨNG: ÉP XUNG VÀ KHÓA RAM
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1 
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        # Ép tái sử dụng bộ nhớ, chống phân mảnh RAM C++
        opts.enable_mem_pattern = True 
        opts.enable_mem_reuse = True
        
        self.ort_session = ort.InferenceSession(
            model_path, 
            sess_options=opts, 
            providers=['CPUExecutionProvider']
        )
        self.input_name = self.ort_session.get_inputs()[0].name
        print("✅ [AXIOM] Đã nạp thành công Mạng Nơ-ron ONNX C++ (Memory Protected).", flush=True)

    async def initialize(self):
        """Mở kết nối Pool cho Extractor"""
        await self.extractor.initialize()

    def _cpu_bound_inference(self, raw_tensor: np.ndarray) -> tuple:
        """🚨 LÕI CÁCH LY: Xử lý Toán học, ONNX và BỘ LỌC ĐỘNG LƯỢNG VĨ MÔ"""
        
        # =========================================================
        # 🛡️ BƯỚC 1: LÁ CHẮN ĐỘNG LƯỢNG (KINETIC SHIELD - PREP FOR 2026)
        # =========================================================
        # Trích xuất chuỗi Giá Tuyệt Đối (Cột 0 của ma trận 300 ticks)
        # Reshape an toàn để lấy đúng 300 mốc giá gần nhất
        prices = raw_tensor.reshape(-1, 4)[:, 0]
        
        # Áp dụng công thức Log Returns từ Manifesto: R_t = ln(P_t / P_{t-1})
        # Biến đổi dữ liệu Non-Stationary thành Stationary
        log_returns = np.diff(np.log(prices + 1e-8))
        
        # Đo lường "Độ độc hại" của thị trường qua Biến động (Volatility)
        realtime_volatility = np.std(log_returns)
        
        # Ngưỡng Tử Thần (Black Swan Threshold): 
        # Nếu Volatility Tick-level > 0.0025 (Rất cao) -> Môi trường ONNX chưa từng học
        is_black_swan = bool(realtime_volatility > 0.0025)

        # =========================================================
        # 🧠 BƯỚC 2: CHUẨN HÓA TOÁN HỌC (ĐỒNG BỘ 100% KAGGLE)
        # =========================================================
        # Không cộng thêm 1e-8 vì trong file JSON đã cộng sẵn lúc Train
        norm_tensor = (raw_tensor - self.means) / self.stds 
        
        # CẦU CHÌ NEURON CLIPPING (Manifesto V16.X)
        norm_tensor = np.clip(norm_tensor, -5.0, 5.0)
        tensor_matrix = norm_tensor.astype(np.float32)

        # =========================================================
        # ⚡ BƯỚC 3: ONNX C++ EXECUTION
        # =========================================================
        ort_outs = self.ort_session.run(None, {self.input_name: tensor_matrix})
        win_prob = float(ort_outs[0][0][0]) * 100.0

        return win_prob, is_black_swan, realtime_volatility

    async def analyze_asset_jump_risk(self) -> dict:
        """🚀 Trục truyền động chính (BẤT ĐỒNG BỘ 100%)"""
        start_time = time.time()
        
        # Hút Ma trận 
        data_payload = await self.extractor.extract_realtime_matrix()
        
        if not data_payload:
            return self._pack_response(0.0, "PASS (VACUUM)", 0.0, start_time)
            
        raw_tensor = data_payload["feature_matrix"]
        current_price = data_payload["current_price"]
        
        try:
            # Đẩy toàn bộ lõi Toán học + ONNX sang Thread phụ
            raw_prob, is_black_swan, real_vol = await asyncio.to_thread(self._cpu_bound_inference, raw_tensor)
            
        except Exception as e:
            print(f"❌ [PIPELINE CRASH]: Đứt gãy Toán học/ONNX: {e}")
            return self._pack_response(current_price, "PASS (PIPELINE CRASH)", 0.0, start_time)
        
        # 💎 BƯỚC 4: VÙNG CHÂN KHÔNG TÂM LÝ & LÁ CHẮN VĨ MÔ
        if is_black_swan:
            # Thuật toán bên ngoài phế truất quyết định của AI
            action = f"PASS (BLACK SWAN: VOL {real_vol:.4f})"
            final_prob = 0.0
            print(f"🚨 [KINETIC SHIELD] Đã chặn đứng ảo giác AI! Khóa cò vì bão thanh lý.", flush=True)
            
        elif raw_prob >= 55.0:
            action = "FIRE LONG"
            final_prob = raw_prob
            
        elif raw_prob <= 45.0:
            action = "FIRE SHORT"
            final_prob = 100.0 - raw_prob
            
        else:
            action = "PASS (NOISE)"
            final_prob = 0.0
            
        return self._pack_response(current_price, action, final_prob, start_time)

    def _pack_response(self, price: float, action: str, prob: float, start_t: float) -> dict:
        latency_ms = int((time.time() - start_t) * 1000)
        return {
            "asset_id": "bitcoin", 
            "current_price": round(float(price), 2),
            "oracle_decision": action,
            "win_probability": round(float(prob), 2), 
            "inference_latency_ms": latency_ms
        }
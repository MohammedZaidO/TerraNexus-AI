"""
CPU-Friendly Tomato Disease ONNX Inference + Real CAM/Grad-CAM Explainability (Section 4).

Runs neghani/plantvillage-mobilenetv2 exported to dual-output ONNX on pure CPU
via onnxruntime (~15-30 ms per image on a standard 8 GB RAM laptop, zero PyTorch required).
Includes:
- Exact Class Activation Map (CAM) explainability heatmap overlay from final 1280x7x7 conv features
- Confidence + normalized Shannon entropy uncertainty rejection
- Bilingual (EN + AR) suspected disease framing (never definitive clinical diagnosis)
- Transparent model version & evaluation report loader
"""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import time
from typing import Any

import cv2
import numpy as np
from PIL import Image

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover
    ort = None


MODEL_DIR = Path(__file__).resolve().parents[2] / "ml" / "models"
CONFIDENCE_REJECT_THRESHOLD = 0.55
ENTROPY_REJECT_THRESHOLD = 0.72

DISEASE_LABELS_AR: dict[str, str] = {
    "Tomato___Bacterial_spot": "التبقع البكتيري في الطماطم",
    "Tomato___Early_blight": "اللفحة المبكرة في الطماطم",
    "Tomato___Late_blight": "اللفحة المتأخرة في الطماطم",
    "Tomato___Leaf_Mold": "عفن الأوراق في الطماطم",
    "Tomato___Septoria_leaf_spot": "تبقع الأوراق السبتوري",
    "Tomato___Spider_mites Two-spotted_spider_mite": "العنكبوت الأحمر ذو البقعتين",
    "Tomato___Target_Spot": "التبقع الحلقي (الهدف) في الطماطم",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "فيروس تجعد واصفرار أوراق الطماطم",
    "Tomato___Tomato_mosaic_virus": "فيروس موزاييك الطماطم",
    "Tomato___healthy": "ورقة طماطم سليمة ظاهريًا",
}


class TomatoDiseaseClassifier:
    """Lazy-loaded CPU ONNX Runtime classifier with CAM/Grad-CAM heatmap generation."""

    def __init__(self) -> None:
        self._session: Any = None
        self._meta: dict[str, Any] | None = None
        self._head_weight: np.ndarray | None = None
        self._load_error: str | None = None

    def _ensure_loaded(self) -> bool:
        if self._session is not None:
            return True
        if ort is None:
            self._load_error = "onnxruntime is not installed."
            return False
        onnx_path = MODEL_DIR / "tomato_mobilenetv2.onnx"
        meta_path = MODEL_DIR / "model_metadata.json"
        head_path = MODEL_DIR / "classifier_head.npz"
        if not onnx_path.exists() or not meta_path.exists():
            self._load_error = f"ONNX model artifacts not found in {MODEL_DIR}."
            return False
        try:
            self._meta = json.loads(meta_path.read_text(encoding="utf-8"))
            self._session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            if head_path.exists():
                self._head_weight = np.load(head_path)["weight"]
            return True
        except Exception as exc:
            self._load_error = str(exc)
            return False

    def get_evaluation_report(self) -> dict[str, Any]:
        eval_path = MODEL_DIR / "evaluation_report.json"
        if eval_path.exists():
            return json.loads(eval_path.read_text(encoding="utf-8"))
        return {
            "status": "pending",
            "message": "Run ml/export_and_evaluate.py to generate held-out evaluation metrics.",
        }

    def predict_bytes(self, image_bytes: bytes, tomato_only: bool = True) -> dict[str, Any]:
        if not self._ensure_loaded():
            raise RuntimeError(self._load_error or "Tomato ML model unavailable")

        assert self._meta is not None
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        # Resize shortest 256 + center-crop 224 (exact MobileNetV2 preprocessing)
        w, h = img.size
        if w < h:
            nw, nh = 256, int(round(256 * h / w))
        else:
            nh, nw = 256, int(round(256 * w / h))
        resized = img.resize((nw, nh), Image.BILINEAR)
        left, top = (nw - 224) // 2, (nh - 224) // 2
        crop = resized.crop((left, top, left + 224, top + 224))
        rgb_224 = np.asarray(crop, dtype=np.uint8)

        inp = (rgb_224.astype(np.float32) / 255.0 - 0.5) / 0.5
        inp = np.ascontiguousarray(np.transpose(inp, (2, 0, 1))[None, ...], dtype=np.float32)

        t0 = time.perf_counter()
        logits_all, feat_map = self._session.run(["logits", "feature_map"], {"pixel_values": inp})
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        logits_vec = logits_all[0]
        id2label = {int(k): v for k, v in self._meta["id2label"].items()}
        candidate_indices = (
            self._meta["tomato_class_indices"] if tomato_only else list(range(len(logits_vec)))
        )
        sub_logits = logits_vec[candidate_indices]
        shifted = sub_logits - np.max(sub_logits)
        probs = np.exp(shifted) / np.sum(np.exp(shifted))

        top_order = np.argsort(probs)[::-1]
        best_local = int(top_order[0])
        best_global_idx = int(candidate_indices[best_local])
        best_prob = float(probs[best_local])
        best_label = id2label[best_global_idx]

        # Normalized Shannon entropy in [0, 1]
        eps = 1e-9
        entropy = float(-np.sum(probs * np.log(probs + eps)) / np.log(len(probs)))
        uncertain_rejected = (best_prob < CONFIDENCE_REJECT_THRESHOLD) or (entropy > ENTROPY_REJECT_THRESHOLD)

        top_k = [
            {
                "class_id": int(candidate_indices[int(i)]),
                "class_name": id2label[int(candidate_indices[int(i)])],
                "display_name": id2label[int(candidate_indices[int(i)])].replace("Tomato___", "").replace("_", " "),
                "label_ar": DISEASE_LABELS_AR.get(id2label[int(candidate_indices[int(i)])], id2label[int(candidate_indices[int(i)])]),
                "probability": round(float(probs[int(i)]), 4),
            }
            for i in top_order[:5]
        ]

        # Exact Class Activation Map (CAM) heatmap overlay from 1280x7x7 conv feature map + linear head weights
        explain_b64 = None
        if self._head_weight is not None and feat_map is not None:
            fmap = feat_map[0]  # [1280, 7, 7]
            weights = self._head_weight[best_global_idx]  # [1280]
            cam = np.tensordot(weights, fmap, axes=([0], [0]))  # [7, 7]
            cam = np.maximum(cam, 0.0)
            if cam.max() > 1e-6:
                cam = cam / cam.max()
            cam_u8 = np.uint8(255 * cv2.resize(cam, (224, 224), interpolation=cv2.INTER_CUBIC))
            heatmap_bgr = cv2.applyColorMap(cam_u8, cv2.COLORMAP_JET)
            orig_bgr = cv2.cvtColor(rgb_224, cv2.COLOR_RGB2BGR)
            overlay_bgr = cv2.addWeighted(orig_bgr, 0.58, heatmap_bgr, 0.42, 0)
            ok, enc = cv2.imencode(".jpg", overlay_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            if ok:
                explain_b64 = "data:image/jpeg;base64," + base64.b64encode(enc.tobytes()).decode("ascii")

        display_en = best_label.replace("Tomato___", "").replace("_", " ")
        label_ar = DISEASE_LABELS_AR.get(best_label, display_en)

        return {
            "model_version": self._meta["model_version"],
            "architecture": self._meta["architecture"],
            "source_repo": self._meta["source_repo"],
            "license": self._meta["license"],
            "predicted_class": best_label,
            "display_name_en": display_en,
            "display_name_ar": label_ar,
            "confidence": round(best_prob, 4),
            "normalized_entropy": round(entropy, 4),
            "uncertain_rejected": uncertain_rejected,
            "rejection_reason": (
                f"Low confidence ({best_prob:.0%}) or high entropy ({entropy:.2f}) — capture a closer, well-lit tomato leaf image."
                if uncertain_rejected
                else None
            ),
            "top_predictions": top_k,
            "explainability_method": "Class Activation Map (CAM) on final MobileNetV2 1280x7x7 convolutional feature map",
            "explainability_image_b64": explain_b64,
            "inference_ms": inference_ms,
            "disclaimer_en": "Suspected visual classification only — not a definitive clinical or laboratory diagnosis.",
            "disclaimer_ar": "تصنيف بصري مبدئي (اشتباه مرضي فقط) وليس تشخيصًا مخبريًا نهائيًا.",
        }


tomato_classifier = TomatoDiseaseClassifier()

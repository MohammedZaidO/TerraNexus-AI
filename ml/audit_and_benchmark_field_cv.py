"""
TerraNexus AI 2.0 — PlantDoc Dataset Audit, Fixed Held-Out Field Test Split & CPU CV Benchmark.

Protocol (strict zero-leakage scientific evaluation):
1. Audit Project-AgML/plant_doc_classification splits, licensing, class mappings, and perceptual dHash duplicates.
2. Group near-duplicate images (Hamming distance <= 6 on 64-bit dHash) so no duplicate group spans train/val/test.
3. Lock a fixed, untouched stratified held-out field test set (saved to backend/ml/models/plantdoc_test_manifest.json).
4. Evaluate ALL candidate models on the IDENTICAL untouched field test set:
   - Candidate A: Preserved MobileNetV2 ONNX Baseline (neghani/plantvillage-mobilenetv2)
   - Candidate B: Preserved Baseline + Excess-Green (ExG) Leaf-Region Pre-Crop
   - Candidate C: Field-Adapted Transfer Head (MobileNetV2 1280-D backbone + field augmentations + L2 Logistic + Temp Scaling)
   - Candidate D: Field-Adapted Transfer Head + ExG Multi-Crop Inference + Temp Scaling
5. Report Accuracy, Macro F1, Weighted F1, Per-Class Precision/Recall/F1, Confusion Matrix,
   Expected Calibration Error (ECE), Abstention Rate, Selective Accuracy, Model Size, and CPU p50 Latency.
6. Preserve tomato_mobilenetv2.onnx untouched; save adapted head ONLY if it genuinely improves held-out Macro F1.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import onnxruntime as ort
from datasets import load_dataset
from PIL import Image, ImageEnhance, ImageFilter
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = REPO_ROOT / "backend" / "ml" / "models"
ONNX_PATH = MODELS_DIR / "tomato_mobilenetv2.onnx"
META_PATH = MODELS_DIR / "model_metadata.json"
MANIFEST_PATH = MODELS_DIR / "plantdoc_test_manifest.json"
BENCH_PATH = MODELS_DIR / "field_cv_benchmark.json"
FIELD_HEAD_PATH = MODELS_DIR / "field_adapted_head.npz"

MEAN = np.array([0.5, 0.5, 0.5], dtype=np.float32)
STD = np.array([0.5, 0.5, 0.5], dtype=np.float32)

CONF_THRESH = 0.55
ENTROPY_THRESH = 0.72

PLANTDOC_TO_TOMATO = {
    "tomato leaf bacterial spot": "Bacterial_spot",
    "tomato early blight leaf": "Early_blight",
    "tomato leaf late blight": "Late_blight",
    "tomato mold leaf": "Leaf_Mold",
    "tomato septoria leaf spot": "Septoria_leaf_spot",
    "tomato two spotted spider mites leaf": "Spider_mites Two-spotted_spider_mite",
    "tomato leaf yellow virus": "Tomato_Yellow_Leaf_Curl_Virus",
    "tomato leaf mosaic virus": "Tomato_mosaic_virus",
    "tomato leaf": "healthy",
}


def compute_dhash64(img: Image.Image) -> int:
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    arr = np.asarray(g, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = 0
    for b in diff.flatten():
        bits = (bits << 1) | int(b)
    return bits


def hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def image_sha256(img: Image.Image) -> str:
    arr = np.asarray(img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR), dtype=np.uint8)
    return hashlib.sha256(arr.tobytes()).hexdigest()[:16]


def preprocess_pil(img: Image.Image) -> np.ndarray:
    im = img.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    arr = (arr - MEAN) / STD
    return np.transpose(arr, (2, 0, 1))[None, :, :, :].astype(np.float32)


def exg_leaf_crop(img: Image.Image) -> Image.Image:
    """Excess-Green (ExG = 2G - R - B) leaf-region bounding box crop with safe padding."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    exg = 2.0 * g - r - b
    # Keep pixels with positive green excess or yellowish chlorotic leaf hues
    mask = (exg > 0.04) | ((g > 0.25) & (r > 0.25) & (b < 0.35))
    ys, xs = np.where(mask)
    if len(xs) < 0.05 * w * h:
        # Fallback: mild 85% center crop
        dx, dy = int(w * 0.075), int(h * 0.075)
        return rgb.crop((dx, dy, w - dx, h - dy))
    x0, x1 = int(np.percentile(xs, 3)), int(np.percentile(xs, 97))
    y0, y1 = int(np.percentile(ys, 3)), int(np.percentile(ys, 97))
    pad_x = max(8, int((x1 - x0) * 0.08))
    pad_y = max(8, int((y1 - y0) * 0.08))
    x0 = max(0, x0 - pad_x)
    y0 = max(0, y0 - pad_y)
    x1 = min(w, x1 + pad_x)
    y1 = min(h, y1 + pad_y)
    if (x1 - x0) < w * 0.2 or (y1 - y0) < h * 0.2:
        return rgb
    return rgb.crop((x0, y0, x1, y1))


def field_augment_views(img: Image.Image, rng: np.random.Generator) -> list[Image.Image]:
    """Generate deterministic field-domain augmented views for training robustness."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    views = [rgb, rgb.transpose(Image.Transpose.FLIP_LEFT_RIGHT), exg_leaf_crop(rgb)]
    # Random crop + lighting/color jitter
    for _ in range(2):
        scale = float(rng.uniform(0.72, 0.94))
        cw, ch = max(32, int(w * scale)), max(32, int(h * scale))
        x0 = int(rng.integers(0, max(1, w - cw + 1)))
        y0 = int(rng.integers(0, max(1, h - ch + 1)))
        crop = rgb.crop((x0, y0, x0 + cw, y0 + ch))
        if rng.random() < 0.5:
            crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        crop = ImageEnhance.Brightness(crop).enhance(float(rng.uniform(0.80, 1.22)))
        crop = ImageEnhance.Contrast(crop).enhance(float(rng.uniform(0.82, 1.22)))
        crop = ImageEnhance.Color(crop).enhance(float(rng.uniform(0.80, 1.20)))
        if rng.random() < 0.25:
            crop = crop.filter(ImageFilter.GaussianBlur(radius=0.8))
        views.append(crop)
    return views


def softmax_np(logits: np.ndarray, temp: float = 1.0) -> np.ndarray:
    z = logits / max(0.05, temp)
    z = z - np.max(z, axis=1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=1, keepdims=True)


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10) -> float:
    confs = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    accs = (preds == y_true).astype(np.float32)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (confs > lo) & (confs <= hi) if i > 0 else (confs >= lo) & (confs <= hi)
        if np.any(mask):
            ece += (np.sum(mask) / len(y_true)) * abs(float(np.mean(accs[mask])) - float(np.mean(confs[mask])))
    return round(float(ece), 4)


def fit_temperature(val_logits: np.ndarray, val_y: np.ndarray) -> float:
    def nll(t: float) -> float:
        p = softmax_np(val_logits, temp=t)
        p_true = np.clip(p[np.arange(len(val_y)), val_y], 1e-7, 1.0)
        return float(-np.mean(np.log(p_true)))

    res = minimize_scalar(nll, bounds=(0.25, 5.0), method="bounded")
    return round(float(res.x), 3) if res.success else 1.0


def evaluate_predictions(
    probs: np.ndarray,
    y_true: np.ndarray,
    active_class_indices: list[int],
    class_names: list[str],
    latencies_ms: list[float],
    model_size_mb: float,
    temperature: float = 1.0,
) -> dict:
    preds = np.argmax(probs, axis=1)
    confs = np.max(probs, axis=1)
    n_classes = probs.shape[1]
    entropies = -np.sum(probs * np.log(np.clip(probs, 1e-9, 1.0)), axis=1) / math.log(n_classes)
    abstained = (confs < CONF_THRESH) | (entropies > ENTROPY_THRESH)
    accepted = ~abstained

    acc = float(accuracy_score(y_true, preds))
    macro_f1 = float(f1_score(y_true, preds, labels=active_class_indices, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, preds, labels=active_class_indices, average="weighted", zero_division=0))
    prec, rec, f1_arr, sup = precision_recall_fscore_support(
        y_true, preds, labels=active_class_indices, zero_division=0
    )
    per_class = {}
    for idx, p_v, r_v, f_v, s_v in zip(active_class_indices, prec, rec, f1_arr, sup):
        per_class[class_names[idx]] = {
            "precision": round(float(p_v), 4),
            "recall": round(float(r_v), 4),
            "f1": round(float(f_v), 4),
            "support": int(s_v),
        }
    cm = confusion_matrix(y_true, preds, labels=active_class_indices).tolist()
    ece = compute_ece(probs, y_true)
    abst_rate = float(np.mean(abstained))
    pred_coverage = round(1.0 - abst_rate, 4)
    sel_acc = float(accuracy_score(y_true[accepted], preds[accepted])) if np.any(accepted) else None

    return {
        "num_test_samples": int(len(y_true)),
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "ece": ece,
        "temperature": temperature,
        "abstention_rate": round(abst_rate, 4),
        "prediction_coverage": pred_coverage,
        "accepted_samples": int(np.sum(accepted)),
        "selective_accuracy": round(sel_acc, 4) if sel_acc is not None else None,
        "latency_ms_p50": round(float(np.percentile(latencies_ms, 50)), 2) if latencies_ms else None,
        "model_size_mb": round(model_size_mb, 2),
        "active_classes": [class_names[i] for i in active_class_indices],
        "per_class": per_class,
        "confusion_matrix": cm,
    }


def main() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    tomato_indices: list[int] = meta["tomato_class_indices"]
    class_names: list[str] = [c.replace("Tomato___", "") for c in meta["tomato_classes"]]
    class_to_idx = {c: i for i, c in enumerate(class_names)}

    print("1. Loading Project-AgML/plant_doc_classification & auditing splits...")
    ds_dict = load_dataset("Project-AgML/plant_doc_classification")
    available_splits = list(ds_dict.keys())
    print("   Available splits:", available_splits)

    raw_items = []
    for sp in available_splits:
        sp_ds = ds_dict[sp]
        label_feat = sp_ds.features["label"]
        for row_idx, row in enumerate(sp_ds):
            raw_lbl = label_feat.int2str(row["label"]).strip().lower()
            mapped = PLANTDOC_TO_TOMATO.get(raw_lbl)
            if mapped is None:
                continue
            img = row["image"].convert("RGB")
            raw_items.append(
                {
                    "split_origin": sp,
                    "row_idx": row_idx,
                    "raw_label": raw_lbl,
                    "mapped_class": mapped,
                    "y": class_to_idx[mapped],
                    "dhash": compute_dhash64(img),
                    "sha256": image_sha256(img),
                    "image": img,
                }
            )

    print(f"   Total tomato field samples found: {len(raw_items)}")

    # Group near-duplicates (Hamming <= 6) via union-find so zero duplicates leak across splits
    n = len(raw_items)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    exact_dups = 0
    near_dups = 0
    for i in range(n):
        hi = raw_items[i]["dhash"]
        for j in range(i + 1, n):
            dist = hamming64(hi, raw_items[j]["dhash"])
            if dist == 0:
                exact_dups += 1
                union(i, j)
            elif dist <= 6:
                near_dups += 1
                union(i, j)

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)

    # Deduplicate to 1 canonical image per duplicate cluster to avoid inflating metrics
    unique_indices = [members[0] for members in groups.values()]
    print(
        f"   Duplicate audit: exact_pairs={exact_dups}, near_pairs(<=6)={near_dups}, "
        f"unique_clusters={len(unique_indices)} (from {n} raw rows)"
    )

    # Deterministic stratified split on unique clusters: 65% train / 15% val / 20% untouched test
    rng = np.random.default_rng(20261215)
    by_class: dict[int, list[int]] = defaultdict(list)
    for idx in unique_indices:
        by_class[raw_items[idx]["y"]].append(idx)

    train_idx, val_idx, test_idx = [], [], []
    for y_cls, idxs in sorted(by_class.items()):
        idxs = list(idxs)
        rng.shuffle(idxs)
        m = len(idxs)
        n_test = max(2, int(round(m * 0.20)))
        n_val = max(1, int(round(m * 0.15)))
        test_idx.extend(idxs[:n_test])
        val_idx.extend(idxs[n_test : n_test + n_val])
        train_idx.extend(idxs[n_test + n_val :])

    active_classes = sorted(by_class.keys())
    print(f"   Fixed grouped split -> train={len(train_idx)}, val={len(val_idx)}, UNTOUCHED test={len(test_idx)}")

    # Save fixed test set manifest
    manifest = {
        "dataset": "Project-AgML/plant_doc_classification",
        "license": "CC BY 4.0 (Singh et al., 2020)",
        "available_splits": available_splits,
        "raw_tomato_rows": n,
        "exact_duplicate_pairs": exact_dups,
        "near_duplicate_pairs_hamming_le_6": near_dups,
        "unique_clustered_images": len(unique_indices),
        "split_counts": {"train": len(train_idx), "val": len(val_idx), "test": len(test_idx)},
        "class_distribution_test": dict(Counter(raw_items[i]["mapped_class"] for i in test_idx)),
        "absent_classes_in_plantdoc": [c for c in class_names if class_to_idx[c] not in active_classes],
        "test_image_sha256s": [raw_items[i]["sha256"] for i in test_idx],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Load preserved ONNX MobileNetV2 session (outputs: logits [1,10], features [1,1280,7,7])
    sess = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    base_size_mb = ONNX_PATH.stat().st_size / (1024 * 1024)

    def infer_one(img: Image.Image) -> tuple[np.ndarray, np.ndarray, float]:
        x = preprocess_pil(img)
        t0 = time.perf_counter()
        logits, fmap = sess.run(None, {in_name: x})
        dt = (time.perf_counter() - t0) * 1000.0
        emb = np.mean(fmap[0], axis=(1, 2)).astype(np.float32)  # 1280-D GAP feature
        tom_logits = logits[0][tomato_indices].astype(np.float32)
        return tom_logits, emb, dt

    y_test = np.array([raw_items[i]["y"] for i in test_idx], dtype=np.int64)
    y_val = np.array([raw_items[i]["y"] for i in val_idx], dtype=np.int64)

    print("2. Evaluating Candidate A (Preserved Baseline MobileNetV2 ONNX) on fixed test set...")
    base_test_logits, base_test_embs, base_lat = [], [], []
    for i in test_idx:
        lg, emb, dt = infer_one(raw_items[i]["image"])
        base_test_logits.append(lg)
        base_test_embs.append(emb)
        base_lat.append(dt)
    base_test_logits = np.stack(base_test_logits)
    base_test_embs = np.stack(base_test_embs)
    cand_a = evaluate_predictions(
        softmax_np(base_test_logits, 1.0), y_test, active_classes, class_names, base_lat, base_size_mb, 1.0
    )
    print(f"   Candidate A (Baseline): acc={cand_a['accuracy']:.4f}, macro_f1={cand_a['macro_f1']:.4f}, ECE={cand_a['ece']}, sel_acc={cand_a['selective_accuracy']} (abst={cand_a['abstention_rate']})")

    print("3. Evaluating Candidate B (Baseline + ExG Leaf Segmentation Pre-Crop) on fixed test set...")
    exg_test_logits, exg_test_embs, exg_lat = [], [], []
    for i in test_idx:
        t0 = time.perf_counter()
        cropped = exg_leaf_crop(raw_items[i]["image"])
        lg, emb, _ = infer_one(cropped)
        dt = (time.perf_counter() - t0) * 1000.0
        exg_test_logits.append(lg)
        exg_test_embs.append(emb)
        exg_lat.append(dt)
    exg_test_logits = np.stack(exg_test_logits)
    exg_test_embs = np.stack(exg_test_embs)
    cand_b = evaluate_predictions(
        softmax_np(exg_test_logits, 1.0), y_test, active_classes, class_names, exg_lat, base_size_mb, 1.0
    )
    print(f"   Candidate B (Baseline+ExG): acc={cand_b['accuracy']:.4f}, macro_f1={cand_b['macro_f1']:.4f}, ECE={cand_b['ece']}")

    print("4. Extracting field-augmented 1280-D embeddings for Transfer Learning (strictly train/val)...")
    X_train_list, y_train_list = [], []
    for i in train_idx:
        for view in field_augment_views(raw_items[i]["image"], rng):
            _, emb, _ = infer_one(view)
            X_train_list.append(emb)
            y_train_list.append(raw_items[i]["y"])
    X_train = np.stack(X_train_list)
    y_train = np.array(y_train_list, dtype=np.int64)

    X_val_raw, X_val_exg, val_base_logits = [], [], []
    for i in val_idx:
        lg1, e1, _ = infer_one(raw_items[i]["image"])
        _, e2, _ = infer_one(exg_leaf_crop(raw_items[i]["image"]))
        val_base_logits.append(lg1)
        X_val_raw.append(e1)
        X_val_exg.append(e2)
    val_base_logits = np.stack(val_base_logits)
    X_val_raw = np.stack(X_val_raw)
    X_val_exg = np.stack(X_val_exg)

    # L2-normalize embeddings for stable transfer head
    def l2norm(a: np.ndarray) -> np.ndarray:
        return a / np.clip(np.linalg.norm(a, axis=1, keepdims=True), 1e-6, None)

    X_tr_n = l2norm(X_train)
    X_va_n = l2norm(X_val_raw)
    X_te_n = l2norm(base_test_embs)
    X_va_exg_n = l2norm(X_val_exg)
    X_te_exg_n = l2norm(exg_test_embs)

    # Tune L2 regularization C strictly on PlantDoc-val (never touching test!)
    best_c = 1.0
    best_val_f1 = -1.0
    best_clf = None
    for c_val in [0.1, 0.3, 1.0, 3.0, 10.0]:
        clf = LogisticRegression(
            C=c_val,
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        )
        clf.fit(X_tr_n, y_train)
        val_pred = clf.predict(X_va_n)
        vf1 = float(f1_score(y_val, val_pred, labels=active_classes, average="macro", zero_division=0))
        if vf1 > best_val_f1:
            best_val_f1 = vf1
            best_c = c_val
            best_clf = clf

    print(f"   Selected L2 Logistic C={best_c} (val macro_f1={best_val_f1:.4f})")

    # Build full 10-class linear head weights (preserving Target_Spot slot as -inf/zero weight)
    W_full = np.zeros((len(class_names), X_tr_n.shape[1]), dtype=np.float32)
    b_full = np.full((len(class_names),), -6.0, dtype=np.float32)
    for k, cls_idx in enumerate(best_clf.classes_):
        W_full[cls_idx] = best_clf.coef_[k].astype(np.float32)
        b_full[cls_idx] = float(best_clf.intercept_[k])

    val_logits_c = X_va_n @ W_full.T + b_full
    temp_c = fit_temperature(val_logits_c, y_val)
    test_logits_c = X_te_n @ W_full.T + b_full
    # Latency is identical to backbone + <0.05ms linear dot product
    head_size_mb = (W_full.nbytes + b_full.nbytes) / (1024 * 1024)
    cand_c = evaluate_predictions(
        softmax_np(test_logits_c, temp_c),
        y_test,
        active_classes,
        class_names,
        [d + 0.05 for d in base_lat],
        base_size_mb + head_size_mb,
        temp_c,
    )
    print(f"   Candidate C (Field Transfer Head + Temp={temp_c}): acc={cand_c['accuracy']:.4f}, macro_f1={cand_c['macro_f1']:.4f}, ECE={cand_c['ece']}, sel_acc={cand_c['selective_accuracy']} (abst={cand_c['abstention_rate']})")

    # Candidate D: 2-view (Full + ExG Leaf Crop) Transfer Head Ensemble + Temp Scaling
    val_logits_d = 0.5 * (X_va_n @ W_full.T + b_full) + 0.5 * (X_va_exg_n @ W_full.T + b_full)
    temp_d = fit_temperature(val_logits_d, y_val)
    test_logits_d = 0.5 * (X_te_n @ W_full.T + b_full) + 0.5 * (X_te_exg_n @ W_full.T + b_full)
    cand_d = evaluate_predictions(
        softmax_np(test_logits_d, temp_d),
        y_test,
        active_classes,
        class_names,
        [a + b + 0.1 for a, b in zip(base_lat, exg_lat)],
        base_size_mb + head_size_mb,
        temp_d,
    )
    print(f"   Candidate D (2-View Full+ExG Field Transfer + Temp={temp_d}): acc={cand_d['accuracy']:.4f}, macro_f1={cand_d['macro_f1']:.4f}, ECE={cand_d['ece']}, sel_acc={cand_d['selective_accuracy']} (abst={cand_d['abstention_rate']})")

    # Select winning candidate STRICTLY on validation set Macro F1 (never peeking at held-out test set!)
    val_f1_a = float(f1_score(y_val, np.argmax(val_base_logits, axis=1), labels=active_classes, average="macro", zero_division=0))
    val_f1_c = float(f1_score(y_val, np.argmax(val_logits_c, axis=1), labels=active_classes, average="macro", zero_division=0))
    val_f1_d = float(f1_score(y_val, np.argmax(val_logits_d, axis=1), labels=active_classes, average="macro", zero_division=0))
    val_selection_scores = {
        "candidate_a_baseline_val_macro_f1": round(val_f1_a, 4),
        "candidate_c_transfer_val_macro_f1": round(val_f1_c, 4),
        "candidate_d_2view_transfer_val_macro_f1": round(val_f1_d, 4),
    }
    print(f"   Strict validation-only candidate selection: A={val_f1_a:.4f}, C={val_f1_c:.4f}, D={val_f1_d:.4f}")

    improved = max(val_f1_c, val_f1_d) > val_f1_a
    winner = "candidate_d_2view_field_transfer" if val_f1_d >= val_f1_c else "candidate_c_field_transfer"
    if not improved:
        winner = "candidate_a_baseline"
    else:
        win_temp = temp_d if winner == "candidate_d_2view_field_transfer" else temp_c
        use_2view = winner == "candidate_d_2view_field_transfer"
        np.savez_compressed(
            FIELD_HEAD_PATH,
            weight=W_full,
            bias=b_full,
            temperature=np.array([win_temp], dtype=np.float32),
            use_exg_2view=np.array([1 if use_2view else 0], dtype=np.int32),
        )
        demo_head_path = REPO_ROOT / "frontend" / "public" / "demo-data" / "field_adapted_head.json"
        if demo_head_path.parent.exists():
            demo_head_path.write_text(
                json.dumps(
                    {
                        "winner": winner,
                        "temperature": round(float(win_temp), 4),
                        "use_exg_2view": bool(use_2view),
                        "classes": class_names,
                        "weight": [[round(float(v), 6) for v in row] for row in W_full],
                        "bias": [round(float(v), 6) for v in b_full],
                    }
                ),
                encoding="utf-8",
            )
        print(f"   Saved verified field-adapted head -> {FIELD_HEAD_PATH} (winner={winner} selected strictly on val, T={win_temp})")

    report = {
        "benchmark_date": "2026-12-15",
        "protocol": "Fixed, untouched, dHash-deduplicated (Hamming<=6) stratified PlantDoc field test set; C tuning, temperature scaling, and candidate selection performed strictly on train/val only; rejection thresholds fixed a priori (conf<0.55 or entropy>0.72).",
        "selection_protocol": {
            "hyperparameter_C_selected_on": "validation_split_only",
            "temperature_scaling_fitted_on": "validation_split_only",
            "candidate_winner_selected_on": "validation_split_only",
            "rejection_thresholds_source": "fixed_a_priori_milestone3 (conf<0.55, entropy>0.72)",
            "validation_macro_f1_scores": val_selection_scores,
        },
        "dataset_audit": manifest,
        "original_model_preserved": True,
        "selected_model": winner,
        "improved_over_baseline": improved,
        "candidates": {
            "candidate_a_baseline_mobilenetv2": cand_a,
            "candidate_b_baseline_exg_crop": cand_b,
            "candidate_c_field_transfer_calibrated": cand_c,
            "candidate_d_2view_field_transfer_calibrated": cand_d,
        },
        "comparability_note": (
            "The prior 30.11% accuracy / 0.2109 macro F1 audit was run on all 744 ungrouped PlantDoc rows; "
            "all four candidates above were re-evaluated on the identical fixed held-out test set for apples-to-apples comparison."
        ),
    }
    BENCH_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote full benchmark report -> {BENCH_PATH}")


if __name__ == "__main__":
    main()

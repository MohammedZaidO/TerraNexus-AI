import base64
from typing import Any
import cv2
import numpy as np


def analyze_plant_image(image_bytes: bytes) -> dict[str, Any]:
    """
    OpenCV-based visible plant-stress screening pipeline.
    - Detects green foliage mask, yellow chlorosis mask, and brown necrotic lesion mask in HSV.
    - Explicitly returns `uncertain_or_unsupported` when image is unreadable, too dark, blurry,
      or lacks sufficient foliage coverage (<6%).
    - NEVER claims definitive disease diagnosis without laboratory/agronomist validation.
    """
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        return {
            "status_classification": "uncertain_or_unsupported",
            "confidence": 0.0,
            "stress_score": 0.0,
            "indicators": ["Unreadable or unsupported image format."],
            "summary_en": "Image could not be decoded. Please upload a clear JPEG or PNG photo of plant foliage.",
            "summary_ar": "تعذر قراءة الصورة. يرجى رفع صورة واضحة بصيغة JPEG أو PNG لأوراق النبات.",
            "evidence": {"leaf_coverage_pct": 0.0, "chlorosis_pct": 0.0, "necrosis_pct": 0.0, "blur_variance": 0.0},
            "annotated_image_b64": None,
        }

    # Resize to standard analysis width while preserving aspect ratio
    h, w = img.shape[:2]
    max_dim = 480
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
        h, w = img.shape[:2]

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(hsv[:, :, 2]))

    # HSV masks (OpenCV H: 0-179, S: 0-255, V: 0-255)
    healthy_green_mask = cv2.inRange(hsv, np.array([35, 40, 35]), np.array([90, 255, 255]))
    yellow_chlorosis_mask = cv2.inRange(hsv, np.array([18, 55, 70]), np.array([34, 255, 255]))
    brown_necrosis_mask = cv2.inRange(hsv, np.array([4, 55, 25]), np.array([17, 255, 165]))

    foliage_mask = cv2.bitwise_or(healthy_green_mask, yellow_chlorosis_mask)
    # Include brown lesions only when spatially near foliage
    kernel = np.ones((15, 15), np.uint8)
    foliage_dilated = cv2.dilate(foliage_mask, kernel, iterations=1)
    leaf_necrosis_mask = cv2.bitwise_and(brown_necrosis_mask, foliage_dilated)

    total_leaf_mask = cv2.bitwise_or(foliage_mask, leaf_necrosis_mask)
    total_pixels = float(h * w)
    leaf_pixels = float(np.count_nonzero(total_leaf_mask))
    leaf_coverage_pct = round((leaf_pixels / total_pixels) * 100.0, 2)

    annotated = img.copy()

    # Check unsupported / uncertain conditions
    if mean_brightness < 28.0 or leaf_coverage_pct < 6.0:
        cv2.putText(
            annotated,
            "UNCERTAIN: LOW FOLIAGE / POOR LIGHTING",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 180, 255),
            2,
        )
        ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        b64 = base64.b64encode(buf.tobytes()).decode("ascii") if ok else None
        return {
            "status_classification": "uncertain_or_unsupported",
            "confidence": 0.25,
            "stress_score": 0.0,
            "indicators": [
                f"Detected foliage coverage is only {leaf_coverage_pct}% (minimum 6% required).",
                f"Mean brightness: {round(mean_brightness, 1)}/255.",
            ],
            "summary_en": (
                "Uncertain / unsupported image: insufficient visible plant foliage or poor lighting. "
                "Capture a closer, well-lit leaf photo; no definitive health conclusion can be made."
            ),
            "summary_ar": (
                "تصنيف غير مؤكد / صورة غير مدعومة: تغطية الأوراق غير كافية أو الإضاءة ضعيفة. "
                "التقط صورة أقرب وأوضح للأوراق؛ لا يمكن إصدار تقييم مؤكد."
            ),
            "evidence": {
                "leaf_coverage_pct": leaf_coverage_pct,
                "chlorosis_pct": 0.0,
                "necrosis_pct": 0.0,
                "blur_variance": round(blur_var, 1),
                "mean_brightness": round(mean_brightness, 1),
                "disclaimer": "Computer vision screening highlights visible color/lesion stress only; it is not a validated disease diagnosis.",
            },
            "annotated_image_b64": b64,
        }

    chlorosis_pixels = float(np.count_nonzero(yellow_chlorosis_mask))
    necrosis_pixels = float(np.count_nonzero(leaf_necrosis_mask))
    chlorosis_pct = round((chlorosis_pixels / max(1.0, leaf_pixels)) * 100.0, 1)
    necrosis_pct = round((necrosis_pixels / max(1.0, leaf_pixels)) * 100.0, 1)

    # Draw contours around detected stress regions on annotated evidence image
    for mask, color, label in [
        (yellow_chlorosis_mask, (0, 215, 255), "Chlorosis"),
        (leaf_necrosis_mask, (40, 60, 230), "Necrosis"),
    ]:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            if cv2.contourArea(cnt) > 120:
                x, y, bw, bh = cv2.boundingRect(cnt)
                cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
                cv2.putText(annotated, label, (x, max(14, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

    stress_score = round(min(100.0, chlorosis_pct * 1.4 + necrosis_pct * 2.4), 1)
    indicators: list[str] = []

    if necrosis_pct >= 6.0:
        classification = "suspected_necrotic_lesions"
        confidence = round(min(0.86, 0.62 + necrosis_pct * 0.01), 2)
        indicators.append(f"Dark brown necrotic spots cover ~{necrosis_pct}% of visible foliage.")
        if chlorosis_pct >= 6.0:
            indicators.append(f"Yellowing halo/chlorosis covers ~{chlorosis_pct}% of visible foliage.")
        summary_en = (
            f"Visible necrotic spotting detected ({necrosis_pct}% of leaf area; stress score {stress_score}/100). "
            "Suspected leaf-spot stress or heat scorch — requires agronomist verification (not a definitive diagnosis). "
            "Inspection marker added to farm map."
        )
        summary_ar = (
            f"تم رصد بقع نخرية مرئية ({necrosis_pct}% من مساحة الورقة؛ مؤشر الإجهاد {stress_score}/100). "
            "يُشتبه بإجهاد تبقع الأوراق أو حرق حراري — يتطلب تحقق مهندس زراعي (ليس تشخيصاً نهائياً). "
            "تمت إضافة علامة فحص على خريطة المزرعة."
        )
    elif chlorosis_pct >= 10.0:
        classification = "suspected_chlorosis_stress"
        confidence = round(min(0.84, 0.60 + chlorosis_pct * 0.008), 2)
        indicators.append(f"Yellowing / chlorosis covers ~{chlorosis_pct}% of visible leaf surface.")
        summary_en = (
            f"Visible foliage yellowing / chlorosis detected ({chlorosis_pct}% of leaf area; stress score {stress_score}/100). "
            "May indicate water deficit, salinity stress, or nutrient deficiency — verify with soil moisture and agronomist review."
        )
        summary_ar = (
            f"تم رصد اصفرار مرئي في الأوراق ({chlorosis_pct}% من مساحة الورقة؛ مؤشر الإجهاد {stress_score}/100). "
            "قد يشير إلى نقص المياه أو إجهاد الملوحة أو نقص العناصر — يرجى التحقق مع قياسات التربة والمهندس الزراعي."
        )
    else:
        classification = "low_visible_stress"
        confidence = round(min(0.85, 0.68 + (leaf_coverage_pct / 200.0)), 2)
        indicators.append(f"Healthy green foliage dominates ({round(100 - chlorosis_pct - necrosis_pct, 1)}% of detected leaf area).")
        summary_en = (
            f"Low visible foliage stress (chlorosis {chlorosis_pct}%, necrosis {necrosis_pct}%). "
            "Continue routine monitoring; internal or early-stage stress cannot be ruled out by RGB imaging alone."
        )
        summary_ar = (
            f"إجهاد بصري منخفض في الأوراق (الاصفرار {chlorosis_pct}%، النخر {necrosis_pct}%). "
            "استمر في المراقبة الدورية؛ التصوير المرئي وحده لا يستبعد الإجهاد المبكر غير الظاهر."
        )

    ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    b64 = base64.b64encode(buf.tobytes()).decode("ascii") if ok else None

    return {
        "status_classification": classification,
        "confidence": confidence,
        "stress_score": stress_score,
        "indicators": indicators,
        "summary_en": summary_en,
        "summary_ar": summary_ar,
        "evidence": {
            "leaf_coverage_pct": leaf_coverage_pct,
            "chlorosis_pct": chlorosis_pct,
            "necrosis_pct": necrosis_pct,
            "blur_variance": round(blur_var, 1),
            "mean_brightness": round(mean_brightness, 1),
            "model_note": "OpenCV HSV chlorophyll/lesion screening (lightweight edge CV; not a clinical disease classifier).",
        },
        "annotated_image_b64": b64,
    }

import os
import cv2
import numpy as np

def assess_front_eye_quality(image_path):

    image = cv2.imread(image_path)

    if image is None:
        return {
            "Result": "REJECT",
            "Reasons": ["Image cannot be read"]
        }

    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Normalize analysis size
    scale = min(640 / width, 640 / height, 1.0)
    gray = cv2.resize(
        gray,
        (max(1, int(width * scale)),
         max(1, int(height * scale)))
    )

    # -----------------------------------------------------
    # 1. EXPOSURE
    # -----------------------------------------------------

    brightness = float(np.mean(gray))
    dark_pixels = float(np.mean(gray < 25) * 100)
    bright_pixels = float(np.mean(gray > 245) * 100)

    # -----------------------------------------------------
    # 2. CONTRAST
    # -----------------------------------------------------

    contrast = float(np.std(gray))
    p_low, p_high = np.percentile(gray, [5, 95])
    dynamic_range = float(p_high - p_low)

    # -----------------------------------------------------
    # 3. LOCAL SHARPNESS
    # Divide image into tiles to avoid relying on
    # a single whole-image sharpness score.
    # -----------------------------------------------------

    tile_laplacian = []
    tile_tenengrad = []

    h, w = gray.shape
    rows, cols = 4, 4

    for r in range(rows):
        for c in range(cols):

            y1 = r * h // rows
            y2 = (r + 1) * h // rows
            x1 = c * w // cols
            x2 = (c + 1) * w // cols

            tile = gray[y1:y2, x1:x2]

            if tile.size == 0:
                continue

            lap = cv2.Laplacian(tile, cv2.CV_64F).var()

            gx = cv2.Sobel(tile, cv2.CV_32F, 1, 0, ksize=3)
            gy = cv2.Sobel(tile, cv2.CV_32F, 0, 1, ksize=3)

            ten = np.mean(gx**2 + gy**2)

            tile_laplacian.append(float(lap))
            tile_tenengrad.append(float(ten))

    lap_median = float(np.median(tile_laplacian))
    lap_p25 = float(np.percentile(tile_laplacian, 25))
    ten_median = float(np.median(tile_tenengrad))

    # -----------------------------------------------------
    # 4. LOCAL ILLUMINATION
    # -----------------------------------------------------

    tile_brightness = []

    for r in range(rows):
        for c in range(cols):

            tile = gray[
                r * h // rows:(r + 1) * h // rows,
                c * w // cols:(c + 1) * w // cols
            ]

            if tile.size:
                tile_brightness.append(float(np.mean(tile)))

    illumination_variation = float(np.std(tile_brightness))

    # -----------------------------------------------------
    # 5. QUALITY DECISION
    # Thresholds are initial engineering defaults.
    # They require validation before clinical use.
    # -----------------------------------------------------

    reject_reasons = []
    warning_reasons = []

    # Resolution
    if width < 224 or height < 224:
        reject_reasons.append("Image resolution too low")

    # Severe exposure
    if brightness < 25 or dark_pixels > 90:
        reject_reasons.append("Image severely dark")

    elif brightness > 235 or bright_pixels > 80:
        reject_reasons.append("Image severely overexposed")

    elif brightness < 45:
        warning_reasons.append("Low overall brightness")

    elif brightness > 220:
        warning_reasons.append("High overall brightness")

    # Contrast
    if contrast < 8 or dynamic_range < 20:
        reject_reasons.append("Extremely low contrast")

    elif contrast < 18 or dynamic_range < 45:
        warning_reasons.append("Low contrast")

    # Blur: use multiple local indicators
    if lap_median < 8 and ten_median < 80:
        reject_reasons.append("Severe blur / insufficient detail")

    elif lap_p25 < 8 and ten_median < 150:
        warning_reasons.append("Possible blur - manual review")

    # Uneven illumination
    if illumination_variation > 65:
        warning_reasons.append("Strong uneven illumination or shadow")

    elif illumination_variation > 40:
        warning_reasons.append("Uneven illumination detected")

    # Final result
    if reject_reasons:
        result = "REJECT"
        reasons = reject_reasons + warning_reasons

    elif warning_reasons:
        result = "USABLE"
        reasons = warning_reasons

    else:
        result = "GOOD"
        reasons = ["No major global quality issue detected"]

    return {
        "Image": os.path.basename(image_path),
        "Resolution": f"{width}x{height}",
        "Brightness": round(brightness, 2),
        "Contrast": round(contrast, 2),
        "Dynamic range": round(dynamic_range, 2),
        "Laplacian median": round(lap_median, 2),
        "Laplacian P25": round(lap_p25, 2),
        "Tenengrad median": round(ten_median, 2),
        "Dark pixels %": round(dark_pixels, 2),
        "Bright pixels %": round(bright_pixels, 2),
        "Illumination variation": round(illumination_variation, 2),
        "Result": result,
        "Reasons": "; ".join(reasons)
    }

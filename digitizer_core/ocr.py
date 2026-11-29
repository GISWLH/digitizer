"""OCR text boxes from any local engine, as one shape in original pixels.

Accepted items: RapidOCR `[quad, text, score]`; Apple Vision `{text, x, y, w, h}`
(normalised, origin bottom-left); subproject helpers `{text, px_x0, px_y0,
px_x1, px_y1}`; or `{text, box: [x0, y0, x1, y1]}` / `{text, quad: [[x, y] x4]}`.
OCR only proposes text positions; nothing here is accepted as a measurement.
"""
import math


def normalise(items, size):
    """[{text, x0, y0, x1, y1, angle_deg, confidence}] in original pixels."""
    width, height = size
    out = []
    for item in items or []:
        quad, angle = None, 0.0
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            quad, text, conf = item[0], item[1], (item[2] if len(item) > 2 else None)
        elif "px_x0" in item:
            text, conf = item.get("text", ""), item.get("confidence")
            x0, y0, x1, y1 = item["px_x0"], item["px_y0"], item["px_x1"], item["px_y1"]
        elif "box" in item:
            text, conf = item.get("text", ""), item.get("confidence")
            x0, y0, x1, y1 = item["box"]
        elif "quad" in item:
            quad, text, conf = item["quad"], item.get("text", ""), item.get("confidence")
        elif {"x", "y", "w", "h"} <= set(item):
            text, conf = item.get("text", ""), item.get("confidence")
            x0, x1 = item["x"] * width, (item["x"] + item["w"]) * width
            y0, y1 = (1 - item["y"] - item["h"]) * height, (1 - item["y"]) * height
        else:
            continue
        if quad is not None:
            xs, ys = [float(p[0]) for p in quad], [float(p[1]) for p in quad]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
            # Reading direction from the quad's first (top) edge, degrees counter-clockwise.
            angle = -math.degrees(math.atan2(ys[1] - ys[0], xs[1] - xs[0]))
        text = str(text).strip()
        if text:
            out.append(dict(text=text, x0=float(x0), y0=float(y0), x1=float(x1), y1=float(y1),
                            angle_deg=round(angle, 2), confidence=None if conf is None else float(conf)))
    return out


def run_rapidocr(image_path):
    """Local RapidOCR, if installed (`pip install '.[ocr]'`)."""
    from rapidocr_onnxruntime import RapidOCR
    items, _ = RapidOCR()(str(image_path))
    return items or []

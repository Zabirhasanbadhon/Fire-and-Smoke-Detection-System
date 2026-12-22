"""Pillow / OpenCV image helpers and generated visual assets."""
import cv2
from PIL import Image, ImageDraw


def bgr_to_pil(frame):
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


def fit_size(w, h, max_w, max_h):
    s = min(max_w / w, max_h / h)
    return max(1, int(w * s)), max(1, int(h * s))


def make_logo(size=64, bg="#795548", fg="#FFFFFF"):
    """Draw the FireGuard flame logo (supersampled for smooth edges)."""
    k = 4
    s = size * k
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.24), fill=bg)

    def pts(points):
        return [(x / 100 * s, y / 100 * s) for x, y in points]

    flame = [(50, 12), (60, 28), (74, 44), (78, 62), (70, 78), (50, 88), (30, 78), (22, 62), (28, 46),
             (38, 54), (42, 34)]
    d.polygon(pts(flame), fill=fg)
    inner = [(50, 50), (60, 62), (62, 74), (50, 82), (38, 74), (40, 62)]
    d.polygon(pts(inner), fill=bg)
    return img.resize((size, size), Image.LANCZOS)

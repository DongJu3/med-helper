"""Generates fictional medicine-label images for testing (no real data).

Usage: python scripts/make_sample_images.py
Requires Pillow (dev only, not needed to run the app).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "samples"
FONT_PATH = "C:/Windows/Fonts/malgun.ttf"

LINES_1 = ["[복약안내] 가상 처방 예시",
           "예시약A정 1정씩 1일 3회 식후 30분, 5일분",
           "예시약B캡슐 1캡슐씩 1일 3회 식후 30분, 5일분"]
LINES_2 = ["[복약안내] 가상 처방 예시",
           "예시약C정 1정씩 1일 2회 아침·저녁 식후, 7일분",
           "예시약D정 2정씩 1일 1회 취침 전, 7일분"]

# name -> (lines, blur): None = sharp, "all" = whole image, (x0, y0, x1, y1) = one region
SAMPLES = {
    "image_1.png": (LINES_1, None),
    "image_2_blurry.png": (LINES_2, "all"),
    # Blurs "2정씩 1일 1회" on the 예시약D line only.
    "image_3_partial.png": (LINES_2, (190, 160, 480, 220)),
}


def make(lines, blur):
    font = ImageFont.truetype(FONT_PATH, 36)
    img = Image.new("RGB", (1000, 80 + 60 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((40, 40 + 60 * i), line, fill="black", font=font)
    if blur == "all":
        return img.filter(ImageFilter.GaussianBlur(6))
    if blur:
        region = img.crop(blur).filter(ImageFilter.GaussianBlur(10))
        img.paste(region, blur[:2])
    return img


if __name__ == "__main__":
    for name, (lines, blur) in SAMPLES.items():
        make(lines, blur).save(OUT_DIR / name)
        print("wrote", OUT_DIR / name)

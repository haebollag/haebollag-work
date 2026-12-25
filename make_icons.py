#!/usr/bin/env python3
"""해볼락 업무 포털 PWA 아이콘 5종을 Pillow로 직접 렌더링 (외부 이미지 API 사용 안 함).
2×2 타일 = 한 곳에서 모든 앱으로 가는 '허브' 상징. 오른쪽 위 타일만 골드 포인트."""
from PIL import Image, ImageDraw

BG_TOP = (196, 115, 63)   # accent-2 #c4733f
BG_BOT = (140, 67, 32)    # hero-b #8c4320
CREAM = (255, 244, 224)
GOLD = (243, 199, 132)


def render(size, maskable=False, apple=False):
    S = size * 4
    k = 1.04 if maskable else (1.08 if apple else 1.08)   # content scale
    radius = 0 if (maskable or apple) else int(S * 0.225)

    # 세로 그라데이션 배경
    grad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        c = tuple(int(BG_TOP[i] * (1 - t) + BG_BOT[i] * t) for i in range(3))
        gd.line([(0, y), (S, y)], fill=c + (255,))
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, S - 1, S - 1], radius=radius, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)

    def X(v):
        return int((512 + (v - 512) * k) * S / 1024)

    T = 236          # tile size
    G = 68           # gap
    start = (1024 - (2 * T + G)) // 2   # 242
    cols = [CREAM, GOLD, CREAM, CREAM]
    idx = 0
    for row in range(2):
        for col in range(2):
            x0 = X(start + col * (T + G)); y0 = X(start + row * (T + G))
            x1 = X(start + col * (T + G) + T); y1 = X(start + row * (T + G) + T)
            rad = max(2, X(start + 64) - X(start))
            d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=cols[idx])
            idx += 1
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    render(192).save("icon-192.png")
    render(512).save("icon-512.png")
    render(512, maskable=True).save("icon-maskable-512.png")
    render(180, apple=True).convert("RGB").save("apple-touch-icon.png")
    render(32).save("favicon-32.png")
    print("icons done")

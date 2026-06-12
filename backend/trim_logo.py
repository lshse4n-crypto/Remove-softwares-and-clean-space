#!/usr/bin/env python3
"""去掉 app-logo.png 四周接近纯白的边（像素图常见白边）。

在 backend 目录执行：python trim_logo.py
打包时由 build.ps1 自动调用。
"""
from __future__ import annotations

import base64
import shutil
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops


def main() -> None:
    root = Path(__file__).resolve().parent
    png = root / "app-logo.png"
    if not png.exists():
        print("trim_logo: app-logo.png 不存在，跳过")
        return

    raw = png.read_bytes()
    im = Image.open(BytesIO(raw)).convert("RGBA")
    # 先按 alpha 裁掉完全透明的外边
    bbox_a = im.getchannel("A").getbbox()
    if bbox_a:
        im = im.crop(bbox_a)

    # 合成到白底上，再与白底做差，裁掉近白边（容忍轻微偏色）
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(bg, im).convert("RGB")
    white = Image.new("RGB", flat.size, (255, 255, 255))
    diff = ImageChops.difference(flat, white)
    # 增强对比，让「非白」区域有 bbox
    diff = diff.point(lambda x: 0 if x < 20 else 255)
    bbox = diff.getbbox()
    if not bbox:
        print("trim_logo: 未检测到白边，保持原图")
        return

    # 在原 RGBA 上按同一 bbox 裁剪（略回扩 1px 避免切到描边）
    x0, y0, x1, y1 = bbox
    pad = 1
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(im.width, x1 + pad)
    y1 = min(im.height, y1 + pad)
    out = im.crop((x0, y0, x1, y1))

    bak = root / "app-logo.png.bak"
    if not bak.exists():
        shutil.copy(png, bak)
        print("trim_logo: 已备份原图 -> app-logo.png.bak")

    out.save(png, optimize=True)
    print(f"trim_logo: 已裁边保存，新尺寸 {out.size}")

    # 同步到前端内嵌图（界面用），避免界面仍显示未裁边的旧 base64
    ts = root.parent / "frontend" / "src" / "assets" / "logoPixel.ts"
    if ts.parent.is_dir():
        b64 = base64.standard_b64encode(png.read_bytes()).decode("ascii")
        ts.write_text(f'export default "data:image/png;base64,{b64}";\n', encoding="utf-8")
        print("trim_logo: 已写入 frontend/src/assets/logoPixel.ts")


if __name__ == "__main__":
    main()

"""生成 ocgmonitor 应用图标 (中性极简环形图标, 多尺寸 ICO).

图案: 灰色圆环 + 中心圆点, 不含旧品牌标志或任何个人化图案.
运行: python scripts/build_icon.py -> 输出 assets/ocgmonitor.ico
"""
import os

from PIL import Image, ImageDraw

VIEW = 48
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "ocgmonitor.ico")
COLOR = (90, 100, 114, 255)  # #5A6472 中性灰


def draw_logo(size: int) -> Image.Image:
    s = size / VIEW
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def box(cx: float, r: float) -> tuple[float, float, float, float]:
        return ((cx - r) * s, (cx - r) * s, (cx + r) * s, (cx + r) * s)

    # 外环
    d.ellipse(box(24, 15), outline=COLOR, width=max(1, round(3 * s)))
    # 中心圆点
    d.ellipse(box(24, 5), fill=COLOR)
    return img


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    base = draw_logo(256)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    base.save(OUT, format="ICO", sizes=sizes)
    print("written:", os.path.abspath(OUT))
    # 校验
    chk = Image.open(OUT)
    print("ico sizes:", getattr(chk, "info", {}).get("sizes"), "| fmt:", chk.format)


if __name__ == "__main__":
    main()

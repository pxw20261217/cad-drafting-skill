"""从 JSON 规格或自然语言描述构建 Drawing。

两种输入方式：
1. build_from_spec(spec: dict)  —— 结构化规格（推荐，能力完整）
2. build_from_description(text) —— 受限自然语言描述（便捷，覆盖常见图元）
"""

from __future__ import annotations

import re
from typing import Any

from .model import Drawing


DEFAULT_LAYERS: list[dict[str, Any]] = [
    {"name": "OUTLINE", "color": 7, "linetype": "CONTINUOUS", "lineweight": 0.35},
    {"name": "CENTER", "color": 1, "linetype": "CENTER", "lineweight": 0.18},
    {"name": "DIM", "color": 5, "linetype": "CONTINUOUS", "lineweight": 0.18},
    {"name": "HIDDEN", "color": 8, "linetype": "HIDDEN", "lineweight": 0.18},
]


def build_from_spec(spec: dict[str, Any]) -> Drawing:
    """从 JSON 规格构建图纸。

    规格格式见 references/spec_format.md。
    """
    if not isinstance(spec, dict):
        raise TypeError("spec 必须是 dict")

    drawing = Drawing(
        name=str(spec.get("name", "Untitled")),
        units=str(spec.get("units", "mm")),
        variables=dict(spec.get("variables", {})),
    )

    layers = spec.get("layers", DEFAULT_LAYERS)
    for item in layers:
        drawing.add_layer(**item)

    for item in spec.get("shapes", []):
        item = dict(item)
        kind = item.pop("type", item.pop("kind", None))
        layer = item.pop("layer", drawing.layers[0].name)
        drawing.add_shape(kind=kind, layer=layer, **item)

    for item in spec.get("dimensions", []):
        item = dict(item)
        kind = item.pop("type", item.pop("kind", None))
        layer = item.pop("layer", "DIM" if any(
            l.name == "DIM" for l in drawing.layers
        ) else drawing.layers[0].name)
        drawing.add_dimension(kind=kind, layer=layer, **item)

    drawing.validate()
    return drawing


_NUM = r"(-?\d+(?:\.\d+)?)"
_PAIR_BODY = rf"{_NUM}\s*[,，]\s*{_NUM}"
_PAIR = rf"\(?\s*{_PAIR_BODY}\s*\)?"


def _to_pair(text: str) -> tuple[float, float]:
    m = re.match(rf"^\s*{_PAIR}\s*$", text)
    if not m:
        raise ValueError(f"无法解析坐标：{text!r}，应为 (x, y) 或 x,y")
    return (float(m.group(1)), float(m.group(2)))


def build_from_description(text: str) -> Drawing:
    """从受限自然语言描述构建图纸。

    支持语法（每行一条，中英文关键字均可）：
      矩形 OUTLINE 0,0 100,60            # rectangle
      圆 OUTLINE 50,30 10                # circle: center radius
      圆弧 OUTLINE 50,30 10 0 90         # arc
      线段 OUTLINE 0,0 100,0             # line
      线性标注 DIM 0,0 100,0 0,-15       # linear: p1 p2 base
      半径标注 DIM 50,30 10 45           # radius: center radius angle

    描述解析是有意受限的；复杂图形请改用 build_from_spec()。
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("描述不能为空")

    drawing = Drawing(name="From description")
    for layer in DEFAULT_LAYERS:
        drawing.add_layer(**layer)

    def layer_of(token: str) -> str:
        token = token.strip().upper()
        return token if any(l.name == token for l in drawing.layers) else "OUTLINE"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            raise ValueError(f"无法解析：{line!r}")
        cmd, lay = parts[0], layer_of(parts[1])
        args = parts[2:]
        try:
            if cmd in ("矩形", "rectangle", "rect"):
                x1, y1 = _to_pair(args[0])
                w, h = _to_pair(args[1])
                drawing.add_shape("rectangle", lay, x=x1, y=y1, width=w, height=h)
            elif cmd in ("圆", "circle"):
                cx, cy = _to_pair(args[0])
                drawing.add_shape("circle", lay, cx=cx, cy=cy, r=float(args[1]))
            elif cmd in ("圆弧", "arc"):
                cx, cy = _to_pair(args[0])
                drawing.add_shape(
                    "arc", lay, cx=cx, cy=cy, r=float(args[1]),
                    start_angle=float(args[2]), end_angle=float(args[3]),
                )
            elif cmd in ("线段", "直线", "line"):
                x1, y1 = _to_pair(args[0])
                x2, y2 = _to_pair(args[1])
                drawing.add_shape("line", lay, x1=x1, y1=y1, x2=x2, y2=y2)
            elif cmd in ("线性标注", "linear"):
                p1, p2, base = _to_pair(args[0]), _to_pair(args[1]), _to_pair(args[2])
                drawing.add_dimension("linear", lay, p1=p1, p2=p2, base=base)
            elif cmd in ("半径标注", "radius"):
                cx, cy = _to_pair(args[0])
                drawing.add_dimension(
                    "radius", lay, center=(cx, cy), radius=float(args[1]),
                    angle=float(args[2]) if len(args) > 2 else 45.0,
                )
            else:
                raise ValueError(f"未知命令：{cmd!r}")
        except IndexError as exc:
            raise ValueError(f"命令 {cmd!r} 参数不足：{line!r}") from exc

    drawing.validate()
    return drawing

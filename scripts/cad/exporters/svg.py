"""SVG 导出后端（纯标准库，不依赖 ezdxf）。

用于快速预览与网页查看；几何与 DXF 一致，但不含 DXF 的 DIMENSION 实体，
尺寸标注以「线 + 箭头 + 文字」的可视化方式绘制。
"""

from __future__ import annotations

import html
import math
from xml.etree import ElementTree as ET

from ..model import Drawing, Layer

_DASH = {
    "CONTINUOUS": None,
    "DASHED": "8,4",
    "DASHEDX2": "16,8",
    "DASHED2": "4,2",
    "CENTER": "12,3,2,3",
    "CENTERX2": "24,6,4,6",
    "CENTER2": "6,1.5,1,1.5",
    "HIDDEN": "4,2",
    "HIDDENX2": "8,4",
    "HIDDEN2": "2,1",
    "PHANTOM": "12,3,2,3,2,3",
    "DOT": "1,3",
    "DOTX2": "2,6",
    "DOT2": "0.5,1.5",
}


def _css_color(layer: Layer) -> str:
    color = layer.color
    if isinstance(color, str) and color.startswith("#"):
        return color
    if isinstance(color, int):
        aci = {
            1: "#ff0000", 2: "#ffff00", 3: "#00ff00", 4: "#00ffff",
            5: "#0000ff", 6: "#ff00ff", 7: "#000000", 8: "#808080",
            9: "#c0c0c0",
        }
        return aci.get(color, "#000000")
    return "#000000"


def _group_style(layer: Layer) -> str:
    parts = [
        f"fill:none",
        f"stroke:{_css_color(layer)}",
        f"stroke-width:{max(layer.lineweight, 0.13)}",
    ]
    dash = _DASH.get(layer.linetype)
    if dash:
        parts.append(f"stroke-dasharray:{dash}")
    return ";".join(parts)


def _fmt(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".") or "0"


class _SVGRenderer:
    def __init__(self, drawing: Drawing, margin: float = 10.0):
        self.drawing = drawing
        minx, miny, maxx, maxy = drawing.bounds()
        self.minx, self.miny = minx - margin, miny - margin
        w, h = maxx - minx + 2 * margin, maxy - miny + 2 * margin
        self.w = max(w, 1.0)
        self.h = max(h, 1.0)
        self.scale = 3.0  # px per drawing unit
        self.root = ET.Element("svg", {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": _fmt(self.w * self.scale),
            "height": _fmt(self.h * self.scale),
            "viewBox": f"0 0 {_fmt(self.w * self.scale)} {_fmt(self.h * self.scale)}",
        })
        ET.SubElement(self.root, "title").text = html.escape(drawing.name)
        desc = ET.SubElement(self.root, "desc")
        desc.text = f"CAD drawing exported by cad-drafting-skill; units={drawing.units}"
        bg = ET.SubElement(self.root, "rect", {
            "width": "100%", "height": "100%", "fill": "#ffffff",
        })
        bg.set("data-role", "background")

    def pt(self, x: float, y: float) -> tuple[float, float]:
        px = (x - self.minx) * self.scale
        py = (self.max_y - y) * self.scale
        return (px, py)

    @property
    def max_y(self) -> float:
        return self.miny + self.h

    def group(self, layer_name: str) -> ET.Element:
        layer = self.drawing.layer_by_name(layer_name)
        g = ET.SubElement(self.root, "g", {
            "id": layer.name,
            "data-layer": layer.name,
            "style": _group_style(layer),
        })
        return g

    def line(self, g: ET.Element, p1, p2, **extra) -> ET.Element:
        x1, y1 = self.pt(*p1)
        x2, y2 = self.pt(*p2)
        attrs = {"x1": _fmt(x1), "y1": _fmt(y1), "x2": _fmt(x2), "y2": _fmt(y2)}
        attrs.update(extra)
        return ET.SubElement(g, "line", attrs)

    def circle(self, g: ET.Element, cx, cy, r) -> None:
        x, y = self.pt(cx, cy)
        ET.SubElement(g, "circle", {
            "cx": _fmt(x), "cy": _fmt(y), "r": _fmt(r * self.scale),
        })

    def arc(self, g: ET.Element, cx, cy, r, a1, a2) -> None:
        # SVG 的 Y 轴向下，CAD 逆时针角度需转换为屏幕坐标下的顺时针
        x1, y1 = self.pt(cx + r * math.cos(math.radians(a1)),
                         cy + r * math.sin(math.radians(a1)))
        x2, y2 = self.pt(cx + r * math.cos(math.radians(a2)),
                         cy + r * math.sin(math.radians(a2)))
        large = 1 if (a2 - a1) % 360 > 180 else 0
        sweep = 0  # CAD 逆时针 -> SVG 逆时针（因 Y 翻转）
        d = (f"M {_fmt(x1)} {_fmt(y1)} A {_fmt(r * self.scale)} "
             f"{_fmt(r * self.scale)} 0 {large} {sweep} {_fmt(x2)} {_fmt(y2)}")
        ET.SubElement(g, "path", {"d": d})

    def polyline(self, g: ET.Element, points, closed: bool) -> None:
        pts = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in
                       (self.pt(px, py) for px, py in points))
        tag = "polygon" if closed else "polyline"
        ET.SubElement(g, tag, {"points": pts})

    def text(self, g: ET.Element, x, y, content, height, rotation=0) -> None:
        px, py = self.pt(x, y)
        t = ET.SubElement(g, "text", {
            "x": _fmt(px), "y": _fmt(py),
            "font-size": _fmt(height * self.scale),
            "font-family": "Arial, sans-serif",
            "fill": _css_color(self.drawing.layer_by_name(
                g.get("data-layer", "OUTLINE"))),
            "stroke": "none",
        })
        if rotation:
            t.set("transform", f"rotate({_fmt(rotation)} {_fmt(px)} {_fmt(py)})")
        t.text = str(content)

    def arrow(self, g: ET.Element, tip, angle_deg: float, size: float = 3.0) -> None:
        tx, ty = self.pt(*tip)
        a = math.radians(angle_deg)
        p1 = (tx + size * math.cos(a), ty + size * math.sin(a))
        p2 = (tx + size * math.cos(a + 2.5), ty + size * math.sin(a + 2.5))
        p3 = (tx + size * math.cos(a - 2.5), ty + size * math.sin(a - 2.5))
        ET.SubElement(g, "polygon", {
            "points": f"{_fmt(tx)},{_fmt(ty)} {_fmt(p1[0])},{_fmt(p1[1])} "
                      f"{_fmt(p2[0])},{_fmt(p2[1])}",
            "fill": _css_color(self.drawing.layer_by_name(
                g.get("data-layer", "DIM"))),
            "stroke": "none",
        })
        del p3

    def dimension_linear(self, g: ET.Element, dim) -> None:
        p1, p2, base = dim.p1, dim.p2, dim.base
        if dim.angle == 90:
            a = (base[0], p1[1])
            b = (base[0], p2[1])
        else:
            a = (p1[0], base[1])
            b = (p2[0], base[1])
        self.line(g, p1, a, **{"stroke-dasharray": "none"})
        self.line(g, p2, b, **{"stroke-dasharray": "none"})
        self.line(g, a, b, **{"stroke-dasharray": "none"})
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        self.arrow(g, a, ang + 180)
        self.arrow(g, b, ang)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        length = math.dist(p1, p2)
        label = dim.text if dim.text is not None else _fmt(length)
        mx, my = self.pt(*mid)
        ET.SubElement(g, "text", {
            "x": _fmt(mx), "y": _fmt(my - 4),
            "font-size": _fmt(2.5 * self.scale),
            "text-anchor": "middle",
            "font-family": "Arial, sans-serif",
            "fill": _css_color(self.drawing.layer_by_name(
                g.get("data-layer", "DIM"))),
            "stroke": "none",
        }).text = label

    def dimension_aligned(self, g: ET.Element, dim) -> None:
        p1, p2 = dim.p1, dim.p2
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return
        nx, ny = -dy / length, dx / length
        a = (p1[0] + nx * dim.distance, p1[1] + ny * dim.distance)
        b = (p2[0] + nx * dim.distance, p2[1] + ny * dim.distance)
        self.line(g, p1, a, **{"stroke-dasharray": "none"})
        self.line(g, p2, b, **{"stroke-dasharray": "none"})
        self.line(g, a, b, **{"stroke-dasharray": "none"})
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        self.arrow(g, a, ang + 180)
        self.arrow(g, b, ang)
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        mx, my = self.pt(*mid)
        label = dim.text if dim.text is not None else _fmt(length)
        ET.SubElement(g, "text", {
            "x": _fmt(mx), "y": _fmt(my - 4),
            "font-size": _fmt(2.5 * self.scale),
            "text-anchor": "middle",
            "font-family": "Arial, sans-serif",
            "fill": _css_color(self.drawing.layer_by_name(
                g.get("data-layer", "DIM"))),
            "stroke": "none",
        }).text = label

    def dimension_radius(self, g: ET.Element, dim, diameter: bool = False) -> None:
        cx, cy = dim.center
        a = math.radians(dim.angle)
        ex, ey = cx + dim.radius * math.cos(a), cy + dim.radius * math.sin(a)
        self.line(g, (cx, cy), (ex, ey), **{"stroke-dasharray": "none"})
        mid = ((cx + ex) / 2, (cy + ey) / 2)
        mx, my = self.pt(*mid)
        label = dim.text
        if label is None:
            value = dim.radius * 2 if diameter else dim.radius
            prefix = "%%c" if diameter else "R"
            label = f"{prefix}{_fmt(value)}"
        ET.SubElement(g, "text", {
            "x": _fmt(mx), "y": _fmt(my - 4),
            "font-size": _fmt(2.5 * self.scale),
            "text-anchor": "middle",
            "font-family": "Arial, sans-serif",
            "fill": _css_color(self.drawing.layer_by_name(
                g.get("data-layer", "DIM"))),
            "stroke": "none",
        }).text = label.replace("%%c", "Ø")


def export_svg(drawing: Drawing, path: str) -> None:
    """把 Drawing 导出为 SVG 文件。"""
    drawing.validate()
    r = _SVGRenderer(drawing)

    # 按图层分组渲染
    for layer in drawing.layers:
        g = r.group(layer.name)
        for shape in drawing.shapes:
            if shape.layer != layer.name:
                continue
            geo = shape.geometry
            k = shape.kind
            if k == "line":
                r.line(g, (geo["x1"], geo["y1"]), (geo["x2"], geo["y2"]))
            elif k == "circle":
                r.circle(g, geo["cx"], geo["cy"], geo["r"])
            elif k == "arc":
                r.arc(g, geo["cx"], geo["cy"], geo["r"],
                      geo.get("start_angle", 0), geo.get("end_angle", 360))
            elif k == "rectangle":
                x, y, w, h = geo["x"], geo["y"], geo["width"], geo["height"]
                rot = float(geo.get("rotation", 0))
                if rot:
                    cx, cy = x + w / 2, y + h / 2
                    px, py = r.pt(cx, cy)
                    inner = ET.SubElement(g, "g", {
                        "transform": f"rotate({_fmt(-rot)} {_fmt(px)} {_fmt(py)})",
                    })
                    r.polyline(inner, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)
                else:
                    r.polyline(g, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)
            elif k == "polyline":
                r.polyline(g, geo["points"], bool(geo.get("closed", False)))
            elif k == "ellipse":
                cx, cy = geo["cx"], geo["cy"]
                points = [
                    (cx + geo["major"] * math.cos(math.radians(a)),
                     cy + geo["minor"] * math.sin(math.radians(a)))
                    for a in range(0, 360, 10)
                ]
                r.polyline(g, points, True)
            elif k == "text":
                r.text(g, geo["x"], geo["y"], geo["text"], geo["height"],
                       geo.get("rotation", 0))

        for dim in drawing.dimensions:
            if dim.layer != layer.name:
                continue
            if dim.kind == "linear":
                r.dimension_linear(g, dim)
            elif dim.kind == "aligned":
                r.dimension_aligned(g, dim)
            elif dim.kind in ("radius", "diameter"):
                r.dimension_radius(g, dim, diameter=(dim.kind == "diameter"))

    ET.ElementTree(r.root).write(path, encoding="utf-8", xml_declaration=True)

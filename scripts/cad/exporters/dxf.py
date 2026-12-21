"""DXF 导出后端（基于 ezdxf）。"""

from __future__ import annotations

from typing import Any

import ezdxf

from ..model import Drawing, Layer


def _color_attribs(color: Any) -> dict[str, Any]:
    """把 ACI 整数或 #RRGGBB 转换为 ezdxf 颜色属性。"""
    if isinstance(color, str) and color.startswith("#"):
        rgb = color.lstrip("#")
        if len(rgb) != 6:
            raise ValueError(f"非法十六进制颜色：{color!r}")
        value = int(rgb, 16)
        return {"color": 7, "true_color": value}
    if isinstance(color, int) and 1 <= color <= 255:
        return {"color": color}
    raise ValueError(f"非法颜色：{color!r}，应为 1-255 的 ACI 或 #RRGGBB")


def _setup_document(drawing: Drawing):
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = {"mm": 4, "cm": 5, "m": 6, "inch": 1}.get(
        drawing.units.lower(), 4
    )
    for key, value in drawing.variables.items():
        doc.header[key] = value

    for layer in drawing.layers:
        attribs = _color_attribs(layer.color)
        attribs.update({
            "linetype": layer.linetype,
            "lineweight": int(layer.lineweight * 100),
        })
        ly = doc.layers.new(layer.name, dxfattribs=attribs)
        if layer.description:
            ly.description = layer.description
    return doc


def _shape_attribs(layer: str) -> dict[str, Any]:
    return {"layer": layer}


def export_dxf(drawing: Drawing, path: str) -> None:
    """把 Drawing 导出为 DXF 文件。"""
    drawing.validate()
    doc = _setup_document(drawing)
    msp = doc.modelspace()

    for shape in drawing.shapes:
        g = shape.geometry
        attribs = _shape_attribs(shape.layer)
        kind = shape.kind
        if kind == "line":
            msp.add_line((g["x1"], g["y1"]), (g["x2"], g["y2"]), dxfattribs=attribs)
        elif kind == "circle":
            msp.add_circle((g["cx"], g["cy"]), g["r"], dxfattribs=attribs)
        elif kind == "arc":
            msp.add_arc(
                (g["cx"], g["cy"]), g["r"],
                g.get("start_angle", 0), g.get("end_angle", 360),
                dxfattribs=attribs,
            )
        elif kind == "rectangle":
            x, y, w, h = g["x"], g["y"], g["width"], g["height"]
            points = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            msp.add_lwpolyline(points, close=True, dxfattribs=attribs)
        elif kind == "polyline":
            msp.add_lwpolyline(
                [tuple(p) for p in g["points"]],
                close=bool(g.get("closed", False)),
                dxfattribs=attribs,
            )
        elif kind == "ellipse":
            msp.add_ellipse(
                (g["cx"], g["cy"]),
                major_axis=(g["major"], 0, 0),
                ratio=g["minor"] / g["major"],
                dxfattribs=attribs,
            )
        elif kind == "text":
            msp.add_text(
                str(g["text"]),
                height=float(g["height"]),
                dxfattribs={
                    **attribs,
                    "insert": (g["x"], g["y"]),
                    "rotation": float(g.get("rotation", 0)),
                },
            )

    for dim in drawing.dimensions:
        attribs = _shape_attribs(dim.layer)
        override = {"dimtxt": 2.5, "dimexe": 1.25, "dimexo": 1.25, "dimtad": 1}
        text = dim.text if dim.text is not None else "<>"
        if dim.kind == "linear":
            render = msp.add_linear_dim(
                base=dim.base, p1=dim.p1, p2=dim.p2,
                text=text, angle=dim.angle, override=override, dxfattribs=attribs,
            )
        elif dim.kind == "aligned":
            render = msp.add_aligned_dim(
                p1=dim.p1, p2=dim.p2, distance=dim.distance,
                text=text, override=override, dxfattribs=attribs,
            )
        elif dim.kind == "radius":
            render = msp.add_radius_dim(
                center=dim.center, radius=dim.radius, angle=dim.angle,
                text=text, override=override, dxfattribs=attribs,
            )
        elif dim.kind == "diameter":
            render = msp.add_diameter_dim(
                center=dim.center, radius=dim.radius, angle=dim.angle,
                text=text, override=override, dxfattribs=attribs,
            )
        else:
            raise ValueError(f"不支持的标注类型：{dim.kind!r}")
        render.render()

    doc.saveas(path)

"""中间数据模型：与具体 CAD 格式无关的图纸表示。

设计目标：
- 描述性（声明式）：一张图 = 图层 + 图元 + 尺寸标注
- 可被多个导出后端消费（DXF / SVG）
- 可被 Python API 或 JSON 规格构建
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


# 标准线型名称（ezdxf setup=True 内置）
VALID_LINETYPES = {
    "CONTINUOUS", "CENTER", "CENTERX2", "CENTER2",
    "DASHED", "DASHEDX2", "DASHED2", "PHANTOM", "PHANTOMX2", "PHANTOM2",
    "HIDDEN", "HIDDENX2", "HIDDEN2", "DOT", "DOTX2", "DOT2",
}


@dataclass
class Layer:
    """图层定义。

    color: ACI 索引（int, 1-255）或十六进制颜色（如 "#FF0000"）
    linetype: 线型名称，见 VALID_LINETYPES
    lineweight: 线宽（mm）
    """

    name: str
    color: Any = 7
    linetype: str = "CONTINUOUS"
    lineweight: float = 0.25
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name or not isinstance(self.name, str):
            raise ValueError("图层 name 必须是非空字符串")
        self.linetype = self.linetype.upper()
        if self.linetype not in VALID_LINETYPES:
            raise ValueError(
                f"未知线型 {self.linetype!r}，可选：{sorted(VALID_LINETYPES)}"
            )
        if self.lineweight < 0:
            raise ValueError("lineweight 不能为负")


@dataclass
class Shape:
    """一个二维图元。

    kind 决定 geometry 的字段：
      line:      x1,y1,x2,y2
      circle:    cx,cy,r
      arc:       cx,cy,r,start_angle,end_angle   (角度制，逆时针)
      rectangle: x,y,width,height  （可选 rotation 角度制）
      polyline:  points=[(x,y), ...]，closed=bool
      ellipse:   cx,cy,major,minor,rotation      (rotation 角度制)
      text:      x,y,text,height,rotation
    """

    kind: str
    layer: str
    geometry: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.kind = self.kind.lower()
        required = {
            "line": ("x1", "y1", "x2", "y2"),
            "circle": ("cx", "cy", "r"),
            "arc": ("cx", "cy", "r", "start_angle", "end_angle"),
            "rectangle": ("x", "y", "width", "height"),
            "polyline": ("points",),
            "ellipse": ("cx", "cy", "major", "minor"),
            "text": ("x", "y", "text", "height"),
        }
        if self.kind not in required:
            raise ValueError(
                f"未知图元类型 {self.kind!r}，可选：{sorted(required)}"
            )
        missing = [k for k in required[self.kind] if k not in self.geometry]
        if missing:
            raise ValueError(f"{self.kind} 缺少参数：{missing}")
        if self.kind == "circle" and self.geometry["r"] <= 0:
            raise ValueError("circle.r 必须大于 0")
        if self.kind == "rectangle" and (
            self.geometry["width"] <= 0 or self.geometry["height"] <= 0
        ):
            raise ValueError("rectangle 的 width/height 必须大于 0")


@dataclass
class Dimension:
    """尺寸标注。

    kind:
      linear:  p1=(x,y), p2=(x,y), base=(x,y) 标注线经过点, angle=0|90
      aligned: p1, p2, distance（标注线与测量点的偏移距离）
      radius:  center=(x,y), radius=float, angle=引出角度
      diameter: center=(x,y), radius=float, angle=引出角度
    text: 覆盖默认测量值；None 表示自动显示测量值
    """

    kind: str
    layer: str
    p1: tuple[float, float] | None = None
    p2: tuple[float, float] | None = None
    base: tuple[float, float] | None = None
    center: tuple[float, float] | None = None
    radius: float | None = None
    angle: float = 0.0
    distance: float = 1.0
    text: str | None = None

    def __post_init__(self) -> None:
        self.kind = self.kind.lower()
        checks = {
            "linear": ("p1", "p2", "base"),
            "aligned": ("p1", "p2"),
            "radius": ("center", "radius"),
            "diameter": ("center", "radius"),
        }
        if self.kind not in checks:
            raise ValueError(f"未知标注类型 {self.kind!r}，可选：{sorted(checks)}")
        for attr in checks[self.kind]:
            if getattr(self, attr) is None:
                raise ValueError(f"{self.kind} 标注缺少参数：{attr}")


@dataclass
class Drawing:
    """一张完整图纸。"""

    name: str = "Untitled"
    units: str = "mm"
    layers: list[Layer] = field(default_factory=list)
    shapes: list[Shape] = field(default_factory=list)
    dimensions: list[Dimension] = field(default_factory=list)
    variables: dict[str, str] = field(default_factory=dict)

    def add_layer(self, **kwargs: Any) -> Layer:
        layer = Layer(**kwargs)
        self.layers.append(layer)
        return layer

    def add_shape(self, kind: str, layer: str, **geometry: Any) -> Shape:
        shape = Shape(kind=kind, layer=layer, geometry=geometry)
        self.shapes.append(shape)
        return shape

    def add_dimension(self, kind: str, layer: str, **kwargs: Any) -> Dimension:
        dim = Dimension(kind=kind, layer=layer, **kwargs)
        self.dimensions.append(dim)
        return dim

    def validate(self) -> None:
        """校验图层引用、名称唯一性等。"""
        if not self.layers:
            raise ValueError("图纸至少需要一个图层")
        names = [layer.name for layer in self.layers]
        if len(names) != len(set(names)):
            raise ValueError("图层名重复")
        known = set(names)
        for i, shape in enumerate(self.shapes):
            if shape.layer not in known:
                raise ValueError(f"图元 #{i} 引用了未定义图层 {shape.layer!r}")
        for i, dim in enumerate(self.dimensions):
            if dim.layer not in known:
                raise ValueError(f"标注 #{i} 引用了未定义图层 {dim.layer!r}")

    def layer_by_name(self, name: str) -> Layer:
        for layer in self.layers:
            if layer.name == name:
                return layer
        raise KeyError(f"未定义图层 {name!r}")

    def bounds(self) -> tuple[float, float, float, float]:
        """返回所有图元+标注点的包围盒 (minx, miny, maxx, maxy)。"""
        xs: list[float] = []
        ys: list[float] = []

        def add_point(x: float, y: float) -> None:
            xs.append(float(x))
            ys.append(float(y))

        for shape in self.shapes:
            g = shape.geometry
            kind = shape.kind
            if kind == "line":
                add_point(g["x1"], g["y1"])
                add_point(g["x2"], g["y2"])
            elif kind in ("circle", "arc", "ellipse"):
                cx, cy = g["cx"], g["cy"]
                r = g.get("r", g.get("major", 0))
                add_point(cx - r, cy - r)
                add_point(cx + r, cy + r)
            elif kind == "rectangle":
                x, y, w, h = g["x"], g["y"], g["width"], g["height"]
                for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
                    add_point(px, py)
            elif kind == "polyline":
                for px, py in g["points"]:
                    add_point(px, py)
            elif kind == "text":
                add_point(g["x"], g["y"])

        for dim in self.dimensions:
            for point in (dim.p1, dim.p2, dim.base, dim.center):
                if point is not None:
                    add_point(point[0], point[1])

        if not xs:
            return (0.0, 0.0, 100.0, 100.0)
        return (min(xs), min(ys), max(xs), max(ys))

"""CAD 导出后端集合。"""

from .dxf import export_dxf
from .svg import export_svg

EXPORTERS = {
    "dxf": export_dxf,
    "svg": export_svg,
}


def export(drawing, path: str, fmt: str | None = None) -> None:
    """按扩展名或显式格式导出图纸。"""
    if fmt is None:
        fmt = path.rsplit(".", 1)[-1].lower()
    fmt = fmt.lower()
    if fmt not in EXPORTERS:
        raise ValueError(f"不支持的格式 {fmt!r}，可选：{sorted(EXPORTERS)}")
    EXPORTERS[fmt](drawing, path)

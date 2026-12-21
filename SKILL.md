---
name: cad-drafting-skill
description: 根据结构化规格或自然语言描述生成二维 CAD 图纸，支持基本图元（线/圆/圆弧/矩形/多段线/椭圆/文字）、尺寸标注（线性/对齐/半径/直径）、图层设置（颜色/线型/线宽），并导出为 DXF 和 SVG。当用户要求"画一张 CAD 图""生成 DXF""绘制带标注的工程图""把描述转成图纸"或需要程序化生成二维图形时使用本 skill。
agent_created: true
---

# CAD Drafting Skill

## Overview

以声明式方式生成二维 CAD 图纸：先构建与格式无关的 `Drawing` 中间模型，再导出为 DXF（工程通用）或 SVG（网页预览）。核心代码在 `scripts/cad/`，CLI 为 `scripts/cad_cli.py`。

## When to use

- 用户要把文字描述 / 参数转成工程图（DXF/SVG）
- 需要批量、可复现地生成带图层和尺寸标注的图纸
- 需要把现有图纸规格（JSON）转成另一种格式

## Quick start

```bash
# 1. 安装依赖（仅需一次）
python -m pip install ezdxf

# 2. 由 JSON 规格生成 DXF
python scripts/cad_cli.py --spec assets/examples/plate_with_holes.json --out plate.dxf

# 3. 同时导出 DXF + SVG
python scripts/cad_cli.py --spec assets/examples/bracket.json --out bracket.dxf --out bracket.svg

# 4. 由自然语言描述生成
python scripts/cad_cli.py --describe "矩形 OUTLINE 0,0 100,60
圆 OUTLINE 50,30 10
线性标注 DIM 0,0 100,0 50,-15" --out out.svg
```

## Workflow

1. **确定输入方式**：复杂图纸用 JSON 规格（`--spec`）；简单图形用描述（`--describe`）。
2. **构建图纸**：调用 `build_from_spec(spec)` 或 `build_from_description(text)` 得到 `Drawing`。
3. **校验**：`drawing.validate()` 检查图层引用、必填参数、名称唯一性。
4. **导出**：`export(drawing, path)` 按扩展名选 DXF/SVG 后端，或 `--out` 指定多个。
5. **验证产物**：DXF 用 `ezdxf.readfile()` 回读；SVG 检查 XML 结构；详见 `references/verification.md`。

## Python API

```python
from cad import Drawing, build_from_spec, export

drawing = build_from_spec(spec_dict)
drawing.validate()
export(drawing, "out.dxf")
export(drawing, "out.svg")
```

也可直接编程构建：

```python
from cad import Drawing, export

d = Drawing(name="Simple")
d.add_layer(name="OUTLINE", color=7, linetype="CONTINUOUS", lineweight=0.35)
d.add_layer(name="DIM", color=5)
d.add_shape("rectangle", "OUTLINE", x=0, y=0, width=100, height=60)
d.add_shape("circle", "OUTLINE", cx=50, cy=30, r=10)
d.add_dimension("linear", "DIM", p1=(0, 0), p2=(100, 0), base=(50, -15))
export(d, "out.dxf")
```

## Supported entities

| 类型 | 关键参数 |
|------|----------|
| line | x1,y1,x2,y2 |
| circle | cx,cy,r |
| arc | cx,cy,r,start_angle,end_angle |
| rectangle | x,y,width,height,rotation? |
| polyline | points,closed |
| ellipse | cx,cy,major,minor,rotation? |
| text | x,y,text,height,rotation? |

尺寸标注：linear（p1,p2,base,angle）、aligned（p1,p2,distance）、radius（center,radius,angle）、diameter（center,radius,angle）。

图层属性：`color`（ACI 1-255 或 `#RRGGBB`）、`linetype`（见 `references/spec_format.md`）、`lineweight`（mm）。

## Description mini-language

`--describe` 每行一条命令，格式 `命令 图层 参数...`，坐标支持 `x,y` 或 `(x, y)`：

```
矩形 OUTLINE 0,0 100,60
圆 OUTLINE 50,30 10
圆弧 OUTLINE 50,30 10 0 90
线段 OUTLINE 0,0 100,0
线性标注 DIM 0,0 100,0 50,-15
半径标注 DIM 50,30 10 45
```

这是有意受限的便捷入口；复杂图形请用 JSON 规格。

## Extending

- **新增图元**：在 `scripts/cad/model.py` 的 `Shape.__post_init__` 增加 kind 及必填参数，在两个 exporter 中各加一个分支。
- **新增导出格式**：在 `scripts/cad/exporters/` 增加模块，实现 `export_xxx(drawing, path)`，并在 `exporters/__init__.py` 的 `EXPORTERS` 注册。
- **新增描述命令**：在 `builder.py` 的 `build_from_description` 增加分支。

## Resources

- `scripts/cad/model.py` — 数据模型（Drawing/Layer/Shape/Dimension）
- `scripts/cad/builder.py` — 规格/描述构建器
- `scripts/cad/exporters/` — DXF/SVG 导出后端
- `scripts/cad_cli.py` — CLI 入口
- `tests/test_cad.py` — 单元测试（11 项）
- `references/spec_format.md` — JSON 规格完整字段说明
- `references/verification.md` — 产物验证步骤
- `assets/examples/` — 可直接运行的示例规格

# cad-drafting-skill

一个声明式二维 CAD 图纸生成 skill：根据 JSON 规格或自然语言描述生成图纸，支持基本图元、尺寸标注、图层设置，导出为 DXF 和 SVG。

## 特性

- 与格式无关的中间模型 `Drawing`，一处构建、多处导出
- 图元：line / circle / arc / rectangle / polyline / ellipse / text
- 标注：linear / aligned / radius / diameter
- 图层：颜色（ACI 或 #RRGGBB）、线型、线宽
- 两种入口：完整 JSON 规格 + 受限自然语言描述
- DXF 走 ezdxf（工程通用），SVG 走纯标准库（便于预览）
- 单元测试覆盖构建、校验、两种导出与 CLI

## 目录结构

```
cad-drafting-skill/
├── SKILL.md                      # skill 入口与工作流
├── README.md                     # 本文件
├── requirements.txt              # 依赖
├── .gitignore
├── scripts/
│   ├── cad_cli.py                # CLI 入口
│   └── cad/
│       ├── __init__.py
│       ├── model.py              # Drawing/Layer/Shape/Dimension
│       ├── builder.py            # 规格/描述 → Drawing
│       └── exporters/
│           ├── __init__.py       # 导出器注册与分发
│           ├── dxf.py            # DXF 后端（ezdxf）
│           └── svg.py            # SVG 后端（标准库）
├── references/
│   ├── spec_format.md            # JSON 规格字段说明
│   └── verification.md           # 验证步骤
├── assets/
│   └── examples/
│       ├── plate_with_holes.json
│       └── bracket.json
└── tests/
    └── test_cad.py               # 11 项单元测试
```

## 安装

需要 Python 3.10+。

```bash
python -m pip install -r requirements.txt
```

作为 WorkBuddy skill 使用：把整个目录复制到 `~/.workbuddy/skills/cad-drafting-skill/`（用户级）或项目的 `.workbuddy/skills/`（项目级）。

## 使用

### CLI

```bash
# JSON 规格 → DXF
python scripts/cad_cli.py --spec assets/examples/plate_with_holes.json --out plate.dxf

# 一次导出两种格式
python scripts/cad_cli.py --spec assets/examples/bracket.json --out bracket.dxf --out bracket.svg

# 自然语言描述
python scripts/cad_cli.py --describe "矩形 OUTLINE 0,0 100,60
圆 OUTLINE 50,30 10
线性标注 DIM 0,0 100,0 50,-15" --out out.svg

# 仅校验 / 查看摘要
python scripts/cad_cli.py --spec assets/examples/bracket.json --validate-only --summary
```

### Python API

```python
from cad import Drawing, build_from_spec, export

d = build_from_spec(spec_dict)
d.validate()
export(d, "out.dxf")
export(d, "out.svg")
```

完整字段见 `references/spec_format.md`。

## 示例调用

`assets/examples/plate_with_holes.json` 生成一块 100×60 的板，四角 Ø12 孔，含中心线、文字与线性/直径标注：

```bash
python scripts/cad_cli.py --spec assets/examples/plate_with_holes.json \
  --out plate.dxf --out plate.svg --summary
```

`assets/examples/bracket.json` 生成一个 L 形支架，含多段线轮廓、隐藏线、半径标注。

## 验证

```bash
python -m unittest discover -s tests -v
```

详细步骤见 `references/verification.md`。

## 扩展

- 新增图元：`model.py` 的 `Shape.__post_init__` 加 kind 与必填参数，两个 exporter 各加分支。
- 新增导出格式：`scripts/cad/exporters/` 增加模块实现 `export_xxx(drawing, path)`，在 `exporters/__init__.py` 的 `EXPORTERS` 注册。
- 新增描述命令：`builder.py` 的 `build_from_description` 增加分支。

## 许可

MIT

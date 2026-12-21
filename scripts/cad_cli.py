#!/usr/bin/env python3
"""cad-drafting-skill 命令行入口。

用法：
  python scripts/cad_cli.py --spec spec.json --out out.dxf
  python scripts/cad_cli.py --spec spec.json --out out.svg --out out.dxf
  python scripts/cad_cli.py --describe "矩形 OUTLINE 0,0 100,60" --out out.svg
  python scripts/cad_cli.py --spec spec.json --validate-only
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# 允许从任意目录直接运行脚本
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cad import build_from_description, build_from_spec, export  # noqa: E402
from cad.exporters import EXPORTERS  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cad_cli",
        description="根据 JSON 规格或自然语言描述生成二维 CAD 图纸（DXF / SVG）",
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--spec", help="JSON 规格文件路径（与 --describe 互斥）")
    src.add_argument("--describe", help="自然语言描述文本（与 --spec 互斥）")
    src.add_argument("--describe-file", help="包含描述文本的文件路径")
    parser.add_argument(
        "--out", action="append", default=[],
        help="输出文件路径，可多次指定不同格式；未指定时打印摘要",
    )
    parser.add_argument("--format", help="强制导出格式（dxf/svg），默认按 --out 扩展名推断")
    parser.add_argument("--validate-only", action="store_true", help="只校验规格，不导出")
    parser.add_argument("--summary", action="store_true", help="打印图纸摘要")
    return parser


def load_drawing(args: argparse.Namespace):
    if args.spec:
        with open(args.spec, "r", encoding="utf-8") as fh:
            spec = json.load(fh)
        return build_from_spec(spec)
    if args.describe_file:
        with open(args.describe_file, "r", encoding="utf-8") as fh:
            return build_from_description(fh.read())
    return build_from_description(args.describe)


def print_summary(drawing) -> None:
    print(f"图纸: {drawing.name}")
    print(f"单位: {drawing.units}")
    print(f"图层: {', '.join(layer.name for layer in drawing.layers)}")
    print(f"图元: {len(drawing.shapes)}")
    print(f"标注: {len(drawing.dimensions)}")
    minx, miny, maxx, maxy = drawing.bounds()
    print(f"包围盒: ({minx:.2f}, {miny:.2f}) - ({maxx:.2f}, {maxy:.2f})")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        drawing = load_drawing(args)
        drawing.validate()
        if args.summary or not args.out and not args.validate_only:
            print_summary(drawing)
        if args.validate_only:
            print("校验通过")
            return 0
        for path in args.out:
            export(drawing, path, fmt=args.format)
            print(f"已导出: {path}")
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI 顶层统一报错
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

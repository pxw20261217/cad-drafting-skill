# JSON 规格格式

`--spec` 接受的 JSON 对象顶层字段：

| 字段 | 类型 | 默认 | 说明 |
|------|------|------|------|
| name | str | "Untitled" | 图纸标题 |
| units | str | "mm" | 单位：mm / cm / m / inch |
| variables | object | {} | 直接写入 DXF 文件头的变量，如 `{"$MEASUREMENT": 1}` |
| layers | array | 见下 | 图层定义 |
| shapes | array | [] | 图元 |
| dimensions | array | [] | 尺寸标注 |

## layers

每项字段：

| 字段 | 类型 | 默认 | 说明 |
|------|------|------|------|
| name | str | 必填 | 图层名，唯一 |
| color | int 或 str | 7 | ACI 索引 1-255，或 `#RRGGBB` |
| linetype | str | CONTINUOUS | 见下 |
| lineweight | float | 0.25 | 线宽，mm |
| description | str | "" | 图层说明 |

默认图层（未指定 layers 时）：OUTLINE / CENTER / DIM / HIDDEN。

可用线型：CONTINUOUS、CENTER、CENTERX2、CENTER2、DASHED、DASHEDX2、DASHED2、PHANTOM、PHANTOMX2、PHANTOM2、HIDDEN、HIDDENX2、HIDDEN2、DOT、DOTX2、DOT2。

常用 ACI 颜色：1 红、2 黄、3 绿、4 青、5 蓝、6 品红、7 黑/白、8 深灰、9 浅灰。

## shapes

每项用 `type` 指定类型，`layer` 指定图层名，其余为该类型参数：

| type | 参数 |
|------|------|
| line | x1, y1, x2, y2 |
| circle | cx, cy, r |
| arc | cx, cy, r, start_angle, end_angle（角度制，逆时针） |
| rectangle | x, y, width, height, rotation?（角度制） |
| polyline | points: [[x,y], ...], closed?: bool |
| ellipse | cx, cy, major, minor, rotation? |
| text | x, y, text, height, rotation? |

## dimensions

每项用 `type` 指定类型，`layer` 指定图层名（默认 DIM）：

| type | 参数 |
|------|------|
| linear | p1:[x,y], p2:[x,y], base:[x,y], angle?: 0 或 90, text? |
| aligned | p1, p2, distance:float, text? |
| radius | center:[x,y], radius:float, angle?:角度, text? |
| diameter | center:[x,y], radius:float, angle?:角度, text? |

`text` 省略时使用测量值。`%%c` 在 DXF 中渲染为直径符号 Ø。

## 完整示例

```json
{
  "name": "Plate",
  "units": "mm",
  "layers": [
    {"name": "OUTLINE", "color": 7, "linetype": "CONTINUOUS", "lineweight": 0.35},
    {"name": "DIM", "color": "#0000FF"}
  ],
  "shapes": [
    {"type": "rectangle", "layer": "OUTLINE", "x": 0, "y": 0, "width": 100, "height": 60},
    {"type": "circle", "layer": "OUTLINE", "cx": 50, "cy": 30, "r": 10}
  ],
  "dimensions": [
    {"type": "linear", "layer": "DIM", "p1": [0,0], "p2": [100,0], "base": [50,-15]}
  ]
}
```

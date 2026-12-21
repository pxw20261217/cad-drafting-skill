# 产物验证步骤

生成 DXF/SVG 后，按下列步骤确认文件有效。

## 1. 运行测试套件

```bash
python -m unittest discover -s tests -v
```

预期：11 项测试全部 OK。

## 2. 校验 skill 结构

```bash
python <skill-creator>/scripts/quick_validate.py .
```

预期：通过 YAML frontmatter、命名、目录结构检查。

## 3. DXF 回读验证

```bash
python -c "
import ezdxf
doc = ezdxf.readfile('plate.dxf')
print('DXF 版本:', doc.dxfversion)
print('图层:', [l.dxf.name for l in doc.layers])
print('模型空间实体数:', len(list(doc.modelspace())))
"
```

预期：无异常，图层与实体数符合规格。也可用 LibreCAD / QCAD / AutoCAD 打开确认可视化。

## 4. SVG 结构验证

```bash
python -c "
import xml.etree.ElementTree as ET
root = ET.parse('plate.svg').getroot()
print('viewBox:', root.get('viewBox'))
print('图元数:', len(list(root.iter('line'))) + len(list(root.iter('circle'))))
"
```

预期：XML 可解析，viewBox 非空，图元数 > 0。可用浏览器直接打开预览。

## 5. CLI 端到端

```bash
python scripts/cad_cli.py --spec assets/examples/plate_with_holes.json \
  --out plate.dxf --out plate.svg --summary
```

预期：退出码 0，打印图纸摘要，两个文件均生成且体积 > 0。

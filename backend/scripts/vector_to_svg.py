"""Android VectorDrawable XML -> inline SVG (same paths, colours, gradients). Prints a Python dict literal."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

A = "{http://schemas.android.com/apk/res/android}"
AAPT = "{http://schemas.android.com/aapt}"


def color(value, tint):
    if value is None or value == "@android:color/transparent":
        return "none"
    if tint:
        return "currentColor"
    v = value.lstrip("#")
    if len(v) == 8:
        a, rgb = int(v[:2], 16), v[2:]
        return f"#{rgb}" if a == 255 else f"rgba({int(rgb[0:2],16)},{int(rgb[2:4],16)},{int(rgb[4:6],16)},{a/255:.3f})"
    return "#" + v


def convert(path: Path, prefix: str, tint: bool):
    root = ET.parse(path).getroot()
    w, h = root.get(A + "viewportWidth"), root.get(A + "viewportHeight")
    defs, body, n = [], [], [0]

    def walk(node, out):
        for child in node:
            tag = child.tag
            if tag == "group":
                tx, ty = child.get(A + "translateX", "0"), child.get(A + "translateY", "0")
                inner = []
                walk(child, inner)
                out.append(f'<g transform="translate({tx} {ty})">' + "".join(inner) + "</g>")
            elif tag == "path":
                attrs = [f'd="{child.get(A + "pathData")}"']
                fill = child.get(A + "fillColor")
                for attr in child.findall(AAPT + "attr"):
                    grad = attr.find("gradient")
                    if grad is not None and attr.get("name") == "android:fillColor":
                        n[0] += 1
                        gid = f"{prefix}{n[0]}"
                        stops = "".join(f'<stop offset="{i.get(A + "offset")}" stop-color="{color(i.get(A + "color"), False)}"/>'
                                        for i in grad.findall("item"))
                        defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{grad.get(A + "startX")}" '
                                    f'y1="{grad.get(A + "startY")}" x2="{grad.get(A + "endX")}" y2="{grad.get(A + "endY")}">{stops}</linearGradient>')
                        fill = f"url(#{gid})"
                attrs.append(f'fill="{fill if (fill or "").startswith("url") else color(fill, tint)}"')
                stroke = child.get(A + "strokeColor")
                if stroke:
                    attrs.append(f'stroke="{color(stroke, tint)}" stroke-width="{child.get(A + "strokeWidth", "1")}"')
                    if child.get(A + "strokeLineCap"):
                        attrs.append(f'stroke-linecap="{child.get(A + "strokeLineCap")}"')
                    if child.get(A + "strokeLineJoin"):
                        attrs.append(f'stroke-linejoin="{child.get(A + "strokeLineJoin")}"')
                if child.get(A + "fillType") == "evenOdd":
                    attrs.append('fill-rule="evenodd"')
                out.append("<path " + " ".join(attrs) + "/>")

    walk(root, body)
    return (f'<svg viewBox="0 0 {w} {h}" aria-hidden="true" focusable="false">'
            + (f"<defs>{''.join(defs)}</defs>" if defs else "") + "".join(body) + "</svg>")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    out = {}
    for name in sys.argv[2:]:
        tint = not name.startswith(("maitri_logo", "maitri_wordmark", "maitri_map_"))
        out[name] = convert(folder / f"{name}.xml", name.replace("maitri_", "g") + "_", tint)
    for k, v in out.items():
        print(f"{k.upper()} = {v!r}")

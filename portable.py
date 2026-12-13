"""Build a standalone, offline 3D viewer of the seed 42 simulation traces."""

import json, base64
from pathlib import Path
from visionpick.cell import run, SCENARIOS


def build():
    content = {}
    images = {}
    for s in SCENARIOS:
        for method in ["best", "medium", "fixed", "direct"]:
            data = run(42, s, method)
            data["photos"] = [images.setdefault(p, len(images)) for p in data["photos"]]
            content[s + "|" + method] = data

    def read(name):
        return (Path("web") / name).read_text(encoding="utf-8")

    html = read("index.html").replace(
        '<link rel="stylesheet" href="style.css">',
        "<style>" + read("style.css") + "</style>",
    )
    init = (
        "window.traces="
        + json.dumps(content)
        + ";const images="
        + json.dumps(list(images))
        + ";for(let item of Object.values(window.traces))item.photos=item.photos.map(i=>images[i]);"
    )
    init += (
        "const threeURL=URL.createObjectURL(new Blob([atob('"
        + base64.b64encode(Path("web/three.js").read_bytes()).decode()
        + "')],{type:'text/javascript'}));"
    )
    scene = (
        read("scene.js")
        .replace("import * as T from './three.js'", "const T=await import(threeURL)")
        .replace("export function build", "function build")
    )
    script = read("ui.js").replace("(await import('./scene.js')).build()", "build()")
    html = html.replace(
        '<script type="module" src="ui.js"></script>',
        '<script type="module">' + init + scene + script + "</script>",
    )
    html = html.replace("Run simulation ↗", "Load trace ↗")
    Path("VisionPick.html").write_text(
        html + "<!--" + read("THREE-LICENSE.txt") + "-->", encoding="utf-8"
    )


if __name__ == "__main__":
    build()

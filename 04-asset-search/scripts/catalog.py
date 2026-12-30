"""Portable catalog. Inputs are replaceable; no live engine or platform queries."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from evidence import LABELS, classify, sort_key, stats_for


def read_json(path):
    return Path(path).read_text(encoding="utf-8-sig")


def load_manifest(path):
    """Portable facts adapter. Do not import approvals, evidence or local paths."""
    data = json.loads(read_json(path))
    if not isinstance(data, list) or not data:
        raise ValueError("清单必须是非空数组")
    rows, seen = [], set()
    for pos, raw in enumerate(data, 1):
        if not isinstance(raw, dict) or not all(isinstance(raw.get(k), str) and raw[k].strip()
                                               for k in ("name", "path", "cls")):
            raise ValueError(f"清单第 {pos} 项缺 name、path 或 cls")
        key = raw["path"].casefold()
        if key in seen:
            raise ValueError(f"清单路径重复 {key}")
        seen.add(key)
        row = {k: raw[k] for k in ("name", "path", "cls")}
        for k in ("parent", "native_parent"):
            if not isinstance(raw.get(k, ""), str):
                raise ValueError(f"清单第 {pos} 项 {k} 非字符串")
            if raw.get(k):
                row[k] = raw[k]
        for k in ("refs", "components"):
            values = raw.get(k, [])
            if not isinstance(values, list) or not all(isinstance(t, str) for t in values):
                raise ValueError(f"清单第 {pos} 项 {k} 非字符串数组")
            if values:
                row[k] = values
        rows.append(row)
    return rows


def save(path, data):
    """Replace complete outputs only. Never follow an existing output symlink."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data if isinstance(data, bytes) else data.encode("utf8"))
    Path(tmp.name).replace(path)


def thumbnails(items, roots, out):
    from ue_package import read_thumbnail

    directory = roots["Game"] / "Thumbnail"
    images = {p.stem.casefold(): p for p in directory.iterdir()
              if p.suffix.lower() == ".png" and not p.is_symlink() and p.is_file()
              } if directory.is_dir() else {}
    count = Counter(i["name"].casefold() for i in items if i["kind"] in ("object", "bp"))
    if (out / "thumbs").resolve() != out.resolve() / "thumbs":
        raise ValueError("缩略图目录不能是链接")
    for item in items:
        if item["kind"] not in ("object", "bp", "mesh"):
            continue
        key = item["name"].casefold()
        data = None
        if item["kind"] != "mesh" and count[key] == 1 and key in images:
            try:
                with images[key].open("rb") as file:
                    data = file.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
                    data = None
            except OSError:
                pass
        if not data:
            _, mount, relative = item["path"].split("/", 2)
            try:
                data = read_thumbnail(roots[mount] / (relative + ".uasset"))
            except (ValueError, OSError, IndexError, OverflowError):
                continue
            if not data:
                continue
            item["embedded"] = True
        ext = ".jpg" if data.startswith(b"\xff\xd8") else ".png"
        name = "thumbs/" + sha256(data).hexdigest()[:32] + ext
        if not (out / name).is_file() or (out / name).is_symlink():
            save(out / name, data)
        item["thumb"] = name


def render(data):
    template = Path(__file__).with_name("catalog.html").read_text("utf8")
    if template.count("__CATALOG_JSON__") != 1:
        raise ValueError("离线页模板异常")
    packed = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    safe = packed.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return packed, template.replace("__CATALOG_JSON__", safe)


def browse_order(items):
    """Lead with varied examples so a large furniture family cannot fill page one."""
    items.sort(key=sort_key)
    picked = {}
    for ability in ("liquid", "open", "sit", "cut", "flow", "light", "button", "media", "grip", "container"):
        pool = [i for i in items if i["kind"] == "object" and ability in i.get("evidence", {})
                and i["path"] not in picked]
        if pool:
            item = min(pool, key=lambda i: (
                not bool(i.get("thumb")), not bool(i.get("tags")),
                i["evidence"][ability][0].startswith("父类 "),
                -len(i["evidence"]), -len(i["evidence"][ability]),
                -len(i.get("refs", [])), i["name"]))
            picked[item["path"]] = item
    return [*picked.values(), *(i for i in items if i["path"] not in picked)]


def build(rows, out, title, *, hints=None, extra=None, pictures=None):
    items = classify(rows, hints)
    if pictures:
        thumbnails(items, pictures, out)
    items = browse_order(items)
    stats = {**stats_for(items), **(extra or {})}
    data = {"schema": 1, "title": title, "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "labels": LABELS, "stats": stats, "items": items}
    packed, html = render(data)
    save(out / "index.json", packed)
    save(out / "index.html", html)
    return stats


def load_index(path):
    p = Path(path)
    data = json.loads(read_json(p / "index.json" if p.is_dir() else p))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("items"), list):
        raise ValueError("请指定本工具生成的 index.json 或其目录")
    return data

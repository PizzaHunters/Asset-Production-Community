"""Read-only UE project adapter. The catalog and task lookup run without UE."""
from __future__ import annotations

import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ue_package import read_package


def mounts(project, plugins=()):
    project = Path(project).resolve(strict=True)
    if project.is_file() and project.suffix.lower() == ".uproject":
        project = project.parent / "Content"
    if not project.is_dir():
        raise ValueError("请指定 .uproject 或 Content 目录")
    roots = {"Game": project}
    for location in plugins:
        location = Path(location).resolve(strict=True)
        descriptors = [location] if location.is_file() else sorted(location.rglob("*.uplugin"))
        if not descriptors:
            raise ValueError(f"找不到插件描述文件 {location}")
        for desc in descriptors:
            content = desc.parent / "Content"
            if desc.suffix.lower() != ".uplugin":
                raise ValueError(f"不是插件描述文件 {desc}")
            if not content.is_dir():
                continue
            if desc.stem.lower() in {s.lower() for s in roots}:
                raise ValueError(f"重复挂载点 {desc.stem}")
            roots[desc.stem] = content
    return roots


def _raise(error):
    raise error


def packages(roots):
    for mount, root in roots.items():
        for here, dirs, files in os.walk(root, onerror=_raise, followlinks=False):
            base = Path(here)
            dirs[:] = sorted(d for d in dirs if not (base/d).is_symlink()
                             and not getattr(base/d, 'is_junction', lambda: False)())
            for name in sorted(files):
                if name.lower().endswith(".uasset"):
                    path = base / name
                    if not path.is_symlink():
                        yield path, "/" + mount + "/" + path.relative_to(root).with_suffix("").as_posix()


def _read(pair):
    path, package = pair
    item = {"name": path.stem, "path": package}
    try:
        meta = read_package(path)
        cls = meta["cls"]
        item["cls"] = cls
        if cls.endswith("Blueprint"):
            for key in ("parent", "native_parent", "components", "component_templates"):
                if meta[key]:
                    item[key] = meta[key]
            item["refs"] = sorted({n for n, k in zip(meta["imports"], meta["import_classes"])
                                   if k == "Package" and n.startswith("/") and
                                   not n.startswith(("/Script/", "/Engine/")) and n != package})
            flags = meta["tags"].get("ClassFlags", "")
            if flags.isdecimal() and int(flags) & 1:
                item["abstract"] = True
    except (OSError, ValueError, OverflowError, IndexError) as exc:
        item.update(cls="", error=type(exc).__name__ if isinstance(exc, OSError) else str(exc)[:120])
    return item


def collect(roots, jobs=6):
    with ThreadPoolExecutor(max_workers=max(1, min(jobs, 16))) as pool:
        rows = list(pool.map(_read, packages(roots)))
    if not rows:
        raise ValueError("范围内没有 .uasset 文件，未生成索引")
    duplicates = [k for k, n in Counter(r['path'].casefold() for r in rows).items() if n > 1]
    if duplicates:
        raise ValueError(f"资产路径冲突 {duplicates[:3]}")
    return rows


def legacy_hints(root, rows):
    """Link historical keywords only by matching package and object names."""
    source = root / "Config" / "owlinfo.json"
    if not source.is_file():
        return {}, {}
    try:
        data = json.loads(source.read_text("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError
    except (OSError, ValueError):
        return {}, {"legacyError": True}
    paths = {r["path"].casefold() for r in rows}
    hints = {}
    for fields in data.values():
        if not isinstance(fields, dict):
            continue
        name = fields.get("Path")
        if not isinstance(name, str):
            continue
        key, dot, obj = name.casefold().partition(".")
        if key in paths and (not dot or key.rsplit("/", 1)[-1] == obj):
            hints[key] = [t for t in (fields.get("Type"), fields.get("owl"))
                          if isinstance(t, str) and t and t.lower() != "none"]
    return hints, {"legacyTotal": len(data), "legacyMatched": len(hints)}

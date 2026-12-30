"""Read-only short-name checks for proposed additions. Never audit historical names in bulk."""
from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
import re

PROJECT = Path("D:/TongSim/trunk/TongTestUE5.uproject")
INDEX = Path(__file__).resolve().parents[2] / "04-asset-search" / "local" / "TongSIM" / "index.json"
VALID = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*")


def proposed(task, *, include_instances=True):
    """Show intended outputs for planning. A parent material is a reference, not an output."""
    req = task["requirements"]
    ue = task.get("target", {}).get("ue") or {}
    names = [p["mesh"] for p in req["parts"]] + list(req["textures"])
    if ue.get("blueprint"):
        names.append(ue["blueprint"].rsplit("/", 1)[-1])
    return names + list(ue.get("instances", [])) if include_instances else names


def parse(text):
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError("请分批输入名称。")
    rows = [s.strip() for s in re.split(r"[\n,，;；]+", text) if s.strip()]
    if not rows or len(rows) > 200:
        raise ValueError("每次请输入 1 到 200 个拟新增名称，每行一个。")
    result = []
    for row in rows:
        leaf = row.replace(chr(92), "/").rsplit("/", 1)[-1]
        stem, dot, suffix = leaf.rpartition(".")
        if dot and (suffix.lower() in {"fbx", "png", "jpg", "jpeg", "tga", "tif", "tiff", "exr",
                                       "uasset", "umap"} or stem.casefold() == suffix.casefold()):
            leaf = stem
        result.append(leaf or row)
    return result


def _failed(error):
    raise error


def _walk(root):
    for base, dirs, files in os.walk(root, onerror=_failed, followlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        yield base, dirs, files


def _roots(project):
    yield "Game", project.parent / "Content"
    plugins = project.parent / "Plugins"
    if plugins.is_dir():
        for base, dirs, files in _walk(plugins):
            descriptors = [n for n in files if n.lower().endswith(".uplugin")]
            if descriptors:
                content = Path(base) / "Content"
                if content.is_dir():
                    for desc in descriptors:
                        yield Path(desc).stem, content
                dirs.clear()
            else:
                dirs[:] = [s for s in dirs if s.lower() not in {"intermediate", "binaries", "saved", "source"}]


def _live(project, wanted):
    """Only file and folder names are read. Unrelated existing duplicates never become issues."""
    hits = {name: set() for name in wanted}
    for mount, folder in _roots(project):
        for base, _, files in _walk(folder):
            for filename in files:
                stem, _, ext = filename.rpartition(".")
                normalized = stem.casefold()
                if ext.lower() in ("uasset", "umap") and normalized in hits:
                    rel = (Path(base) / stem).relative_to(folder).as_posix()
                    hits[normalized].add(f"/{mount}/{rel}")
    return hits


def _snapshot(index, wanted):
    raw = json.loads(index.read_text(encoding="utf-8-sig"))
    items = raw["items"]
    if not isinstance(items, list) or not items:
        raise ValueError("空索引")
    hits = {name: set() for name in wanted}
    for item in items:
        path = item["path"]
        name = item["name"].casefold()
        if not isinstance(path, str) or not path.startswith("/"):
            raise ValueError("无效索引")
        if name in hits:
            hits[name].add(path)
    return hits, str(raw.get("time") or "时间未知")[:19].replace("T", " ")


def lookup(wanted):
    try:
        if PROJECT.is_file() and (PROJECT.parent / "Content").is_dir():
            return "live", "已查 TongSIM 工程及项目内容插件的磁盘文件。写入前须在 UE 内再次核对。", _live(PROJECT, wanted)
    except OSError:
        pass
    try:
        hits, stamp = _snapshot(INDEX, wanted)
        return "index", f"仅查到本机索引（{stamp}），未核对实时工程。", hits
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return "unavailable", "未找到可用的 TongSIM 工程或本机索引。仅完成本批查重，工程名称占用情况未确认。", {}


def check(names):
    counts = Counter(n.casefold() for n in names)
    source, message, hits = lookup(counts)
    rows = []
    seen = set()
    for name in names:
        normalized = name.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        rows.append({"name": name, "paths": sorted(hits.get(normalized, ())), "count": counts[normalized],
                     "invalid": not bool(VALID.fullmatch(name))})
    return {"source": source, "message": message, "rows": rows}


def inspect_files(report):
    files = list(report["inputs"])
    names = [Path(rel).stem for rel in files]
    loc = {name.casefold(): rel for name, rel in zip(names, files)}
    names.extend(report["rules"].get("blueprints", []))
    if not names:
        return
    result = check(names)
    report["name_check"] = result
    for row in result["rows"]:
        if not row["paths"]:
            continue
        name = row["name"]
        label = loc.get(name.casefold(), name)
        report["issues"].append({
            "group": "naming", "code": "project_name_taken", "file": label, "severity": "error",
            "message": f"新增名称 {name} 已被占用。已有路径 " + "、".join(row["paths"]),
            "fix": "新资源请另取全项目唯一名称。直接复用时只引用原资源，不再导入同名副本。"})
        report["checks"]["naming"] = False
        report["errors"] += 1
    if result["source"] != "live":
        report["issues"].append({"group": "naming", "code": "name_scope", "severity": "warning",
                                "file": "工程查重", "message": result["message"],
                                "fix": "在工程可用时再次检查，创建前以 UE 工程内核对为准。"})
        report["warnings"] += 1
    if not report["incomplete"]:
        report["status"] = "fail" if report["errors"] else "review" if report["warnings"] else "pass"

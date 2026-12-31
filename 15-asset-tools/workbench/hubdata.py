"""Read the local TongSIM workbench inventory without traversing links or UE content."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re
import stat


GROUPS = {
    "01-asset-standards": "资产制作规范",
    "02-interaction": "交互资产配置",
    "03-miscellaneous": "其他内容配置",
    "04-effects": "特效配置",
    "05-audio": "音频配置",
    "06-ta-tools": "TA 工具",
    "07-troubleshooting": "问题排查",
    "08-examples": "制作示例",
    "09-acceptance": "验收",
    "10-references": "查阅文档",
}


def _child(base, *names, directory=False):
    """All callers supply a trusted base and individual local names."""
    if base is None:
        return None
    try:
        for i, name in enumerate(names):
            base = base / name
            info = base.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return None
            expected = stat.S_ISDIR if directory or i < len(names) - 1 else stat.S_ISREG
            if not expected(info.st_mode):
                return None
        return base
    except OSError:
        return None


def _list(base, pattern, *, directory=False):
    if base is not None:
        try:
            for entry in sorted(base.glob(pattern)):
                found = _child(base, entry.name, directory=directory)
                if found:
                    yield found
        except OSError:
            return


def _date(path):
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


@lru_cache(maxsize=512)
def _metadata(page, source, kind, version):
    # Cache compact summaries only. The catalog header precedes its large items array.
    if kind == "catalog":
        with source.open("r", encoding="utf-8-sig") as stream:
            header = stream.read(8192)
        match = re.search(r'"stats"\s*:\s*\{\s*"total"\s*:\s*(\d+)', header)
        return dict(path=str(page), date=_date(page), count=int(match[1]) if match else 0)
    if kind == "doc":
        with source.open("r", encoding="utf-8-sig") as stream:
            title = stream.readline(512).strip().lstrip("# ").strip()
        return dict(path=str(page), name=re.sub(r"^\d+\s*[-.]\s*", "", title) or page.stem)
    if version[0] > 8 * 1024 * 1024:
        return None
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    if kind == "task":
        asset, state = data["asset"], data["state"]
        blueprint = (data.get("target", {}).get("ue") or {}).get("blueprint") or ""
        return dict(id=data["task_id"], name=asset.get("display_name") or asset["name"],
                    status=state["status"], stage=state["stage"], revision=state["revision"],
                    path=str(page), summary=asset.get("brief") or "", target=blueprint)
    row = dict(path=str(page), date=_date(page), scope="")
    if kind == "bp":
        name = data["blueprint"].rsplit("/", 1)[-1].removeprefix("file:")
        actions = sum(i["key"].startswith("interaction.") for i in data["items"])
        title = data.get("title")
        prefix = f"{title} · " if title and title != name else ""
        detail = f"{prefix}{actions} 个动作 · {len(data['items'])} 项检查"
        scope = data["scope"]
        if scope not in {"reference", "standalone", "target"}:
            return None
        unresolved = not data.get("exists", True) or data.get("record", {}).get("scope") == "unresolved"
        row.update(kind="bp", name=name, scope=scope,
                   state="incomplete" if unresolved else "pending", detail=detail)
    else:
        state = "example" if kind == "example" else data["status"]
        if state not in {"pass", "fail", "review", "incomplete", "example"}:
            return None
        detail = f"{data['triangles']:,} 三角面 · {data['errors']} 个错误 · {data['warnings']} 个警告"
        values = [g["percent"] for g in data.get("uv_utilization", [])]
        if values:
            uv = f"最低利用率 {min(values)}%" if None not in values else "利用率未测全"
            detail += f" · UV0 {uv}"
        row.update(kind="qc", repaired=isinstance(data.get("repair"), dict), name=data.get("submission") or page.stem, state=state, detail=detail)
    return row


def _read(page, source, kind):
    if page and source:
        try:
            info = source.stat()
            stamp = page.stat().st_mtime_ns
            if result := _metadata(page, source, kind, (info.st_size, info.st_mtime_ns, stamp)):
                if all(isinstance(v, (str, int)) for v in result.values()):
                    if kind in {"bp", "qc", "example"}:
                        return dict(result, _stamp=stamp)
                    if kind in {"catalog", "doc"}:
                        # Same path can hold a new document or a regenerated offline page.
                        return dict(result, fileVersion=f"{stamp}:{info.st_mtime_ns}:{info.st_size}")
                    return dict(result)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError):
            pass
    return None


def _docs(root):
    spec = _child(root, "02-asset-specification", directory=True)
    readme = _child(spec, "README.md")
    if item := _read(readme, readme, "doc"):
        yield dict(item, group="规范总览")
    for folder, group in GROUPS.items():
        for page in _list(_child(spec, folder, directory=True), "*.md"):
            if item := _read(page, page, "doc"):
                yield dict(item, group=group)
    for module in ("07-asset-validation", "08-asset-repair", "10-asset-interaction", "09-asset-ue-import", "04-asset-search",
                   "03-asset-planning", "01-asset-production", "15-asset-tools"):
        page = _child(root, module, "使用说明.md")
        if not page and module in {"04-asset-search", "03-asset-planning", "01-asset-production"}:
            doc = {"04-asset-search": "search.md", "03-asset-planning": "planning.md",
                   "01-asset-production": "dispatch.md"}[module]
            page = _child(root, module, "references", doc)
        if item := _read(page, page, "doc"):
            yield dict(item, group="工具使用说明")


def scan(root: Path) -> dict:
    root = Path(root).absolute()
    workspace = _child(root, "16-asset-workspace", directory=True)
    tasks = []
    for folder in _list(workspace, "*", directory=True):
        path = _child(folder, "task.json")
        if task := _read(path, path, "task"):
            tasks.append(task)

    reports = []
    bp = _child(root, "10-asset-interaction", "local", directory=True)
    qc = _child(Path.home(), "Documents", "TongSIM-Validation", directory=True)
    for base, pattern, html, record, kind in (
        (bp, "*", "index.html", "interaction.json", "bp"),
        (qc, "check_*", "report.html", "report.json", "qc"),
    ):
        for folder in _list(base, pattern, directory=True):
            if report := _read(_child(folder, html), _child(folder, record), kind):
                reports.append(report)
    examples = _child(root, "07-asset-validation", "examples", directory=True)
    for page in _list(examples, "*.html"):
        if report := _read(page, _child(examples, page.stem + ".json"), "example"):
            reports.append(report)
    reports.sort(key=lambda r: r["_stamp"], reverse=True)
    for report in reports:
        del report["_stamp"]
    catalog = _child(root, "04-asset-search", "local", "TongSIM", directory=True)
    index = _read(_child(catalog, "index.html"), _child(catalog, "index.json"), "catalog")
    return dict(tasks=tasks, reports=reports, docs=list(_docs(root)), catalog=index)

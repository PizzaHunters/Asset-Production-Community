"""Build an offline inventory or look up BP candidates. Python 3.10+, stdlib only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from catalog import build, load_index, load_manifest, read_json, save
from evidence import LABELS, norm


ACTIONS = {
    "grab": "grip", "grip": "grip", "grasp": "grip", "抓取": "grip",
    "open": "open", "close": "open", "openclose": "open", "开合": "open",
    "container": "container", "putin": "container", "takeout": "container",
    "liquidlevel": "liquid", "液位": "liquid", "sit": "sit", "sitdown": "sit",
    "cut": "cut", "切割": "cut", "坐下": "sit", "lightcontrol": "light",
    "pressbutton": "button", "mediaplayback": "media",
}
KINDS = ("object", "interactive", "bp", "mesh", "all", "unknown")


def in_scope(item, kind):
    cls = item["kind"]
    return (kind == "all" or kind == cls or (kind == "bp" and cls == "object") or
            (kind == "interactive" and cls == "object" and bool(item.get("evidence"))))


def relevance(item, terms, include_path=True):
    name = norm(item["name"])
    tags = [norm(t) for t in item.get("tags", [])]
    points = 0
    for word in terms:
        if word == name:
            points += 120
        elif word in tags:
            points += 110
        elif word in name:
            points += 80
        elif any(word in tag for tag in tags):
            points += 70
        elif include_path and word in norm(item["path"]):
            points += 40
        else:
            return -1
    return points


def find(items, q="", kind="object", abilities=()):
    terms = [norm(s) for s in q.split() if norm(s)]
    if q.strip() and not terms:
        raise ValueError("关键词不包含可检索字符")
    required = set(abilities)
    hits = []
    for item in items:
        if not in_scope(item, kind) or not required.issubset(item.get("evidence", {})):
            continue
        score = relevance(item, terms) if terms else 0
        if score >= 0:
            hits.append((score, item))
    return [row for _, row in sorted(hits, key=lambda pair: -pair[0])]


def brief(item):
    return {k: item[k] for k in ("name", "kind", "path", "cls", "parent", "evidence", "notes")
            if k in item}


def task_search(data, task, limit=5):
    asset = task.get("asset")
    if not isinstance(asset, dict) or not task.get("task_id"):
        raise ValueError("请提供含 task_id 和 asset 的生产任务单")
    terms = {norm(asset[k]) for k in ("name", "display_name", "category")
             if isinstance(asset.get(k), str) and norm(asset[k])}
    if not terms:
        raise ValueError("任务缺少可检索的名称或类别")
    interactions = task.get("requirements", {}).get("interactions") or {}
    if not isinstance(interactions, dict):
        raise ValueError("requirements.interactions 必须为动作字典")
    wanted = {name: ACTIONS.get(norm(name)) for name in interactions}
    desired = set(wanted.values()) - {None}
    # Compare object type and action independently. A door is never a cap-removal match.
    ue = task.get("target", {}).get("ue") or {}
    bp = bool(interactions or ue.get("blueprint"))
    parts = {part["mesh"].casefold() for part in task.get("requirements", {}).get("parts", [])
             if isinstance(part, dict) and part.get("mesh")}
    meshes = {i["path"].casefold() for i in data["items"] if i["kind"] == "mesh"}

    def matches_parts(item):
        return [ref for ref in item.get("refs", []) if ref.casefold() in meshes
                and ref.rsplit("/", 1)[-1].casefold() in parts]

    candidates, examples = [], []
    for item in data["items"]:
        if not in_scope(item, "bp" if bp else "mesh"):
            continue
        if bp and (item["cls"] != "Blueprint" or item.get("abstract")):
            continue
        score = max(relevance(item, [term], False) for term in terms)
        evidence = item.get("evidence", {})
        shared = desired.intersection(evidence)
        part_hits = len(matches_parts(item)) if bp else int(item["name"].casefold() in parts)
        if score > 0 or part_hits:
            candidates.append(((part_hits, item["kind"] == "object", score, len(shared)), item))
        elif shared and item["kind"] == "object":
            examples.append((len(shared), item))
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    examples.sort(key=lambda pair: pair[0], reverse=True)
    result = []
    for _, item in candidates[:limit]:
        record = brief(item)
        if bp:
            record["mesh_references"] = matches_parts(item)
            record["matching_templates"] = [s for s in item.get("templates", [])
                                            if s.split(" · ")[0].casefold() in parts]
        record["hints"] = [name for name, k in wanted.items() if k in item.get("evidence", {})]
        record["no_evidence"] = [name for name in wanted if name not in record["hints"]]
        result.append(record)
    actions = {}
    for name, key in wanted.items():
        matches = [item for _, item in candidates if key and key in item.get("evidence", {})]
        references = [{"path": item["path"], "evidence": item["evidence"][key]}
                      for _, item in examples if key and key in item["evidence"]][:min(limit, 3)]
        actions[name] = {"requirement": interactions[name], "signal": key,
                         "candidate_hits": len(matches), "other_references": references,
                         "status": ("没有对应的静态规则，需人工核对" if not key else
                                    "同类候选有配置线索，待实测" if matches else "同类候选未发现对应线索")}
    return {"task_id": task["task_id"], "revision": task.get("state", {}).get("revision"),
            "source": data["title"], "snapshot": data["time"], "scope": "bp" if bp else "mesh",
            "total": len(candidates), "candidates": result, "actions": actions,
            "notice": "仅供选型。交互、规范和工程依赖均待验证，未决定复用，未更新任务状态。"}


def generate(args):
    target = args.out.resolve()
    if args.command == "scan":
        from collect import collect, mounts, legacy_hints
        roots = mounts(args.project, args.plugins)
        for root in roots.values():
            standalone = (root == roots["Game"] and args.project.is_dir()
                          and not any(root.parent.glob("*.uproject")))
            boundary = root if standalone else root.parent
            if target.is_relative_to(boundary.resolve()):
                raise ValueError("输出目录必须位于源工程和源插件之外")
    if (target / "index.html").exists() or (target / "index.json").exists():
        if not (target / "index.json").is_file():
            raise ValueError("输出目录已有其它页面，请改用独立目录")
        load_index(target)
    if args.command == "manifest":
        return build(load_manifest(args.file), target, args.title)
    rows = collect(roots, args.jobs)
    hints, extra = legacy_hints(roots["Game"], rows) if args.legacy else ({}, {})
    return build(rows, target, args.title, hints=hints, extra={**extra, "mounts": list(roots)},
                 pictures=roots if args.thumbnails else None)


def main(argv=None):
    cli = argparse.ArgumentParser(description="独立资产检索与交互 BP 筛选")
    cmd = cli.add_subparsers(dest="command", required=True)
    scan = cmd.add_parser("scan", help="读取 UE 主工程，可指定额外插件")
    scan.add_argument("project", type=Path)
    scan.add_argument("--plugins", type=Path, action="append", default=[])
    scan.add_argument("--jobs", type=int, default=6)
    scan.add_argument("--legacy", action="store_true", help="补充旧 owlinfo 检索词")
    scan.add_argument("--thumbnails", action="store_true", help="复制已有缩略图，缺图时读取包内预览")
    manifest = cmd.add_parser("manifest", help="从独立 JSON 清单建库")
    manifest.add_argument("file", type=Path)
    for p in (scan, manifest):
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--title", default="TongSIM")
    lookup = cmd.add_parser("find", help="按名称、路径、能力交集查询")
    lookup.add_argument("query", nargs="?", default="")
    lookup.add_argument("--ability", action="append", choices=LABELS, default=[])
    lookup.add_argument("--kind", choices=KINDS, default="object")
    task = cmd.add_parser("task", help="读取 task.json，分列同类候选和跨类别参考")
    task.add_argument("task", type=Path)
    for p in (lookup, task):
        p.add_argument("--index", type=Path, required=True)
        p.add_argument("--limit", type=int, default=5)
        p.add_argument("--out", type=Path, help="另存新的 JSON 报告")
    args = cli.parse_args(argv)
    try:
        if args.command in ("scan", "manifest"):
            report = generate(args)
        else:
            if not 1 <= args.limit <= 500:
                raise ValueError("limit 范围为 1 到 500")
            data = load_index(args.index)
            if args.command == "find":
                hits = find(data["items"], args.query, args.kind, args.ability)
                report = {"total": len(hits), "results": [brief(i) for i in hits[:args.limit]]}
            else:
                report = task_search(data, json.loads(read_json(args.task)), args.limit)
            if args.out:
                if args.out.exists() or args.out.suffix.lower() != ".json":
                    raise ValueError("请另选尚不存在的 .json 报告路径")
                save(args.out, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        print(f"检索中止 · {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

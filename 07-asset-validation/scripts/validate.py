"""Standalone, read-only inspection of one submitted FBX or a delivery folder."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import tempfile

from file_audit import audit, limits
from render_audit import html
from scan_assets import discover

EXIT = {"pass": 0, "fail": 1, "review": 3, "incomplete": 4}


def load_task(path):
    def pairs(items):
        if len(items) != len(dict(items)):
            raise ValueError("任务单含重复字段。")
        return dict(items)
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=pairs)


def main():
    parser = argparse.ArgumentParser(description="单独检查交付目录或 FBX，不修改源文件或生产任务。")
    parser.add_argument("source", type=Path)
    parser.add_argument("--task", type=Path, help="可选任务单，只读取交付要求")
    parser.add_argument("--max-triangles", type=int, help="整包 LOD 0 三角面上限")
    parser.add_argument("--require-pbr", action="store_true", help="要求每组基础色、法线和 ORM 完整")
    parser.add_argument("--out", type=Path, help="报告父目录")
    parser.add_argument("--blender", help="Blender 可执行文件绝对路径")
    args = parser.parse_args()
    rules = limits(load_task(args.task) if args.task else None, args.max_triangles, args.require_pbr)
    src = args.source.expanduser().resolve(strict=True)
    out = (args.out or Path.home() / "Documents" / "TongSIM-Validation").expanduser().resolve()
    if out.is_relative_to(src):
        raise ValueError("请把报告目录放在送检目录之外，以免改动交付内容。")
    if src.is_file() and (rules["pbr"] or rules["textures"] or len(rules["models"] or []) > 1):
        raise ValueError("单个 FBX 只查模型。核对 PBR 或多文件任务时，请选整个交付文件夹。")
    files, skipped = discover(src)
    report = audit(files, rules, blender=args.blender, skipped=skipped)
    now = datetime.now().astimezone()
    report.update(submission=src.name, generated_at=now.isoformat(timespec="seconds"))
    out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=now.strftime("check_%Y%m%d_%H%M%S_"), dir=out))
    page, data = folder / "report.html", folder / "report.json"
    data.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    page.write_text(html(report, src.name, now.strftime("%Y-%m-%d %H:%M:%S %z")), encoding="utf-8")
    summary = {key: report[key] for key in ("status", "errors", "warnings", "incomplete", "triangles", "uv_utilization")}
    print(json.dumps({**summary, "html": str(page), "json": str(data)}, ensure_ascii=False))
    return EXIT[report["status"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"未生成报告。{exc}", file=sys.stderr)
        sys.exit(2)

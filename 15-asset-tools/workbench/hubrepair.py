"""Only run selected actions against known QC reports and user-picked originals."""
from datetime import datetime
import json
from pathlib import Path
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "08-asset-repair" / "scripts"))
import repair
from hubrun import _local


def read_report(page):
    folder = page.parent
    if page.name != "report.html" and folder.name != "examples":
        raise ValueError("仅文件质检报告支持修复。")
    path = page.with_suffix(".json")
    if not path.is_file() or path.resolve() != path or path.stat().st_size > 8 * 1024**2:
        raise ValueError("质检数据缺失或过大，请重新分批质检。")
    return json.loads(path.read_text(encoding="utf-8-sig"))


class RepairSession:
    def __init__(self):
        self.sources = {}
        self.plans = {}

    def bind(self, page, source):
        self.sources[page] = str(source)

    def preview(self, page):
        report = read_report(page)
        if report.get("repair") and page not in self.sources:
            # Repaired reports have a fixed sibling directory, never a path from a JSON field.
            delivery = page.parent / "delivery"
            if delivery.is_dir() and delivery.resolve() == delivery:
                self.bind(page, delivery)
        plan = repair.preview(report)
        self.plans[page] = plan["version"]
        return {**plan, "source": self.sources.get(page, ""), "skipped": len(report.get("skipped", [])),
                "count": len(report["inputs"]), "rules": report["rules"]}

    def apply(self, page, data, resolve):
        report = read_report(page)
        version = self.plans.get(page)
        if not version or data.get("version") != version or version != repair.preview(report)["version"]:
            raise ValueError("方案已变化，请重新预览。")
        selected = data.get("selected")
        repair.selected_actions(report, selected)
        source = self.sources.get(page)
        if data.get("source"):
            source = resolve(data["source"], "folder", "qc")
        src = _local(source, "送检原件")
        dest = (Path.home() / "Documents" / "TongSIM-Validation" /
                (datetime.now().strftime("check_%Y%m%d_%H%M%S_") + secrets.token_hex(6)))
        if dest.resolve().is_relative_to(src):
            raise ValueError("输出位置在送检目录内，请单独选择交付包。")
        files, skipped = repair.discover(src)
        if sorted(skipped) != sorted(report.get("skipped", [])):
            raise ValueError("送检目录内容已变化或选择了其他版本，请重新质检。")
        result = repair.execute(files, report, selected, dest)
        self.plans.pop(page, None)
        self.bind(dest / "report.html", dest / "delivery")
        return dest / "report.html", result["repair"]

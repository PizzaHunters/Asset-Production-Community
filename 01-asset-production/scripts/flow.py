"""Deterministic, side-effect-free routing for TongSIM asset tasks."""
import hashlib
import json
from pathlib import Path, PurePosixPath

from jsonschema import Draft202012Validator

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "task.schema.json").read_text("utf-8"))
TASK = Draft202012Validator(SCHEMA)
RESULT = TASK.evolve(schema=SCHEMA["$defs"]["result"])
OWNERS = {
    "plan": "asset-planning", "search": "asset-search", "concept": "asset-planning",
    "concept_review": "human", "model": "asset-modeling", "texture": "asset-texturing",
    "file_check": "asset-validation", "ue_import": "asset-ue-import",
    "interaction": "asset-interaction", "annotate": "asset-annotation",
    "ue_check": "asset-validation", "final_review": "human",
    "publish": "asset-publish", "repair": "asset-repair",
}
GATES = ("file_check", "ue_check")
FOLDERS = ("references", "concept", "source", "models", "textures", "validation", "preview", "output")
COMMON = {"task_id", "revision", "stage", "module", "actor", "outcome", "summary"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(validator, obj):
    error = next(validator.iter_errors(obj), None)
    if error:
        raise ValueError(f"{error.json_path}  {error.message}")


def plan_path(revision):
    return "source/plan.json" if revision == 0 else f"source/r{revision}/plan.json"


def unique_names(names):
    return len(names) == len({name.casefold() for name in names})


def safe_name(path):
    for part in path.split("/"):
        base = part.split(".")[0].upper()
        require(part and part == part.rstrip(" .") and base not in
                {"CON", "NUL", "AUX", "PRN", "CONIN$", "CONOUT$"} and
                not (base.startswith(("COM", "LPT")) and base[3:].isdigit()),
                f"不支持的文件名 {path}")


class Flow:
    def __init__(self, task):
        validate(TASK, task)
        self.task = task
        self.req = task["requirements"]
        self.policy = task["workflow"]
        self.target = task["target"]
        self.meshes = [part["mesh"] for part in self.req["parts"]]
        self.maps = self.req["textures"]
        if self.target["ue"]:
            require(unique_names(self.target["ue"]["instances"]), "材质实例名称重复")
        safe_name(task["task_id"])
        for names in (self.meshes, self.maps, task["asset"]["references"]):
            require(unique_names(names), "名称重复，Windows 不区分大小写")
        for path in task["asset"]["references"]:
            safe_name(path)
            require(path.startswith("references/"), "附件应放在 references/ 下")
        inputs = {k: v for k, v in task.items() if k not in ("history", "state")}
        self.input_hash = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
        self.stage, self.revision, self.blocked = "plan", 0, False
        self.strategy = "create" if not self.policy["search"] else None
        self.repair_gate = None
        self.repairs = dict.fromkeys(GATES, 0)
        self.active = {}  # Effective receipts only. Superseded receipts remain in history.
        self.used_paths = set()
        for entry in task["history"]:
            require(entry["input_hash"] == self.input_hash, "任务需求已变化，请新建版本")
            self.consume(entry["result"], entry["files"])
        require(self.state() == task["state"], f"当前状态与历史不一致，应为 {self.state()}")

    def route(self, strategy=None):
        route = ["plan"]
        if self.policy["search"]:
            route.append("search")
        if self.policy["concept_review"]:
            route.extend(["concept", "concept_review"])
        if (strategy or self.strategy) != "reuse":
            route.append("model")
            if self.maps:
                route.append("texture")
        route.append("file_check")
        if self.target["ue"]:
            route.append("ue_import")
            if self.req["interactions"]:
                route.append("interaction")
        if self.target["annotation"]:
            route.append("annotate")
        if self.target["ue"]:
            route.append("ue_check")
        route.append("final_review")
        if self.target["publish"]:
            route.append("publish")
        return route + ["done"]

    def state(self):
        status = "ready"
        if self.blocked:
            status = "blocked"
        elif self.stage == "done":
            status = "completed"
        elif OWNERS[self.stage] == "human":
            status = "waiting_review"
        return {"revision": self.revision, "status": status, "stage": self.stage}

    def checks(self, stage=None):
        stage = stage or self.stage
        if stage == "file_check":
            return ["naming", "transforms", "topology", "uv"] + (["textures"] if self.maps else [])
        if stage == "ue_check":
            return ["scale", "materials", "collision", "dependencies"] + [
                "interaction." + key for key in self.req["interactions"]]
        return []

    def effective_files(self):
        # File repair provides a complete replacement set, even for a reused asset.
        replaced = "file_check:repair" in self.active
        for key, entry in self.active.items():
            files = entry["files"]
            if replaced and key in ("search", "model", "texture"):
                files = {p: h for p, h in files.items() if not p.startswith(("models/", "textures/"))}
            if files:
                yield key, files

    def interaction_delivery(self):
        package = self.target["ue"]["blueprint"]
        name = package.rsplit("/", 1)[-1]
        return {"base_class": "/Script/GrpcComponents.BaseObject",
                "thumbnail": {"file": name + ".png", "width": 512, "height": 512, "transparent": True},
                "annotation": name + ".json"}

    def interaction_paths(self):
        delivery = self.interaction_delivery()
        return [f"preview/r{self.revision}/{delivery['thumbnail']['file']}",
                f"output/r{self.revision}/{delivery['annotation']}",
                f"validation/r{self.revision}/components.json"]

    def describe(self):
        result = {"task_id": self.task["task_id"], **self.state(),
                  "module": "human" if self.blocked else OWNERS.get(self.stage),
                  "route": self.route(), "strategy": self.strategy,
                  "checks": self.checks(), "repair_gate": self.repair_gate,
                  "repairs": self.repairs, "active_outputs": {
                      k: list(files) for k, files in self.effective_files()}}
        if self.stage == "interaction" and not self.blocked:
            delivery = self.interaction_delivery()
            result["interaction_delivery"] = {
                **delivery, "blueprint": self.target["ue"]["blueprint"],
                "outputs": self.interaction_paths(),
            }
        if self.blocked or self.stage == "repair":
            result["reason"] = self.task["history"][-1]["result"]["summary"]
        return result

    def check_outputs(self, r):
        paths = r["outputs"]
        stage = self.stage
        reuse = stage == "search" and r["strategy"] == "reuse"
        if stage == "plan":
            require(paths == [plan_path(self.revision)], "规划回执须单独交付 " + plan_path(self.revision))
        if stage == "file_check":
            require(paths == [f"validation/r{self.revision}/file_check.json"], "文件质检报告路径或版本错误")
        if stage in GATES or stage == "repair":
            require(any(p.startswith("validation/") for p in paths), "缺少 validation/ 下的报告")
        if stage == "concept":
            require(any(p.startswith("concept/") and PurePosixPath(p).suffix.lower() in
                        (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".exr") for p in paths),
                    "缺少 concept/ 下的效果图")
        if stage == "publish":
            require(any(p.startswith("output/") for p in paths), "缺少 output/ 下的发布凭据")
        file_repair = stage == "repair" and self.repair_gate == "file_check"
        if stage == "repair" and not file_repair:
            require(not any(p.startswith(("models/", "textures/")) for p in paths),
                    "UE 修复不能修改源模型或贴图，请退回制作并重新质检")
        if stage == "model" or reuse or file_repair:
            files = [PurePosixPath(p).name for p in paths if p.startswith("models/") and p.lower().endswith(".fbx")]
            require(len(files) == len(self.meshes), "FBX 数量与任务单不符")
            for name in self.meshes:
                require(name + ".fbx" in files, f"缺少 models/ 下的 {name}.fbx")
        if stage == "texture" or reuse or file_repair:
            files = [PurePosixPath(p).stem for p in paths if p.startswith("textures/")
                     and PurePosixPath(p).suffix.lower() in (".png", ".tga", ".exr", ".tif", ".tiff", ".jpg", ".jpeg")]
            require(len(files) == len(self.maps), "贴图数量与任务单不符")
            for name in self.maps:
                require(name in files, f"缺少 textures/ 下的 {name}")
        if stage in GATES and r["outcome"] == "done":
            require(all(r["checks"].values()) and set(self.checks()) <= r["checks"].keys(),
                    f"质检项未全部通过，要求 {self.checks()}")
            if stage == "file_check":
                require(set(r["triangles"]) == set(self.meshes), "面数统计与部件清单不一致")
                require(sum(r["triangles"].values()) <= self.req["max_triangles"],
                        "整件资产超过三角面上限，应提交 failed")

    def restart(self, stage):
        route = self.route()
        current = self.repair_gate or self.stage
        require(stage in route[:route.index(current) + 1] and OWNERS.get(stage) != "human",
                "返工必须回到当前或更早的生产步骤")
        for key in list(self.active):
            if key.split(":")[0] in route[route.index(stage):]:
                del self.active[key]
        if stage in ("plan", "search") and self.policy["search"]:
            self.strategy = None
        self.stage, self.blocked, self.repair_gate = stage, False, None

    def consume(self, r, files):
        """Replay exactly one receipt. Caller discards the flow on any error."""
        stage, outcome = self.stage, r["outcome"]
        require(stage != "done", "任务已结束")
        require((r["task_id"], r["revision"], r["stage"]) ==
                (self.task["task_id"], self.revision, stage), "任务、版本或阶段不匹配，重新读取 next")
        owner = "human" if self.blocked else OWNERS[stage]
        require(r["module"] == owner, f"当前只接收 {owner} 的结果")
        if self.blocked:
            allowed = {"resumed"}
        elif owner == "human":
            allowed = {"approved", "rejected"}
        else:
            allowed = {"done", "blocked"} | ({"failed"} if stage in GATES else set())
        require(outcome in allowed, f"当前允许的结果为 {sorted(allowed)}")
        fields = set(COMMON)
        if outcome in ("done", "failed"):
            fields.add("outputs")
            if stage == "search":
                fields.add("strategy")
                if r["strategy"] != "create":
                    fields.add("source")
            if stage in GATES:
                fields.add("checks")
                if stage == "file_check":
                    fields.add("triangles")
                if outcome == "failed":
                    fields.add("auto_fix")
        elif outcome == "resumed":
            fields.add("restart_from")
        require(not set(r) - fields, f"此步骤不接受字段 {sorted(set(r) - fields)}")
        paths = r.get("outputs", [])
        require(set(paths) == set(files) and unique_names(paths), "文件摘要与交付清单不匹配")
        for path in paths:
            safe_name(path)
            require(path.split("/")[0] in FOLDERS[1:] and "/" in path, f"请使用指定的交付子目录 {path}")
            require(path.casefold() not in self.used_paths, f"交付路径已使用 {path}")
            folder = path.split("/")[0]
            if folder in ("textures", "models"):
                require(stage == ("model" if folder == "models" else "texture") or
                        (stage == "search" and r.get("strategy") == "reuse") or
                        (stage == "repair" and self.repair_gate == "file_check"),
                        f"此步骤不能交付 {folder} 文件")
            self.used_paths.add(path.casefold())

        if outcome in ("blocked", "rejected"):
            self.blocked = True
        elif outcome == "resumed":
            self.restart(r["restart_from"])
        else:
            if outcome in ("done", "failed"):
                self.check_outputs(r)
            key = self.repair_gate + ":repair" if stage == "repair" else stage
            self.active[key] = {"result": r, "files": files}
            if outcome == "failed":
                if r.get("auto_fix") and self.repairs[stage] < self.policy["max_auto_repairs"]:
                    self.repairs[stage] += 1
                    self.repair_gate, self.stage = stage, "repair"
                else:
                    self.blocked = True
            elif stage == "repair":
                self.stage, self.repair_gate = self.repair_gate, None
            else:
                if stage == "search":
                    self.strategy = r["strategy"]
                route = self.route()
                self.stage = route[route.index(stage) + 1]
        self.revision += 1

"""Conservative discovery hints. No component proves a working interaction."""
from __future__ import annotations

import re
from collections import Counter

LABELS = {
    "grip": "握持姿态", "open": "开合", "container": "容器取放", "liquid": "内部液体",
    "flow": "出液特效", "sit": "坐下", "cut": "切割", "light": "灯光控制",
    "button": "按钮控制", "media": "媒体播放",
}
DIRECT = {
    "grip": "TWGripAnimComponent", "container": "GrpcContainerComponent",
    "liquid": "BP_TW_InternalWaterComponent_C", "flow": "BP_TW_LiquidFlowOutNiagaraComponent_C",
    "cut": "TSCutConfigMeshComponent", "light": "TTLightCtrlComponent",
    "button": "UButtonControlComponent", "media": "GrpcMediaComponent",
}
OBJECT_CLASSES = {"/Script/GrpcComponents." + s for s in (
    "BaseObject", "PlantItemActor", "EdibleObject", "TTFluidContainer", "SwingObject",
    "TWFarmCellActor", "TWFarmPlotInteractionActor",
)}
CHECKS = {
    "grip": "实测抓取点、跟手和释放，检查附属部件是否跟随。",
    "open": "实测转轴或滑轨、行程、碰撞和复位。",
    "container": "实测物品放入、取出和容器移动后的相对位置。",
    "liquid": "实测倾倒、剩余量与液面变化，检查停止后的稳定性。",
    "flow": "核对出液特效与实际流量、接收容器状态是否一致。",
    "sit": "实测角色落座、占用、起身和穿插。",
    "cut": "实测切割前后的模型、碰撞与状态变化。",
    "light": "实测开关、亮度和状态回读。",
    "button": "实测按钮触发、反馈和复位。",
    "media": "实测媒体源、播放和停止。",
}
# These are search synonyms only. Prefer the most specific name match.
WORDS = {
    "tongwater": "通院矿泉水 矿泉水 水瓶 瓶子",
    "mineralwater": "矿泉水瓶 矿泉水 水瓶 瓶子 bottle",
    "waterbottle": "水瓶 瓶子 bottle", "bottle": "瓶子 瓶装 水瓶",
    "washingmachine": "洗衣机", "washmachine": "洗衣机", "dishwasher": "洗碗机",
    "refrigerator": "冰箱 fridge", "fridge": "冰箱 refrigerator",
    "whitecup": "白杯 白色水杯 杯子 水杯", "cup": "杯子 水杯", "mug": "马克杯 水杯 杯子",
    "teacup": "茶杯 杯子", "drinkcontainer": "饮料瓶 饮品容器",
    "wateringcan": "洒水壶 水壶", "waterpot": "水壶", "waterdispenser": "饮水机",
    "walllamp": "壁灯 灯具", "waterkettle": "电水壶 水壶", "kettle": "水壶", "tap": "水龙头", "faucet": "水龙头", "blender": "搅拌机",
    "cupboard": "橱柜 柜子", "cabinet": "柜子 橱柜", "bathcabinet": "浴室柜 柜子", "closet": "衣柜 柜子",
    "wardrobe": "衣柜 柜子", "drawer": "抽屉", "bookcase": "书柜 书架", "shelf": "架子",
    "door": "门 房门", "window": "窗户 窗", "bedside": "床头柜 柜子",
    "chair": "椅子 座椅", "sofa": "沙发", "bench": "长椅 椅子", "stool": "凳子",
    "desk": "书桌 桌子", "coffeetable": "茶几 桌子", "diningtable": "餐桌 桌子",
    "table": "桌子", "bed": "床", "pillow": "枕头", "box": "盒子 箱子",
    "basket": "篮子", "tray": "托盘", "bowl": "碗", "plate": "盘子", "pan": "锅",
    "knife": "刀具 菜刀", "spoon": "勺子", "oven": "烤箱", "microwave": "微波炉",
    "sink": "水槽 洗手池", "toilet": "马桶", "bathtub": "浴缸", "towel": "毛巾",
    "lamp": "灯 灯具", "tablelamp": "台灯 灯具", "floorlamp": "落地灯 灯具",
    "tv": "电视机", "remotecontroller": "遥控器", "clock": "时钟", "computer": "电脑",
    "apple": "苹果 水果", "peach": "桃子 水果", "pear": "梨 水果", "bread": "面包",
    "eggplant": "茄子 蔬菜", "carrot": "胡萝卜 蔬菜", "milk": "牛奶",
    "toy": "玩具", "book": "书本", "plant": "植物", "vase": "花瓶", "wall": "墙体",
    "decoration": "装饰品", "floor": "地板", "curtains": "窗帘", "mirror": "镜子",
}


def norm(s):
    return re.sub(r"[\W_]+", "", s.casefold())


def synonyms(name, hints=()):
    tokens = [s.casefold() for s in re.split(r"[\W_]+", name) if s]
    pairs = [a + b for a, b in zip(tokens, tokens[1:])]
    keys = [t for t in (*pairs, *tokens) if t in WORDS]
    # Old classifications remain searchable, even when they disagree.
    historical = [norm(t) for t in hints if norm(t) in WORDS]
    primary = max(keys or historical, key=len, default="")
    tags = WORDS.get(primary, "").split() + list(hints)
    if primary:
        tags.append(primary)
    unique = {}
    for t in tags:
        unique.setdefault(t.casefold(), t)
    return list(unique.values())


def signals(row):
    comps = set(row.get("components", []))
    facts = {k: [c] for k, c in DIRECT.items() if c in comps}
    if "GrpcSwitchDoorComponent" in comps:
        facts["open"] = ["GrpcSwitchDoorComponent"]
    elif "GrpcSwitchMeshComponent" in comps:
        pair = [k for k in ("TongSimGripScript_DoorMeshComponent", "PhysicsConstraintComponent")
                if k in comps]
        if pair:
            facts["open"] = ["GrpcSwitchMeshComponent", *pair]
    if "AnimSlotComponent" in comps:
        clips = [ref.rsplit("/", 1)[-1] for ref in row.get("refs", [])]
        sit = [n for n in clips if re.search(r"^AM_(?:.*_)?Sit(?:_|$)", n, re.I)]
        if sit:
            facts["sit"] = ["AnimSlotComponent", *sit[:2]]
    return facts


def classify(rows, hints=None):
    hints = hints or {}
    blueprints = {r["path"].casefold(): r for r in rows if r["cls"] == "Blueprint"}
    result = []
    for row in rows:
        path, cls, name = row["path"], row["cls"], row["name"]
        kind = ("unknown" if not cls else "mesh" if cls == "StaticMesh" else
                "bp" if cls.endswith("Blueprint") else "other")
        item = dict(name=name, path=path, cls=cls or "未解析", kind=kind)
        result.append(item)
        if kind == "unknown":
            item["notes"] = ["无法读取资产类型，未推断交互。" + row.get("error", "")]
        if kind not in ("mesh", "bp"):
            continue
        tags = synonyms(name, hints.get(path.casefold(), []))
        if tags:
            item["tags"] = tags
        if kind != "bp":
            continue
        for key in ("parent", "native_parent", "components", "refs"):
            if row.get(key):
                item[key] = row[key]
        details = [n.removesuffix("_GEN_VARIABLE") + " · " + c
                   for n, c in row.get("component_templates", {}).items()
                   if n.endswith("_GEN_VARIABLE") and c not in ("SceneComponent", "ArrowComponent")]
        if details:
            item["templates"] = details
        if cls != "Blueprint":
            continue
        notes = []
        evidence = signals(row)
        chain, seen = [row], {path.casefold()}
        while True:
            parent = chain[-1].get("parent", "")
            key, _, generated = parent.casefold().partition(".")
            if not key or key.startswith("/script/"):
                break
            ancestor = blueprints.get(key)
            if not ancestor or (generated and generated != ancestor["name"].casefold() + "_c"):
                notes.append("父蓝图未匹配，继承关系待核对。")
                break
            if key in seen or len(chain) >= 32:
                notes.append("父类链异常，已停止追溯。")
                break
            chain.append(ancestor)
            seen.add(key)
            for signal, sources in signals(ancestor).items():
                if signal not in evidence:
                    evidence[signal] = [f"父类 {ancestor['name']} · {s}" for s in sources]
        base = any(r.get("native_parent") in OBJECT_CLASSES or
                   r.get("parent") in OBJECT_CLASSES for r in chain)
        if row.get("abstract"):
            item["abstract"] = True
            notes.append("抽象类，仅可参考其结构。")
        elif base or evidence:
            item["kind"] = "object"
        if evidence:
            item["evidence"] = evidence
            notes.extend(CHECKS[k] for k in evidence)
        if "GrabHandleComponent" in row.get("components", []) and "grip" not in evidence:
            notes.append("通用抓取组件不足以确认物体可拿起。")
        if notes:
            item["notes"] = notes
    return result


def sort_key(item):
    tags = item.get("evidence", {})
    return (("object", "bp", "mesh", "other", "unknown").index(item["kind"]),
            not bool(tags), not bool(item.get("thumb")), -len(tags),
            item["name"].casefold(), item["path"].casefold())


def stats_for(items):
    counts = Counter(i["kind"] for i in items)
    abilities = Counter(k for i in items if i["kind"] == "object" for k in i.get("evidence", {}))
    return {"total": len(items), "object": counts["object"], "bp": counts["bp"] + counts["object"],
            "mesh": counts["mesh"], "unknown": counts["unknown"], "other": counts["other"],
            "evidence": sum(i["kind"] == "object" and bool(i.get("evidence")) for i in items),
            "abilities": dict(abilities), "thumbs": sum(bool(i.get("thumb")) for i in items)}

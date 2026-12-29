"""BP review suggestions. Static references never constitute a test result."""
import re

# Title, proposed expectation for standalone review, test, configuration.
_HINGE = ("将可动件挂在 GrpcSwitchMesh 下。Physics Constraint Name 对应轴心处的 "
          "PhysicsConstraint，按旋转方向设置 Max Open Angular or Distance。")
_SLIDE = ("把抽屉单独挂在 GrpcSwitchMesh 下。Physics Constraint Name 指向前面中心的 "
          "PhysicsConstraint，Door Type 用 Linear，Max Open Angular or Distance 填行程。")
_SEAT = "对齐 AnimSlotComponent 与座面，核对坐姿动画、朝向及 AnimSlotOccupancyComponent 的占用状态。"
_ACTIONS = {
    "Grab": ("抓取与释放", "抓取后跟手移动，释放后脱离，装配件保持相对位置。",
             "抓住主体，平移、旋转再放下。核对握持位置、附属件跟随和释放后的碰撞。",
             "将抓取点绑定到主体，核对可移动设置、碰撞及 TWGripAnimComponent 握姿。"),
    "RemoveCap": ("拆装瓶盖", "瓶盖取下后能单独移动，装回时与瓶口对齐。",
                  "固定瓶身取盖，分别移动两件。装回后旋转整瓶，复查对齐和跟随。",
                  "瓶身与瓶盖分别挂载，瓶口装配点对齐瓶盖旋转轴。拆下解除跟随，装回恢复。"),
    "LiquidLevel": ("液位变化", "液面与剩余量一致，停止倾倒后稳定，空瓶无残留液面。",
                    "记录初始残量，倾倒一部分再扶正，对比残量和液面。倒空后复查。",
                    "用 Food Energy 的 On Residue Volume Changed 驱动 BP_TW_InternalWaterComponent "
                    "的 Set Water Percent。液体网格轴心放在底部中心。"),
    "Flow": ("出液", "出液与实际流量同步，停流后特效结束。",
             "对准接收容器倾倒再停下，核对两侧残量和出液效果。",
             "检查 BP_TW_LiquidFlowOutNiagaraComponent 的出口位置和流量事件。"),
    "OpenLid": ("机盖开合", "机盖沿铰链转动，关闭后与机身对齐。",
                "打开机盖至限位，检查转轴和入口空间。关盖后再次打开，核对碰撞与复位。", _HINGE),
    "Open": ("开启", "可动件沿预定轴打开至限位，无穿插。",
             "从关闭状态打开到限位，记录实际角度，检查把手、碰撞及开启状态。", _HINGE),
    "Close": ("关闭", "可动件回到关闭位置，状态同步。",
              "从全开状态关闭，检查对齐、碰撞和关闭状态，再次尝试打开。", _HINGE),
    "OpenDrawer": ("抽屉抽拉", "抽屉沿单轴移动，到限位后能推回。",
                   "沿滑轨拉至限位，记录距离，推回并检查侧偏、穿插与关闭状态。", _SLIDE),
    "Container": ("容器取放", "物体能经入口放入、停留并取出，外部物体不计入。",
                  "放入测试物并松手，再取出。将测试物移到外壁旁，核对容器内外判定。",
                  "让 GrpcContainer 贴合内腔，侧壁和底部独立阻挡，入口留空。"),
    "LoadClothes": ("衣物取放", "衣物能放入滚筒，在筒底停留并取出。",
                    "开盖后放入衣物并松手，检查筒壁和筒底，再从入口取出并核对容器状态。",
                    "在滚筒下挂 GrpcContainer，范围避开机盖及筒壁，检查入口碰撞。"),
    "Start": ("启动设备", "按键启动后面板、滚筒转动和音效同步。",
              "关盖后按启动，核对面板、滚筒和音效。停止后再启动，检查状态同步。",
              "将 WidgetComponent 的面板按键绑定到启停事件，同步更新滚筒、界面和音效。"),
    "Sit": ("落座", "角色坐姿对齐座面，落座后座位被占用。",
            "从可用方向接近后坐下，检查姿态和穿插，再让另一角色尝试占用同一位置。", _SEAT),
    "Stand": ("起身", "角色起身后能离开，座位重新可用。",
              "从坐姿起身并走开，检查占用解除，换一名角色再次落座。", _SEAT),
    "Press": ("按钮触发", "按键响应与目标状态一致。", "按下并松开两次，逐次检查状态和反馈。",
              "核对按钮命中区域、绑定事件与状态回读。"),
    "Light": ("灯光控制", "灯光与开关状态一致。", "开灯、关灯，再开灯，核对亮度和状态。",
              "核对 TTLightCtrlComponent 与受控灯光的绑定。"),
    "Cut": ("切割", "切割后部件和碰撞随状态切换。", "沿指定位置切割，检查切面和各部件的碰撞。",
            "核对 TSCutConfigMeshComponent 的目标网格和切割范围。"),
    "Media": ("媒体播放", "媒体可播放、停止并重播。", "触发播放、停止和再次播放，核对画面与声音。",
              "核对 GrpcMediaComponent 的媒体源与控制事件。"),
}
_ALIASES = {"sitdown": "Sit", "standup": "Stand", "drawer": "OpenDrawer", "pulldrawer": "OpenDrawer",
            "抽屉": "OpenDrawer", "拉开抽屉": "OpenDrawer", "closedrawer": "Close", "closelid": "Close",
            "坐下": "Sit", "起身": "Stand", "抓取": "Grab", "开门": "Open", "关门": "Close"}
_IDS = {**{k.lower(): k for k in _ACTIONS}, **_ALIASES}
_SIGNALS = {"grip": "Grab", "liquid": "LiquidLevel", "flow": "Flow", "button": "Press",
            "light": "Light", "media": "Media", "cut": "Cut"}


def _clues(item):
    """Keep catalog evidence (including inherited signals) separate from task demands."""
    facts = item.get("evidence") or {}
    out = {_SIGNALS[k]: v for k, v in facts.items() if k in _SIGNALS and v}
    names = [s.rsplit("/", 1)[-1].split(".")[0] for s in item.get("refs", [])]
    templates = item.get("templates", [])
    meshes = {n.casefold(): n for n in names + [t.split(" · ")[0] for t in templates]
              if n.startswith("SM_")}
    for n in meshes:
        if n.endswith("_body") and n[:-5] + "_cap" in meshes:
            out["RemoveCap"] = [meshes[n], meshes[n[:-5] + "_cap"]]
            break
    if facts.get("sit"):
        out["Sit"] = out["Stand"] = facts["sit"]
    washer = "washingmachine" in item.get("name", "").lower() or any("washingmachine" in n for n in meshes)
    drawers = [v for k, v in meshes.items() if "drawer" in k]
    if facts.get("open"):
        if washer:
            out["OpenLid"] = facts["open"]
        elif drawers:
            out["OpenDrawer"] = [*facts["open"], *drawers]
        else:
            out["Open"] = out["Close"] = facts["open"]
    if facts.get("container"):
        out["LoadClothes" if washer else "Container"] = facts["container"]
    if washer:
        panel = [t for t in templates if t.endswith(" · WidgetComponent")]
        panel.extend(n for n in names if n.startswith("WBP_") and "washingmachine" in n.lower())
        if panel or "Press" in out:
            out["Start"] = [*panel, *out.pop("Press", [])]
    return out


def infer_actions(item) -> dict[str, str]:
    """Suggest what to test on one existing BP, without claiming any action works."""
    return {key: _ACTIONS[key][1] for key in _clues(item or {})}


def action_item(key, expected, item, parts):
    clues = _clues(item or {})
    token = re.sub(r"[ _-]", "", key.casefold())
    action = _IDS.get(token)
    meshes = [p["mesh"] for p in parts or []]
    drawer = "OpenDrawer" in clues or any("drawer" in m.casefold() for m in meshes)
    if action == "Open" and drawer:
        action = "OpenDrawer"
    label, _, method, binding = _ACTIONS.get(action, (
        "自定义动作", "", "记录初始状态，按任务要求触发动作，对照预期记录实际变化，复位后重试。",
        "按任务要求核对目标部件、触发事件和状态反馈。"))
    evidence = clues.get(action, [])
    if action in ("Open", "Close", "OpenLid", "OpenDrawer"):
        evidence = evidence or ((item or {}).get("evidence") or {}).get("open", [])
        if action == "Close" and (drawer or token == "closedrawer"):
            binding = _SLIDE
    if action == "Start" and "Start" not in clues and not any("drum" in m.lower() for m in meshes):
        binding = "核对启动事件和设备状态回读。"
        method = "从停止状态触发启动，核对运行反馈。停止后再次启动。"
        evidence = clues.get("Press", [])
    suffix = {"Grab": "body", "RemoveCap": "cap", "OpenLid": "lid",
              "LoadClothes": "drum", "OpenDrawer": "drawer"}.get(action)
    if suffix:
        for part in parts or []:
            if suffix in part["mesh"].casefold().split("_"):
                binding += f" 核对 {part['mesh']} 的轴心（{part['pivot']}）。"
                break
    return dict(key="interaction." + key, label=label, expected=expected, method=method,
                binding=binding, evidence=list(dict.fromkeys(evidence)))

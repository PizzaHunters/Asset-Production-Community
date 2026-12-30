# 通院矿泉水 · 550 mL

这份示例展示已有交互资产 `BP_TW_TongWater` 的工作区文件。打开 [Blender 装配源文件](source/TongWater.blend) 可查看瓶身和瓶盖。保留 `source` 和 `textures` 的相对位置。

![通院矿泉水瓶，透明背景缩略图](preview/r0/BP_TW_TongWater.png)

| 目录 | 示例文件 |
| --- | --- |
| references | [通字标志](references/TongLogo.png) |
| concept | [合盖与开盖](concept/TongWater_Assembly.png) · [浅灰底棚拍校样](concept/TongWater_Studio.png) |
| source | [装配模型](source/TongWater.blend) · [包装纸](source/Label_TongWater.png) · [制作计划](source/plan.json) · [规划回执](source/plan.result.json) |
| models | [瓶身 FBX](models/SM_TongWater_Body.fbx) · [瓶盖 FBX](models/SM_TongWater_Cap.fbx) |
| textures | [基础色](textures/T_TongWater_D.png) · [法线](textures/T_TongWater_N.png) · [ORM](textures/T_TongWater_ORM.png) · [分区遮罩](textures/T_TongWater_Mask.tga) |
| preview | [512 × 512 透明 PNG 缩略图](preview/r0/BP_TW_TongWater.png)，沿用棚拍校样的灯光、机位、材质和构图 |
| output | [JSON 标注信息文件](output/r0/BP_TW_TongWater.json)，以 BP 全名为顶层键 |
| validation | [UE 继承与组件记录](validation/r0/components.json) · [文件质检报告（UV 利用率与查重）](validation/r0/new-asset-check.html) · [检查数据](validation/r0/new-asset-check.json) |

## 使用说明

瓶身 2,554 个三角面，瓶盖 432 个，合计 **2,986**。装配时瓶盖与瓶口同轴，瓶盖原点相对瓶身沿 Z 轴上移 22.4482 cm。源模型标签朝 +Y。遮罩的 R、G、B、A 分别表示瓶身、瓶盖及防盗环、包装纸、水体。

瓶身与瓶盖共用 `T_TongWater`。UV0 利用率合计 **80.0057%**，达到 80% 的推荐值。瓶身和瓶盖的单独占比仅作参考。

UE 回读确认该 BP 继承 `BaseObject`。工程已有同名蓝图、瓶身、瓶盖、法线和 ORM。按新资产提交时，查重会拦截这 5 项。复用时引用原资产，制作新变体需另取唯一名称。

[任务单](task.json)保留在规划阶段，便于演练。这里的 `r0` 是示例快照，正式提交以调度器返回的修订号为准。抓取、拆装和液位变化仍需在 UE 中实测，未记录人工验收或入库。示例不含完整 UE 工程。

## 离线核对缩略图与标注

在仓库根目录执行。

```powershell
$case = "16-asset-workspace/TongWater_001"
uv run --script 10-asset-interaction/scripts/bp_delivery.py --check --probe "$case/validation/r0/components.json" --png "$case/preview/r0/BP_TW_TongWater.png" --metadata "$case/output/r0/BP_TW_TongWater.json"
```

使用示例模型、标志和贴图时请遵循[仓库授权范围](../../README.md#开源许可)。

# 生产任务工作区

每项任务使用独立目录，将需求、过程文件和验收记录放在一起。打开[通院矿泉水示例](TongWater_001/README.md)可查看全部八个目录的文件。

```text
TongWater_001/
├── task.json        任务单、制作要求与当前状态
├── references/      参考图与需求附件
├── concept/         效果图与确认记录
├── source/          源文件
├── models/          模型
├── textures/        贴图
├── validation/      质检报告、蓝图继承检查与复验记录
├── preview/         预览图、可交互资产缩略图
└── output/          交付文件、JSON 标注信息文件
```

## 可交互资产交付内容

新增交互蓝图须直接或间接继承 `BaseObject`。每个 BP 交付以下两份同名文件，文件名保留 `BP_` 前缀。

| 交付项 | 工作区路径 | 规范 |
| --- | --- | --- |
| 缩略图 | `preview/r<修订号>/<蓝图名>.png` | **文件名与 BP 名称完全一致**，仅添加 `.png` 扩展名。**512 × 512 像素**，与定稿渲染图使用相同的模型、材质、灯光、机位和构图，仅将背景设为透明，主体完整、清晰 |
| JSON 标注信息文件 | `output/r<修订号>/<蓝图名>.json` | 顶层键为蓝图名，`Path` 为 UE 对象路径，`Type` 和 `Owl` 按实际类别填写。[完整字段及示例](../02-asset-specification/02-interaction/01-mesh-to-blueprint.md#2-json-标注信息文件) |

例如，蓝图 `BP_Chair_01` 对应 `BP_Chair_01.png` 和 `BP_Chair_01.json`。保留大小写、下划线和编号，不加 `_Thumb` 或 `_Preview` 后缀。

`validation/r<修订号>/components.json` 保存 UE 继承检查结果，供验收使用。交付时核对蓝图、缩略图和标注文件是否对应同一版本。详见[导出与验收](../10-asset-interaction/使用说明.md)。

任务单记录资产编号、目标工程、部件、预算、交互要求和交付路径。正式交付前按[验收索引](../02-asset-specification/09-acceptance/01-review-checklist.md)复核。大体积源文件和交付包沿用项目的资产存储方式。

---
name: asset-interaction
description: 为 TongSIM 交互资产拆解蓝图部件、交互配置与验收动作。用于独立检查别人提交的物体 BP、核对现有蓝图的工程线索、从 task.json 生成配置建议和逐项验收单，以及在 ue_check 阶段整理实测记录。
---

# 蓝图交互配置与核对

1. 有任务单时逐项读取 `requirements.interactions`，保留动作 ID 和验收要求。独立送检时只把能找到线索的动作列为建议。缺少抓取、开合、拆装或液位证据时保留待测。
2. 按[使用说明](使用说明.md)选择任务草案、单个文件、工程包、离线索引或 UE 组件报告。旧 BP 与目标路径不同时分别列出，参考记录不能作为目标验收。
3. 核对[基础蓝图](../02-asset-specification/02-interaction/01-mesh-to-blueprint.md)、[铰链和抽屉](../02-asset-specification/02-interaction/02-hinges-and-drawers.md)、[容器](../02-asset-specification/02-interaction/03-containers.md)和[液位](../02-asset-specification/04-effects/03-liquid-and-water.md)配置。以当前任务和现行规范为准，按需复用旧资产。
4. `interaction.json` 是配置建议和检查项。它不修改 UE，不能单独证明 `interaction` 阶段已完成。实际配置后再提交 BP 路径、版本、绑定变化和可复现步骤。
5. 新增可交互 BP 必须继承 `BaseObject`。按[交付说明](使用说明.md)回读目标蓝图，优先用对应的装配源模型和棚拍设置生成 512 × 512 透明 PNG 和同名 JSON 标注信息文件。缩略图文件名保留 BP 全名，与定稿渲染图保持同材质、同灯光、同机位和同构图，仅去掉背景。`Type`、`Owl` 按任务分类填写，不从示例照搬。将两份文件和 `components.json` 记录在 `interaction` 回执中。缺少继承证据、图像或标注时保留待处理。
6. 进入 `ue_check` 后按当前任务修订号为目标 BP 重新生成验收单。在关卡中测试并记录现象，按[调度约定](../01-asset-production/references/dispatch.md)提交记录。最终验收由人工决定。

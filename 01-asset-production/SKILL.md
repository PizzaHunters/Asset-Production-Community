---
name: asset-production
description: 调度 TongSIM / TongWorld 三维资产生产。用于把制作需求整理成 task.json、安排跨模块交接、检查交付回执、跟踪返修和人工验收。只查询某条制作标准时直接查看 02-asset-specification。
---

# 资产生产总调度

一件资产的一个交付版本对应一份任务单。各模块读取任务单，提交自己的交付物和回执。只有总调度更新阶段和历史。

## 1. 建单

- 已有任务先读取 `16-asset-workspace/<task_id>/task.json`。新任务按[资产规划](../03-asset-planning/SKILL.md)拆解需求，可从[静态资产模板](assets/task.json)起草，交互资产可参考[通院矿泉水任务](../16-asset-workspace/TongWater_001/task.json)。
- 保留用户原始意图，明确部件、三角面总预算、贴图、工程目标、交互与验收动作。批量任务按件分单，共用 `asset.batch_id`。同一轮返工使用原任务号。
- 依据[项目规范](../02-asset-specification/README.md)选择命名、目录和检查项。记录所用规范的 Git 提交号。只有实际影响交付且无法从现有资料确认的信息才向用户补问。
- 用 `init` 创建新工作区。已有任务直接执行 `check` 和 `next`。完整命令见[调度与回执约定](references/dispatch.md)。

后续新制及新增资产遵守现行规范，历史内容保持原样。新建前使用 `names` 逐项查重，重点检查 BP、SM。只修改新资产名称，直接引用旧资产不新建副本。

## 2. 调度

收到 `plan` 步骤时，按[规划操作](../03-asset-planning/references/planning.md)生成并核对制作计划。保存草案不推进任务，提交回执后再派发下一步。

1. 以 `next` 返回的 `stage`、`module`、`revision` 为准。把任务单位置、`active_outputs`、本次检查项和相关规范交给当前模块。
2. 到 `search` 时，用[资产检索](../04-asset-search/SKILL.md)读取任务单和离线索引。交互任务优先核对 BP 的部件引用和动作线索。旧工程仅供选型，依据当前规范与实测结果决定复用、改造或新建。复用仍须质检。未指定 UE 交付时跳过工程步骤。
3. 交付物落盘后，按[任务单结构](task.schema.json)中的 `$defs.result` 生成回执，用 `apply` 核对并写回。回执过期时先重读任务，不能直接改版本号重交。
4. 有可用工具且已获授权时继续下一步。遇到缺失工具、材料或执行错误，保留失败原因和已完成文件。演示流程使用临时目录，不能给真实任务填入模拟结果。

## 3. 质检与交付

- 需要交互时，按[蓝图交互配置与核对](../10-asset-interaction/SKILL.md)逐项安排动作。提交 `interaction` 之前，按[工作区交付清单](../16-asset-workspace/README.md)核对 `BaseObject` 继承、512 × 512 透明 PNG 缩略图和同名 JSON 标注信息文件。进入 `ue_check` 后，以当前修订的目标蓝图实测记录生成回执。参考蓝图和配置草案只能用于选型。
- UE 导入仅针对 TongSIM（`TongTestUE5.uproject`）。按[五种母材质与槽位绑定](../09-asset-ue-import/SKILL.md)核对方案，再执行导入。已有工程仅提供候选，不能代替当前规范和任务要求。
- 文件质检使用[自动质检模块](../07-asset-validation/使用说明.md)。外部交付包可单独验收，生产任务在 `file_check` 执行 `inspect --write`，从实测结果生成回执。工程质检逐项复查材质、碰撞和交互。自动返修限单纯的孤立顶点错误。按[文件修复](../08-asset-repair/SKILL.md)执行，修复后重跑原检查。
- `waiting_review` 时呈现效果图或最终成果、相关报告与未决问题。只有收到明确的人工决定才记录 `review`。退回后按意见选择最早受影响的步骤，用 `resume` 重新派工。
- `publish` 仅在任务要求入库且最终验收通过后出现。实际发布前核实目标库、版本与发布授权。没有发布凭据不能报告已入库。
- 汇报任务号、当前阶段、有效成果、待处理问题和下一责任模块。区分任务单校验、实际资产检测和人工验收。

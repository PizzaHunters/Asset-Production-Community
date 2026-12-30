---
name: asset-ue-import
description: 在 TongSIM 中导入静态网格体和贴图，按材质槽选择项目的五种母材质，复用或创建材质实例，检查贴图参数并回读绑定。适用于独立导入和生产任务的 ue_import 阶段。
---

# UE 导入与材质配置

唯一业务工程为 TongSIM，入口为 `D:\TongSim\trunk\TongTestUE5.uproject`。不从备份工程取材质，不改母材质，禁用 FBX 自动建材质。

1. 读取任务和文件质检结果，确认部件、贴图、输出位置及 FBX 材质槽名。按[材质规范](../02-asset-specification/01-asset-standards/05-core-materials.md)和[项目路径表](profiles/TongSIM.json)逐槽确定母材质。旧任务的 `master_material` 只作选型提示，不能覆盖专用槽。
2. 按[使用说明](使用说明.md)准备 `materials.json`。正式任务按修订号保存在 `source/r<revision>/materials.json`。已有合适实例先复用，新增实例前确认与目标工程和任务单一致。对不明确的槽位或专项水效单独列出待核对项。
3. 先运行 `preflight`。只有任务已进入导入阶段或用户明确要求实际导入时才执行 `apply`。同名资源冲突时停止，不静默改名或覆盖。再次运行 `verify` 检查持久化结果。
4. 记录资产路径、母材质、槽位、未连接贴图和引擎警告。另测碰撞、视觉和交互。仅完成材质回读不能代替整项工程质检。由总调度更新任务状态。

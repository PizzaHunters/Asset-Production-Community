# 01 - 场景问题排查

## （一）场景保存时报错 · 重复 IDName

### 1. 问题现象

**报错描述**　保存地图时，编辑器弹出“重复 `IDName`”警告窗口，提示场景中存在同名 Actor，导致地图无法正常保存。

**报错信息解读**　报错弹窗会列出所有重复的 Actor 及其详细信息，例如示例中的两个 `StaticMeshActor_112`。

- 主地图 `SDBP_Map_TW_Town` 中的 `SM_Stonewall_7`（石墙）。
- 子地图 `TW_Hotel` 中的 `SM_WallPanel_stair3`（墙板楼梯）。

根本原因是子地图与主地图出现同一资产 `IDName` 重复，需修复后才能正常保存。

![重复标识报错](../images/scene-troubleshooting/01_duplicate_id.png)

### 2. 修复方法

**打开修复工具**　在 TongEditorMode 面板的 Editor Panel 中，点击 Fix Scene Same Actor Name 按钮。

![修复重复名称按钮](../images/scene-troubleshooting/02_fix_actor_names.png)

**保存修复后的地图**　点击后工具会自动修复重复 `IDName`，并弹出 Save Content 保存窗口，勾选需要保存的地图资产（如 `TW_Hotel`）后点击保存。

![保存修复的地图](../images/scene-troubleshooting/03_save_map.png)

**修复原理**　工具会扫描当前场景中的全部 Actor，为重复的 `IDName` 自动分配唯一的新名称，消除同名冲突后即可正常保存地图。

### 3. 注意事项

**操作前备份**　修复前先备份改动，并核对当前关卡与已加载的子关卡。工具会批量修改重复的 `IDName`，保存时只勾选本次需修复的地图。

**确认修复范围**　Fix Scene Same Actor Name 会处理整个场景，执行前请确认场景中不存在需要保留的重复命名。

## （二）IDName 与资产类型保持一致问题

### 1. 问题现象

**触发场景**　场景中原本摆放的是 A 资产，后续通过 Replace Selected Actors with（替换选中 Actor） 功能替换为 B 资产，但 Actor 的 `IDName` 仍保留 A 资产的命名，未随类型同步更新。

![类型与标识不一致](../images/scene-troubleshooting/04_mismatched_id.png)

**示例说明**

**以种植点为例**　Item Label 为 `BP_TW_Planting_Site348` 的 Actor，Type 已变为 Edit `BP_TW_Apple_Sapling_Plant`（苹果树苗），但 ID Name 仍为 `BP_TW_Planting_Site_C_229`（种植点命名），类型与 `IDName` 不一致。

### 2. 修复方法

**选中目标 Actor**　在关卡编辑器（Level Editor）中，选中需要修复的 Actor。

**打开重命名菜单**　在选中的 Actor 上点击鼠标右键，在 Scripted Actor Actions 菜单下选择 Rename Actor ID Name。

![重命名菜单](../images/scene-troubleshooting/05_rename_menu.png)

**输入新名称**　在弹出的 Rename Actor ID Name 窗口中，将 Current ID Name 修改为与当前类型匹配的新名称（示例中改为 `BP_TW_Apple_Sapling_Plant_C_0`），点击 OK 确认。

![输入唯一标识](../images/scene-troubleshooting/06_rename_dialog.png)

**保存生效**　重命名完成后保存关卡，使新的 `IDName` 生效。

### 3. 注意事项

**及时检查**　替换资产后建议立即检查 `IDName` 是否与类型一致，避免遗漏导致后续保存报错。

**避免命名冲突**　`IDName` 是 Actor 在关卡中的唯一标识，重命名时避免与场景中其他 Actor 重复。

**保存生效**　重命名后必须保存关卡，否则修改不会生效。

## （三）AABB 包围盒

> 原稿只列出问题标题，未提供报错和修复步骤。记录问题时附上关卡名、Actor 的 `IDName`、预期范围和实际包围盒截图，便于复现。

## 参考文档

- [01 - TA 工具使用](../06-ta-tools/01-ta-tools.md)
- [03 - 建筑与房间盒子配置](../03-miscellaneous/03-room-and-zone-boxes.md)

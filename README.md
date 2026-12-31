<a name="top"></a>

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.png">
  <img src="docs/images/cover.png" width="100%" alt="TongSIM 资产生产工作台，从模型与贴图到可交互的仿真资产">
</picture>
</p>

<p align="center">
  <a href="#用-codex-开始"><strong>快速开始</strong></a> &nbsp;·&nbsp;
  <a href="#生产流程"><strong>资产生产</strong></a> &nbsp;·&nbsp;
  <a href="#场景搭建"><strong>场景搭建</strong></a> &nbsp;·&nbsp;
  <a href="#参考手册"><strong>参考手册</strong></a>
</p>

**TongSIM 资产生产工作台** 面向 Unreal Engine 仿真项目。把需求或交付文件交给 Codex，它会查阅[项目规范](02-asset-specification/README.md)，调用本地工具，返回制作计划或检查报告。

- **收到一批资产**，直接[检查 FBX 和贴图](#质检与修复)，无需建任务单。
- **制作新资产**，用 `task.json` 跟踪预算和交付物，按需进行 [UE 导入与交互验收](#ue-与交互验收)。
- **场景搭建（测试中）**，可查阅房间分区、导航和环境音效规范。自动搭建仍在规划中。

## 用 Codex 开始

[下载仓库 ZIP](https://github.com/PizzaHunters/Asset-Production-Community/archive/refs/heads/main.zip) 并解压，在 Codex 中打开仓库根目录。先用随附的水瓶案例试一下，无需安装 Blender 或启动 UE。

> 打开 `16-asset-workspace/TongWater_001`，对照 `task.json` 和 `validation/r0/new-asset-check.json`，告诉我这瓶水为什么没通过质检，哪些地方需要改，哪些动作还得进 UE 实测。

<table>
<tr>
<td align="center" width="23%">
<a href="16-asset-workspace/TongWater_001/README.md"><img src="16-asset-workspace/TongWater_001/preview/r0/BP_TW_TongWater.png" width="186" alt="通院矿泉水瓶 550 mL，交互资产的透明渲染缩略图"></a>
</td>
<td>
<strong>示例结果　·　通院矿泉水 550 mL</strong><br><br>
整瓶 <strong>2,986</strong> 个三角面，低于 3,000 面上限。共享贴图的 UV0 利用率为 <strong>80.0057%</strong>。<br><br>
<strong>按新资产送检时，5 个名称已被占用。</strong> 复用时引用原资源，新做变体需另取名称。抓取、开盖装回和液位变化仍需在 UE 实测。<br><br>
<a href="16-asset-workspace/TongWater_001/task.json">任务单</a>　·　<a href="16-asset-workspace/TongWater_001/validation/r0/new-asset-check.json">质检数据</a>　·　<a href="16-asset-workspace/TongWater_001/README.md">完整案例</a>
</td>
</tr>
</table>

<details>
<summary><strong>准备检查自己的文件？查看安装与运行环境</strong></summary>

也可以用 Git 获取仓库。

```powershell
git clone https://github.com/PizzaHunters/Asset-Production-Community.git
cd Asset-Production-Community
```

| 使用范围 | 环境要求 |
| --- | --- |
| Codex 调用本地工具 | 在仓库根目录使用 Python 3.10 或更高版本，并确保能够读取本次送检文件。浏览静态报告无需安装 UE 或 Blender |
| 网格、UV、贴图实测与修复 | Blender，需有 FBX 导入器、NumPy 和 OpenImageIO。已在 Blender 5.2.2 验证，可用 `BLENDER_EXE` 指定路径 |
| 生产任务调度 | `uv run --script` 自动准备依赖，或自行安装 `jsonschema>=4.22,<5`。交互资产交付另需 `Pillow>=11.3` |
| 资产检索、蓝图静态检查 | 可读本地工程、独立蓝图文件或约定格式的 JSON 清单，按所用工具选择数据源 |
| 写入 UE、核对工程效果 | 需另备 TongSIM 工程、对应 UE 环境及母材质。仓库不含引擎、工程资产或完整工程索引 |

</details>

## 平台架构

**默认由 Codex 调度。** 项目规范给出判断标准，`SKILL.md` 说明该调用哪个工具，脚本负责实测。需要自己选文件、查记录或填写验收单时，也可以打开[桌面工作台](#手动操作)。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/platform-architecture-dark.png">
  <img src="docs/images/platform-architecture.png" width="100%" alt="用户提交需求后，Codex 查阅规范、选择技能和本地工具，返回计划、检查报告或下一步。资产生产已有工具，场景搭建处于测试阶段，自动搭建仍在规划中。">
</picture>
</p>

## 质检与修复

把路径换成自己的交付目录，直接告诉 Codex。

> 帮我检查 `D:\交付\椅子`。整件最多 3,000 个三角面，检查网格、UV 和完整 PBR 贴图。保留原文件，列出不合格项和修改建议。修复前先让我确认范围。

[独立质检](07-asset-validation/SKILL.md)会生成给评审人看的 HTML 报告和供程序读取的 JSON 数据。只需检查时，到这里就可以结束。确认修复后，工具会另存副本，按相同规则复检。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/file-repair-flow-dark.png">
  <img src="docs/images/file-repair-flow.png" width="100%" alt="独立送检与修复流程。保留原件、只读质检、确认范围、生成副本、对照复检。">
</picture>
</p>

**UV0 利用率**按贴图组计算，重叠区域只计一次，越界部分不计。请一次送齐共用贴图的部件。

| 低于 70% | 70% 至不足 80% | 80% 及以上 |
| :--- | :--- | :--- |
| 不合格，退回调整 | 提醒优化，可继续 | 达到推荐值 |

<details>
<summary><strong>检查清单与报告示例</strong></summary>

| 检查项 | 工具可以检查 | 仍需人工确认 |
| --- | --- | --- |
| 命名与清单 | 前缀、分隔符、贴图后缀、同批重名、任务部件与贴图缺失 | 英文名是否准确、是否应该直接复用 |
| 网格 | 尺寸、变换、三角面预算、重复面、退化面、孤立几何、非流形边 | 轴心用途、朝向、轮廓、平滑、碰撞 |
| 主 UV | 缺失、越界、退化、单网格内重叠 | 有意堆叠、拉伸、像素密度 |
| 贴图 | 解码、分辨率、位深、通道数和可选的完整 PBR 清单 | 实际通道内容、法线方向、材质观感 |

[旧版水瓶报告](07-asset-validation/examples/TongWater_550.json)演示了另一种问题。基础色后缀用了 `_BC`，确认用途后应改为 `_D`。这份报告没有统计 UV 利用率，原始送检包也未随仓库附带。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/file-review-dark.png">
  <img src="docs/images/file-review.png" width="100%" alt="旧版报告中的基础色命名问题">
</picture>
</p>

</details>

<details>
<summary><strong>新增 BP 和 SM 如何查重</strong></summary>

新建资源按完整名称跨目录比较，忽略大小写。尤其要检查交互蓝图 `BP_` 和静态网格体 `SM_`。旧资产保持原样，直接复用时引用原路径。

| 输入 | 结果 |
| --- | --- |
| 已有 `/Game/A/BP_Chair`，拟新建 `/Game/B/BP_Chair` | 名称已占用，换目录仍然重名 |
| 同批提交 `SM_Chair_01` 和 `sm_chair_01` | 同批重复 |
| 同一套资产的 `BP_Chair` 和 `SM_Chair` | 前缀不同，可以成套使用。两个名称仍分别检查占用 |

查重工具优先查本机工程和项目内容插件，离线时回退到本地索引。没有索引仍可查本批重名。查重不预留名称，创建前须在 UE 复核。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/name-check-dark.png">
  <img src="docs/images/name-check.png" width="100%" alt="名称查重同时显示已占用路径、同批重复和离线待复核状态">
</picture>
</p>

</details>

<details>
<summary><strong>哪些问题可以修复，副本放在哪里</strong></summary>

Codex 可按[修复说明](08-asset-repair/使用说明.md)调用脚本，整理文件名和目录，清理符合条件的孤立点，把灰度基础色 PNG 扩展为 RGB，或将同规格的 AO、粗糙度、金属度合成 ORM。原件保留。生产任务中的自动返修仅处理符合条件的孤立点，并受返修次数限制。其他问题需人工处理。

成功生成副本后，`delivery/` 存参检文件，`report.html` 和 `report.json` 存复检结果，`repair.json` 记录变更。**是否可交付以复检和人工验收为准。**

</details>

## 生产流程

制作新资产时，先让 Codex 拆解需求，确认部件、面数和交付范围。**只交文件的任务可以跳过 UE，整套复用的资产仍须质检。** 检索和效果图评审可分别启用。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/asset-production-flow-dark.png">
  <img src="docs/images/asset-production-flow.png" width="100%" alt="主线从任务规划、准备资产、文件质检，到按需进入 UE、人工验收和交付。未通过时返回相应环节返工和复检。">
</picture>
</p>

[总调度](01-asset-production/references/dispatch.md)核对任务单和每一步提交的记录，确认产物有效后再推进。任务要求审图时由人确认效果图，最终验收也由人完成。自动建模和贴图绘制尚未接入。

<details>
<summary><strong>以水瓶为例，查看任务单、制作计划和验收项</strong></summary>

> 先读 `01-asset-production/SKILL.md`，再按 `03-asset-planning/examples/TongWater_001.design.json` 为 `16-asset-workspace/TongWater_001/task.json` 预览计划。说明瓶身与瓶盖怎么拆、预算怎么算、贴图交哪些。只预览，不写入任务。

以 [550 mL 矿泉水瓶](16-asset-workspace/TongWater_001/task.json) 为例，瓶身和瓶盖是两件网格，装配后按一件资产验收。

| 制作问题 | 任务中如何约定 | 验收时看什么 |
| --- | --- | --- |
| 哪些部件需要分开 | 瓶身、瓶盖各导出一个 FBX | 瓶底轴心、瓶盖旋转轴、装回后瓶口对齐 |
| 面数怎么算 | 整件 LOD 0 上限 3,000 三角面 | 两个部件合计，不能各用 3,000 |
| 贴图如何交付 | 基础色、法线、ORM，另交分区 Mask | ORM 的 R/G/B 分别存 AO、粗糙度和金属度。独立遮罩用于区分部位 |
| 什么算交互通过 | 抓取、取盖与装回、倾倒时液位变化 | 在目标 BP 上执行动作，记录构建版本、预期和实际现象 |

[任务单](01-asset-production/task.schema.json)规定交付要求，[制作计划](16-asset-workspace/TongWater_001/source/plan.json)拆分做法，[回执](16-asset-workspace/TongWater_001/source/plan.result.json)记录本轮产物。调度器核对任务号、阶段、修订号与文件后接收回执。返修生成新版本，历史记录留作追溯。

[矿泉水示例工作区](16-asset-workspace/TongWater_001/README.md)附两件 FBX、Blender 源文件、四张贴图、[透明缩略图](16-asset-workspace/TongWater_001/preview/r0/BP_TW_TongWater.png)、[JSON 标注](16-asset-workspace/TongWater_001/output/r0/BP_TW_TongWater.json)与检查记录。任务单保留在规划阶段，方便演练。也可以对照[静态椅子模板](01-asset-production/assets/task.json)和[洗衣机设计](03-asset-planning/examples/WashingMachine_001/design.json)，了解纯文件交付与可交互资产的区别。

</details>

## UE 与交互验收

1. **先查能否复用。** 用[资产检索](04-asset-search/references/search.md)查找已有蓝图，核对父类、组件和引用网格。历史工程只作参考。
2. **导入并回读。** [UE 导入工具](09-asset-ue-import/使用说明.md)按材质槽匹配母材质。先检查方案和重名情况，再导入、绑定并回读。
3. **在目标蓝图上实测。** 以水瓶为例，取下瓶盖后移动瓶身，确认两者能独立运动，再装回检查对齐。将版本、预期和实际现象写入[交互验收单](10-asset-interaction/使用说明.md)。

新增可交互蓝图必须继承 `BaseObject`，并随 BP 交付两份同名文件。

| 交付物 | 示例 | 核对内容 |
| --- | --- | --- |
| 渲染缩略图 | [BP_TW_TongWater.png](16-asset-workspace/TongWater_001/preview/r0/BP_TW_TongWater.png) | 512 × 512，PNG，透明背景 |
| 标注信息 | [BP_TW_TongWater.json](16-asset-workspace/TongWater_001/output/r0/BP_TW_TongWater.json) | 蓝图名称、对象路径和标注字段 |

<details>
<summary><strong>蓝图检索、五种母材质和工程检查范围</strong></summary>

[资产检索](04-asset-search/references/search.md)支持从 `.uproject`、Content 目录或 JSON 清单建立本地索引，生成可离线打开的检索页。查洗衣机可同时筛选「开合」和「容器取放」，再看父类、组件模板、引用网格和动作线索。索引需主动更新，已有工程只作参考。

[UE 导入工具](09-asset-ue-import/使用说明.md)按清单匹配材质槽，导入静态网格、贴图并创建或复用材质实例。依次执行 `preflight` 预检、`apply` 新建、`verify` 回读。导入前通过 UE 资产注册表再次核对名称，遇到冲突停止。

| 母材质 | 典型用途 | 配置重点 |
| --- | --- | --- |
| `M_PBR` | 硬表面、包装印刷 | 基础色、法线、ORM |
| `M_Leaf` | 叶片 | 基础色、Mask、法线，可选 ORM |
| `M_Translucent` | 薄塑料、纱帘 | 基础色，按需接 Mask、AO |
| `M_Decal` | 标识、污渍 | 配合贴花组件使用 |
| `M_Glass` | 透明瓶身、玻璃 | 单独的粗糙度贴图、颜色和透明度参数 |

当前导入配置面向 TongSIM，使用[母材质路径表](09-asset-ue-import/profiles/TongSIM.json)及对应工程目录。其他项目可先试用独立质检和清单预览。实际导入前需适配工程定位、路径约束、材质参数与类名。

[工作区交付清单](16-asset-workspace/README.md#可交互资产交付内容)列出交互资产的必交项。单个工程外的 BP 只能提供包内信息。即使在工程里读到了组件层级和约束，仍需在目标版本中完成动作测试。

</details>

<a name="场景搭建"></a>

## 场景搭建 `测试中`

目前可按已有规范手动配置场景。以带桌椅的房间为例，检查房间边界能否被正确识别、角色能否走到座位前、声音能否随距离衰减。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/scene-configuration-dark.png">
  <img src="docs/images/scene-configuration.png" width="100%" alt="房间配置示意图。标出房间边界、从门到工位的导航路径、声源位置和衰减范围。">
</picture>
</p>

| 搭建时要解决的问题 | 现有配置规范 |
| --- | --- |
| 房间边界是否跨楼层，门口有没有漏判？ | [建筑与房间盒子](02-asset-specification/03-miscellaneous/03-room-and-zone-boxes.md) |
| 角色能否从入口走到目标位置？ | [导航体积与 NavMesh](02-asset-specification/03-miscellaneous/01-navigation.md) |
| 声音在什么位置、什么距离能听见？ | [环境音效](02-asset-specification/05-audio/01-ambient-audio.md) · [地面脚步声](02-asset-specification/05-audio/02-footsteps.md) |
| 室外场景怎样配置植被、动物和水面？ | [果树与作物](02-asset-specification/03-miscellaneous/02-crops.md) · [昆虫](02-asset-specification/04-effects/01-insects.md) · [鸟群](02-asset-specification/04-effects/02-birds.md) · [水面特效](02-asset-specification/04-effects/03-liquid-and-water.md) |
| 保存关卡时遇到重复 `IDName` 怎么办？ | [场景问题排查](02-asset-specification/07-troubleshooting/01-scene-troubleshooting.md) |

> 试着对 Codex 说「我要布置一间六人会议室。请按仓库里的配置规范，列出可复用的资产、需要确认的空间尺寸，以及导航和音效的验收步骤。」

后续计划支持从素材库选取并摆放资产、用模块化组件组合建筑，以及在 UE 中检查场景。

## 参考手册

[制作与配置规范](02-asset-specification/README.md) · [验收索引](02-asset-specification/09-acceptance/01-review-checklist.md) · [工作区交付清单](16-asset-workspace/README.md) · [代码许可](#开源许可)

<details>
<summary><strong>常用 Codex 指令与预期结果</strong></summary>

| 直接告诉 Codex | Codex 按什么流程做 | 返回结果 |
| --- | --- | --- |
| 给我拆一份可开盖水瓶的制作需求 | [总调度](01-asset-production/SKILL.md)和[规划](03-asset-planning/SKILL.md)按动作拆分部件，确定预算、材质和交付目标 | 任务单、制作计划、验收项 |
| 继续上次的任务，先看卡在哪里 | 读取已有任务和最近回执，核对当前阶段与有效交付物 | 已完成内容、阻塞原因、下一步 |
| 先查有没有能开合、能取放物品的蓝图 | [检索](04-asset-search/SKILL.md)本机索引，核对父类、组件和引用网格 | 复用或改造候选、资源路径、待测动作 |
| 查一下这批新 BP、SM 有没有重名 | 按任务清单核对同批名称、工程或离线索引 | 冲突路径、检查范围、待复核项 |
| 检查这批 FBX，再把确认过的问题修到副本里 | [质检](07-asset-validation/SKILL.md)后预览可修复项，按确认范围[修复](08-asset-repair/SKILL.md)并复检 | HTML / JSON 报告、交付副本、变更记录 |
| 先检查 UE 材质绑定方案，不写工程 | [导入模块](09-asset-ue-import/SKILL.md)核对清单、母材质和参数 | 绑定方案、未绑定贴图和配置问题 |
| 帮我整理这个 BP 的验收动作 | [交互模块](10-asset-interaction/SKILL.md)读取蓝图配置并对照任务 | 动作清单、预期结果、可填写的验收单 |

</details>

<a name="手动操作"></a>
<details>
<summary><strong>手动操作 · 启动桌面工作台或下载独立质检工具</strong></summary>

本地工作台支持手动选文件、查看报告和填写验收单。独立运行无需连接 Codex，也不会推进生产任务。

1. 在 Windows 安装带 Tcl/Tk 的 Python 3.10 或更高版本。双击根目录的 **TongSIM 资产工作台.exe**，也可用 [资产工作台.cmd](资产工作台.cmd) 查看启动信息。保留启动器和 `15-asset-tools` 在同一目录。
2. 在「资产质检」选交付目录或单个 FBX，在「交互验收」选蓝图。可按需关联任务单。新资产在「名称查重」里核对，已有资产先[更新本地索引](04-asset-search/references/search.md#2-更新索引)再检索。
3. 从「检查记录」打开[水瓶报告示例](07-asset-validation/examples/TongWater_550.html)或本机报告。按 `Ctrl + K` 可查找工具、任务、报告和规范。实测记录记得在关闭页面前导出。

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/workbench-dark.png">
  <img src="docs/images/workbench.png" width="100%" alt="TongSIM 本地工作台，供手动选择交付文件、查重和查看验收记录">
</picture>
</p>

界面默认跟随系统。可在右上角切换浅色或深色，详见[工作台使用说明](15-asset-tools/使用说明.md)。截图使用演示索引和仓库自带的报告。

仅需验收外部交付包时，可单独下载并解压 [资产质检工具包](07-asset-validation/dist/TongSIM-Asset-Validation.zip)，双击包内的 `资产质检.cmd`。完整的修复和交互入口在工作台中。

</details>

<details>
<summary><strong>命令行示例 · 查看阶段、预览计划、检查交付包</strong></summary>

以下是 Codex 调用的部分工具，也可在仓库根目录的 PowerShell 中手动运行。前三条命令不写入 UE，也不推进任务。

```powershell
# 查看五类母材质配置下的水瓶绑定方案，无需启动 UE
python -X utf8 09-asset-ue-import/scripts/material_plan.py 09-asset-ue-import/examples/TongWater.json

# 查看任务当前阶段与下一步
uv run --script 01-asset-production/scripts/dispatch.py next 16-asset-workspace/TongWater_001/task.json

# 预览部件、贴图和动作的制作安排
uv run --script 01-asset-production/scripts/dispatch.py plan 16-asset-workspace/TongWater_001/task.json --design 03-asset-planning/examples/TongWater_001.design.json
```

检查实际交付包时，把下方路径换成本机目录。此例要求完整 PBR 贴图，所有 FBX 合计不超过 3,000 三角面。

```powershell
python -B -X utf8 07-asset-validation/scripts/validate.py "D:\交付\椅子" --max-triangles 3000 --require-pbr
```

</details>

<details>
<summary><strong>模块索引 · 16 个目录分别放什么</strong></summary>

目录按生产流程编号。任务单、回执和 `SKILL.md` 中的模块标识沿用原名，例如 `asset-planning` 对应 `03-asset-planning/`。

| 目录 | 模块 | 主要内容 |
| --- | --- | --- |
| [01-asset-production](01-asset-production/) | [总调度](01-asset-production/references/dispatch.md) | 任务单、状态、交付回执、修订历史与人工评审 |
| [02-asset-specification](02-asset-specification/) | [资产规范](02-asset-specification/README.md) | 命名、目录、网格、材质、交互、特效、音频和验收等 10 类规范 |
| [03-asset-planning](03-asset-planning/) | [需求拆解](03-asset-planning/references/planning.md) | 按需求与设计说明生成制作计划 |
| [04-asset-search](04-asset-search/) | [资产检索](04-asset-search/references/search.md) | 本地索引、动作线索、复用候选 |
| [05-asset-modeling](05-asset-modeling/) | 模型制作 | 预留建模与 FBX 导出流程 |
| [06-asset-texturing](06-asset-texturing/) | 贴图制作 | 预留 PBR 贴图制作流程 |
| [07-asset-validation](07-asset-validation/) | [自动质检](07-asset-validation/使用说明.md) | 独立送检、按单检查和工程验收记录 |
| [08-asset-repair](08-asset-repair/) | [资产修复](08-asset-repair/使用说明.md) | 生成修复副本并对照复检结果 |
| [09-asset-ue-import](09-asset-ue-import/) | [UE 导入](09-asset-ue-import/使用说明.md) | 预检、导入、材质绑定与回读 |
| [10-asset-interaction](10-asset-interaction/) | [交互验收](10-asset-interaction/使用说明.md) | 蓝图检查、透明缩略图、JSON 标注文件与实测记录 |
| [11-asset-annotation](11-asset-annotation/) | 语义标注 | 预留类别、属性与用途标注流程 |
| [12-asset-publish](12-asset-publish/) | 资产入库 | 预留资产管理平台接入 |
| [13-asset-knowledge](13-asset-knowledge/) | [知识库](13-asset-knowledge/README.md) | 存放复验案例与解决办法 |
| [14-asset-templates](14-asset-templates/) | [模板库](14-asset-templates/README.md) | 存放可复用的制作模板 |
| [15-asset-tools](15-asset-tools/) | [工作台与工具库](15-asset-tools/使用说明.md) | 桌面启动器、检查记录、规范浏览，附[启动器源码](15-asset-tools/workbench/launcher/Launcher.cs)和[构建脚本](15-asset-tools/workbench/launcher/build.ps1) |
| [16-asset-workspace](16-asset-workspace/) | [生产工作区](16-asset-workspace/README.md) | 每件资产的任务、交付物和验收记录 |

**当前边界**　自动建模、自动绘制贴图和自动创建交互 BP 尚未实现。交互 BP 的同名 JSON 标注文件已可交付。通用语义标注和平台入库保留了独立步骤，相关工具还未接入。

**旧版升级**　拉取更新后，如果旧目录里还留有本地文件，请按上表把索引、验收记录和任务分别合并到 `04-asset-search/local/`、`10-asset-interaction/local/` 和 `16-asset-workspace/`。同名文件先核对版本，保留最新工作记录。

</details>

<details>
<summary><strong>参与改进与提交反馈</strong></summary>

提交问题时，请附上工具名称、环境版本、最小复现步骤、预期和实际结果。建议使用自行制作的最小样例，分享报告前检查用户名、绝对路径和联系方式。生产任务、项目快照和验收记录保存在本机，提交前请核对文件清单。

</details>

## 开源许可

**[MIT 许可证](LICENSE) 仅适用于本项目的原创工具代码。** 分发代码或其重要部分时，请附上版权声明和许可声明。

资产制作规范、插图、界面截图、项目案例及相关资料不在此授权范围内。项目名称、商标和标志的使用权未随代码授予。第三方软件与资源遵循各自的许可条款。

[返回顶部](#top)

# TongSIM 资产生产工作台

**面向 Unreal Engine 仿真项目，默认由 Codex 调用。** 你描述需求、提供参考或交付目录，Codex 读取项目规范，按任务选择工具，执行检查并汇报结果。日常操作可以直接在对话中完成，桌面工作台作为手动备选入口。

> **试着对 Codex 说**
>
> 帮我检查 `D:\交付\椅子`。整件不超过 3,000 个三角面，检查网格、UV 和完整 PBR 贴图。保留原文件，给我一份能直接发给制作人的问题报告。

Codex 可以直接调用[独立质检工具](07-asset-validation/SKILL.md)，返回实测面数、问题文件、修改建议和报告路径。这类单次检查无需建任务单，也不用先打开桌面程序。

[平台架构](#平台架构) · [用 Codex 开始](#用-codex-开始) · [生产与验收](#生产流程) · [质检与修复](#质检与修复) · [UE 与交互验收](#ue-与交互验收) · [手动操作](#手动操作) · [模块索引](#模块索引) · [制作规范](02-asset-specification/README.md) · [代码许可（MIT）](#开源许可)

## 平台架构

Codex 从项目知识库读取制作标准，按各模块的操作说明选择工具，再用脚本核对交付物。图中的 Web 平台、第三方 AI 和资产管理平台是扩展方向，当前以 Codex 和本地工具为主。

![TongSIM 三维资产生产平台架构图。Codex 协调项目知识库、技能库与工具库，组织资产生产、验证和评审。](docs/images/platform-architecture.png)

[查看架构原图](docs/images/platform-architecture.png) · [查看生产与验收流程](#生产流程)

<details>
<summary>展开查看 Codex 如何处理单项检查和多阶段任务</summary>

```mermaid
flowchart TD
    A["描述需求 · 提供资产"] --> B["Codex 理解需求并查阅规范"]
    B -->|单项工作| C["选择对应工具"]
    B -->|多阶段生产| D["总调度读取任务单和当前阶段"]
    C --> E["运行脚本 · 核对实际产出"]
    D --> E
    E --> F["Codex 返回成果、问题和下一步"]
    H["桌面工作台"] -.->|可选的手动检查| E
    classDef main fill:#e6f6f2,stroke:#15816a,color:#125848
    class B,F main
```

</details>

## 用 Codex 开始

下载完整仓库并解压，或运行以下命令。然后在 Codex 中打开仓库根目录，让它读取模块里的 `SKILL.md` 和项目规范。

```powershell
git clone https://github.com/PizzaHunters/Asset-Production-Community.git
cd Asset-Production-Community
```

**第一次可以用随仓库提供的水瓶示例。** 将下面这段话直接发给 Codex，无需 UE 工程或模型原件。

> 先读 `01-asset-production/SKILL.md`。查看 `16-asset-workspace/TongWater_001/task.json`，按 `03-asset-planning/examples/TongWater_001.design.json` 预览制作计划。告诉我瓶身和瓶盖怎么拆、面数怎么算、贴图交哪些、进 UE 后要测哪些动作。只预览，不写入任务。

预期会看到两个独立网格、整瓶 3,000 三角面的预算、基础色 / 法线 / ORM / Mask 四张贴图，以及抓取、取盖装回和液位变化三项待测动作。此时任务仍在规划阶段。

### 常用需求

| 直接告诉 Codex | Codex 按什么流程做 | 返回结果 |
| --- | --- | --- |
| 给我拆一份可开盖水瓶的制作需求 | [总调度](01-asset-production/SKILL.md)和[规划](03-asset-planning/SKILL.md)按动作拆分部件，确定预算、材质和交付目标 | 任务单、制作计划、验收项 |
| 继续上次的任务，先看卡在哪里 | 读取已有任务和最近回执，核对当前阶段与有效交付物 | 已完成内容、阻塞原因、下一步 |
| 先查有没有能开合、能取放物品的蓝图 | [检索](04-asset-search/SKILL.md)本机索引，核对父类、组件和引用网格 | 复用或改造候选、资源路径、待测动作 |
| 查一下这批新 BP、SM 有没有重名 | 按任务清单核对同批名称、工程或离线索引 | 冲突路径、检查范围、待复核项 |
| 检查这批 FBX，再把确认过的问题修到副本里 | [质检](07-asset-validation/SKILL.md)后预览可修复项，按确认范围[修复](08-asset-repair/SKILL.md)并复检 | HTML / JSON 报告、交付副本、变更记录 |
| 先检查 UE 材质绑定方案，不写工程 | [导入模块](09-asset-ue-import/SKILL.md)核对清单、母材质和参数 | 绑定方案、未绑定贴图和配置问题 |
| 帮我整理这个 BP 的验收动作 | [交互模块](10-asset-interaction/SKILL.md)读取蓝图配置并对照任务 | 动作清单、预期结果、可填写的验收单 |

**Codex 负责组织和执行，脚本负责实测。** 项目规范给出判断标准，`SKILL.md` 说明何时调用哪个工具。多阶段任务用 `task.json` 保存进度，调度器在核对回执后更新状态。缺少工程、原件或工具时，Codex 应列出尚未完成的检查。

**什么时候需要人参与？** 可以随时切换到桌面工作台。任务要求的效果图评审、目标蓝图的交互实测和最终验收仍由评审或测试人员完成。

### 运行环境

| 使用范围 | 环境要求 |
| --- | --- |
| Codex 调用本地工具 | 在仓库根目录使用 Python 3.10 或更高版本，并确保能够读取本次送检文件。浏览静态报告无需安装 UE 或 Blender |
| 网格、UV、贴图实测与修复 | Blender，需有 FBX 导入器、NumPy 和 OpenImageIO。已在 Blender 5.2.2 验证，可用 `BLENDER_EXE` 指定路径 |
| 生产任务调度 | `uv run --script` 自动准备依赖，或自行安装 `jsonschema>=4.22,<5`。交互资产交付另需 `Pillow>=11.3` |
| 资产检索、蓝图静态检查 | 可读本地工程、独立蓝图文件或约定格式的 JSON 清单，按所用工具选择数据源 |
| 写入 UE、核对工程效果 | 需另备 TongSIM 工程、对应 UE 环境及母材质。仓库不含引擎、工程资产或完整工程索引 |

## 生产流程

深红色节点表示人工确认或验收，双向箭头表示修复后回到同一项质检。只交文件的任务在文件质检通过后进入验收，跳过 UE 环节。图中的语义标注和平台入库仍待接入。

![三维资产生产与验收流程图。从需求、任务单和制作方案，到文件质检与返修、UE 配置与工程复检、人工验收和入库。](docs/images/asset-production-flow.png)

[查看流程原图](docs/images/asset-production-flow.png) · [查看任务调度规则](01-asset-production/references/dispatch.md)

<details>
<summary>展开查看新建、复用和返修的不同路径</summary>

```mermaid
flowchart TD
    A["Codex 读取需求与项目规范"] --> B["任务单 task.json · 制作方案 plan.json"]
    B --> C{"检索已有资产 · 选择方案"}
    C -->|新建或改造| D["按需确认效果图"]
    D --> E["制作模型和贴图"]
    C -->|整套复用| F["核对已有交付物"]
    E --> G{"文件质检"}
    F --> G
    G -->|未通过| H["生成修复副本或人工返工"]
    H --> G
    G -->|仅交文件| K["人工验收"]
    G -->|需要进引擎| I["UE 导入 · 材质绑定 · 回读"]
    I --> J["按需配置 BP 与标注 · 工程实测"]
    J -->|未通过| R["定位问题并返工"]
    R --> J
    J -->|通过| K
    K -->|通过| L["完成交付"]
    L -.-> P["可选入库 · 待接平台"]
    classDef review fill:#fff1ef,stroke:#c73338,color:#821d22
    classDef result fill:#e6f6f2,stroke:#15816a,color:#125848
    class G,J,K review
    class L result
```

</details>

检索和效果图评审按任务配置启用。独立检查不会改写任务或 UE 工程。

### 一张任务单怎么用

以 [550 mL 矿泉水瓶](16-asset-workspace/TongWater_001/task.json) 为例，瓶身和瓶盖是两件网格，装配后按一件资产验收。

| 制作问题 | 任务中如何约定 | 验收时看什么 |
| --- | --- | --- |
| 哪些部件需要分开 | 瓶身、瓶盖各导出一个 FBX | 瓶底轴心、瓶盖旋转轴、装回后瓶口对齐 |
| 面数怎么算 | 整件 LOD 0 上限 3,000 三角面 | 两个部件合计，不能各用 3,000 |
| 贴图如何交付 | 基础色、法线、ORM，另交分区 Mask | ORM 的 R/G/B 分别存 AO、粗糙度和金属度。独立遮罩用于区分部位 |
| 什么算交互通过 | 抓取、取盖与装回、倾倒时液位变化 | 在目标 BP 上执行动作，记录构建版本、预期和实际现象 |

[任务单](01-asset-production/task.schema.json)规定交付要求，[制作计划](16-asset-workspace/TongWater_001/source/plan.json)拆分做法，[回执](16-asset-workspace/TongWater_001/source/plan.result.json)记录本轮产物。调度器核对任务号、阶段、修订号与文件后接收回执。返修生成新版本，历史记录留作追溯。

[矿泉水示例工作区](16-asset-workspace/TongWater_001/README.md)附两件 FBX、Blender 源文件、四张贴图、[透明缩略图](16-asset-workspace/TongWater_001/preview/r0/BP_TW_TongWater.png)、[JSON 标注](16-asset-workspace/TongWater_001/output/r0/BP_TW_TongWater.json)与检查记录。任务单保留在规划阶段，方便演练。也可以对照[静态椅子模板](01-asset-production/assets/task.json)和[洗衣机设计](03-asset-planning/examples/WashingMachine_001/design.json)，了解纯文件交付与可交互资产的区别。

## 质检与修复

**共用贴图怎么算？** [水瓶实测数据](16-asset-workspace/TongWater_001/validation/r0/new-asset-check.json)里，瓶身与瓶盖共用 `T_TongWater`，UV0 合计覆盖 80.0057%。重叠区域只算一次，整套贴图达到推荐值。

**面数合格，为什么报告仍显示未通过？** [样例报告](07-asset-validation/examples/TongWater_550.json)中，瓶身 2,554 面，瓶盖 432 面，合计 2,986 面。问题来自基础色文件 `T_TongWater_550_BC.png`。确认用途后，应按规范改为 `T_TongWater_550_D.png`，再复检副本。

![旧版水瓶文件质检，显示三角面合计及基础色命名错误](docs/images/file-review.png)

该报告来自一次独立送检，展示的是文件检查结果。仓库未附送检原件，示例可看修复预览。要生成副本，请选择自己的交付包。

| 检查项 | 工具可以检查 | 仍需人工确认 |
| --- | --- | --- |
| 命名与清单 | 前缀、分隔符、贴图后缀、同批重名、任务部件与贴图缺失 | 英文名是否准确、是否应该直接复用 |
| 网格 | 尺寸、变换、三角面预算、重复面、退化面、孤立几何、非流形边 | 轴心用途、朝向、轮廓、平滑、碰撞 |
| 主 UV | 缺失、越界、退化、单网格内重叠 | 有意堆叠、拉伸、像素密度 |
| UV0 利用率 | 按贴图组去重。低于 70% 不合格，70% 至不足 80% 提醒优化，≥ 80% 达标 | 共用贴图是否齐全、平铺用途、岛间距 |
| 贴图 | 解码、分辨率、位深、通道数和可选的完整 PBR 清单 | 实际通道内容、法线方向、材质观感 |

```mermaid
flowchart LR
    A["原始交付包"] --> B["只读质检"]
    B --> C["预览路径和修复项"]
    C --> D["确定修复范围"]
    D --> E["生成独立副本"]
    E --> F["按原规则复检"]
    F --> G["对比报告与变更记录"]
```

Codex 可按[修复说明](08-asset-repair/使用说明.md)调用脚本，整理文件名和目录，清理符合条件的孤立点，把灰度基础色 PNG 扩展为 RGB，或将同规格的 AO、粗糙度、金属度合成 ORM。原件保留。任务调度中的自动返修仅处理单纯的孤立点错误，并受返修次数限制。

成功生成副本后，`delivery/` 存参检文件，`report.html` 和 `report.json` 存复检结果，`repair.json` 记录变更。**是否可交付以复检和人工验收为准。**

### 新资产全项目查重

新建资源按完整名称跨目录比较，忽略大小写。尤其要检查交互蓝图 `BP_` 和静态网格体 `SM_`。旧资产保持原样，直接复用时引用原路径。

| 输入 | 结果 |
| --- | --- |
| 已有 `/Game/A/BP_Chair`，拟新建 `/Game/B/BP_Chair` | 名称已占用，换目录仍然重名 |
| 同批提交 `SM_Chair_01` 和 `sm_chair_01` | 同批重复 |
| 同一套资产的 `BP_Chair` 和 `SM_Chair` | 前缀不同，可以成套使用。两个名称仍分别检查占用 |

查重工具优先查本机工程和项目内容插件，离线时回退到本地索引。没有索引仍可查本批重名。查重不预留名称，创建前须在 UE 复核。

![名称查重同时显示已占用路径、同批重复和离线待复核状态](docs/images/name-check.png)

## UE 与交互验收

### 先检索已有蓝图

[资产检索](04-asset-search/references/search.md)支持从 `.uproject`、Content 目录或 JSON 清单建立本地索引，生成可离线打开的检索页。查洗衣机可同时筛选「开合」和「容器取放」，再看父类、组件模板、引用网格和动作线索。索引需主动更新，已有工程只作参考。

### 按材质槽导入

[UE 导入工具](09-asset-ue-import/使用说明.md)按清单匹配材质槽，导入静态网格、贴图并创建或复用材质实例。依次执行 `preflight` 预检、`apply` 新建、`verify` 回读。导入前通过 UE 资产注册表再次核对名称，遇到冲突停止。

| 母材质 | 典型用途 | 配置重点 |
| --- | --- | --- |
| `M_PBR` | 硬表面、包装印刷 | 基础色、法线、ORM |
| `M_Leaf` | 叶片 | 基础色、Mask、法线，可选 ORM |
| `M_Translucent` | 薄塑料、纱帘 | 基础色，按需接 Mask、AO |
| `M_Decal` | 标识、污渍 | 配合贴花组件使用 |
| `M_Glass` | 透明瓶身、玻璃 | 单独的粗糙度贴图、颜色和透明度参数 |

当前导入配置面向 TongSIM，使用[母材质路径表](09-asset-ue-import/profiles/TongSIM.json)及对应工程目录。其他项目可先试用独立质检和清单预览。实际导入前需适配工程定位、路径约束、材质参数与类名。

### 可交互资产交付

新增可交互蓝图必须继承 `BaseObject`。每个 BP 交付一张 **512 × 512 透明背景 PNG 渲染缩略图** 和一个同名 **JSON 标注信息文件**。脚本按实际蓝图生成名称和对象路径，提交时校验继承关系、图像尺寸、透明度和标注字段。见[工作区交付清单](16-asset-workspace/README.md#可交互资产交付内容)与[导出说明](10-asset-interaction/使用说明.md)。

### 蓝图验收要验证动作

[蓝图检查](10-asset-interaction/使用说明.md)读取已有 BP 的父类、组件和引用，生成可填写的验收单。单个工程外文件只能提供包内信息。在工程中可进一步读取组件模板、层级和约束，最终由测试人在目标版本中实测。

以瓶盖为例，查到独立瓶盖组件，只能说明存在这项配置。还要实际取下瓶盖，移动瓶身，检查两者能否独立运动，再装回并检查对齐。验收单填写后导出 JSON。参考蓝图的测试结果不能替代目标蓝图验收。

## 手动操作

需要自己选文件、查看报告或填写验收单时，可使用本地桌面工作台。独立运行无需连接 Codex，也不会推进生产任务。

1. 在 Windows 安装带 Tcl/Tk 的 Python 3.10 或更高版本。双击根目录的 **TongSIM 资产工作台.exe**，也可用 [资产工作台.cmd](资产工作台.cmd) 查看启动信息。保留启动器和 `15-asset-tools` 在同一目录。
2. 在「资产质检」选交付目录或单个 FBX，在「交互验收」选蓝图。可按需关联任务单。新资产在「名称查重」里核对，已有资产先[更新本地索引](04-asset-search/references/search.md#2-更新索引)再检索。
3. 从「检查记录」打开[水瓶报告示例](07-asset-validation/examples/TongWater_550.html)或本机报告。按 `Ctrl + K` 可查找工具、任务、报告和规范。实测记录记得在关闭页面前导出。

![TongSIM 本地工作台，供手动选择交付文件、查重和查看验收记录](docs/images/workbench.png)

*界面使用演示索引和仓库内的样例报告。*

仅需验收外部交付包时，可单独下载并解压 [资产质检工具包](07-asset-validation/dist/TongSIM-Asset-Validation.zip)，双击包内的 `资产质检.cmd`。完整的修复和交互入口在工作台中。

## 命令行示例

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

## 模块索引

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

**当前边界**　自动建模、自动绘制贴图、自动创建交互 BP、语义标注和资产管理平台入库仍需后续开发或人工完成。

**旧版升级**　拉取更新后，如果旧目录里还留有本地文件，请按上表把索引、验收记录和任务分别合并到 `04-asset-search/local/`、`10-asset-interaction/local/` 和 `16-asset-workspace/`。同名文件先核对版本，保留最新工作记录。

### 参与改进

提交问题时，请附上工具名称、环境版本、最小复现步骤、预期和实际结果。建议使用自行制作的最小样例，分享报告前检查用户名、绝对路径和联系方式。生产任务、项目快照和验收记录保存在本机，提交前请核对文件清单。

## 开源许可

**[MIT 许可证](LICENSE) 仅适用于本项目的原创工具代码。** 分发代码或其重要部分时，请附上版权声明和许可声明。

资产制作规范、插图、界面截图、项目案例及相关资料不在此授权范围内。项目名称、商标和标志的使用权未随代码授予。第三方软件与资源遵循各自的许可条款。

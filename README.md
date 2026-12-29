# TongSIM 资产生产工作台

**面向 Unreal Engine 仿真项目的三维资产生产、质检与交互验收工具集。**

收到一批 FBX 和贴图，可以直接检查交付包。要从头制作一件可交互资产，可以用一张 `task.json` 记录部件、面数、材质、蓝图动作和验收要求，跟踪每轮交付与返修。

[快速开始](#快速开始) · [生产流程](#生产流程) · [质检与修复](#质检与修复) · [UE 与交互验收](#ue-与交互验收) · [模块索引](#模块索引) · [制作规范](asset-specification/README.md)

![TongSIM 本地工作台，可选择单个 FBX 或完整交付文件夹，也可以关联生产任务](docs/images/workbench.png)

*工作台使用本机浏览器。图中的资产索引为演示数据，检查记录来自仓库内的样例报告。*

## 快速开始

| 我现在要做什么 | 从哪里开始 | 能拿到什么 |
| --- | --- | --- |
| 先看看报告 | 下载后打开 [矿泉水瓶质检报告](asset-validation/examples/TongWater_550.html) | 问题位置、修改建议和逐部件数据，无需安装软件 |
| 检查别人交付的资产 | 工作台 → 资产质检 → 选择文件夹 | HTML 报告和 JSON 数据，无需创建生产任务 |
| 新建 BP、SM 前查重 | 工作台 → 名称查重 → 粘贴名称或选择任务 | 工程中已占用的路径、同批重名和待复核项 |
| 找一个能开合的物体作参考 | [建立本地索引](asset-search/references/search.md#2-更新索引) → 资产检索 → 筛选动作 | 候选蓝图、父类、组件及引用网格 |
| 验证蓝图能否交互 | 交互验收 → 选择 `.uasset` → 生成验收单 | 待测动作、预期结果和可导出的实测记录 |
| 跟进一件资产的制作进度 | [任务单](asset-workspace/TongWater_001/task.json) → [调度命令](asset-production/references/dispatch.md) | 当前阶段、负责模块、有效交付物和下一步 |

### 启动工作台

1. 在 Windows 安装 **Python 3.10 或更高版本**，勾选 Tcl/Tk。下载完整仓库并解压，或在 PowerShell 中运行下方命令。
2. 双击根目录的 **TongSIM 资产工作台.exe**。也可以双击 [资产工作台.cmd](资产工作台.cmd) 查看启动信息。启动器要与 `asset-tools` 保持在同一目录。
3. 先打开「检查记录」里的矿泉水示例。按 `Ctrl + K` 可查找工具、任务、报告和规范。需要桌面入口时，为启动器创建快捷方式即可。

```powershell
git clone https://github.com/PizzaHunters/Asset-Production-Community.git
cd Asset-Production-Community
.\资产工作台.cmd
```

| 使用范围 | 环境要求 |
| --- | --- |
| 浏览规范、示例和已有报告 | 下载后本地查看。工作台在本机运行，无需 AI 服务或 API 密钥 |
| 网格、UV、贴图实测与修复 | Blender，需有 FBX 导入器、NumPy 和 OpenImageIO。已在 Blender 5.2.2 验证，可用 `BLENDER_EXE` 指定路径 |
| 生产任务调度 | `uv run --script` 自动准备依赖，或自行安装 `jsonschema>=4.22,<5` 后用 Python 运行 |
| 资产检索、蓝图静态检查 | 可读本地工程、独立蓝图文件或约定格式的 JSON 清单，按所用工具选择数据源 |
| 写入 UE、核对工程效果 | 需另备 TongSIM 工程、对应 UE 环境及母材质。仓库不含引擎、工程资产或完整工程索引 |

仅需验收外部交付包时，可单独下载并解压 [资产质检工具包](asset-validation/dist/TongSIM-Asset-Validation.zip)，双击包内的 `资产质检.cmd`。完整的修复和交互入口在工作台中。

## 生产流程

```mermaid
flowchart TD
    A["需求与项目规范"] --> B["任务单 task.json · 制作方案 plan.json"]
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

图中包含工具检查和人工制作环节。只交文件的任务跳过 UE。检索、效果图评审、语义标注和发布按任务配置启用。工作台中的独立检查不会改写任务或 UE 工程。

### 一张任务单怎么用

以 [550 mL 矿泉水瓶](asset-workspace/TongWater_001/task.json) 为例，瓶身和瓶盖是两件网格，装配后按一件资产验收。

| 制作问题 | 任务中如何约定 | 验收时看什么 |
| --- | --- | --- |
| 哪些部件需要分开 | 瓶身、瓶盖各导出一个 FBX | 瓶底轴心、瓶盖旋转轴、装回后瓶口对齐 |
| 面数怎么算 | 整件 LOD 0 上限 3,000 三角面 | 两个部件合计，不能各用 3,000 |
| 贴图如何交付 | 基础色、法线、ORM，另交分区 Mask | ORM 的 R/G/B 分别存 AO、粗糙度和金属度。独立遮罩用于区分部位 |
| 什么算交互通过 | 抓取、取盖与装回、倾倒时液位变化 | 在目标 BP 上执行动作，记录构建版本、预期和实际现象 |

[任务单](asset-production/task.schema.json)规定交付要求，[制作计划](asset-workspace/TongWater_001/source/plan.json)拆分做法，[回执](asset-workspace/TongWater_001/source/plan.result.json)记录本轮产物。调度器核对任务号、阶段、修订号与文件后接收回执。返修生成新版本，历史记录留作追溯。

仓库附带的水瓶任务停在规划阶段。也可以对照[静态椅子模板](asset-production/assets/task.json)和[洗衣机设计](asset-planning/examples/WashingMachine_001/design.json)，了解纯文件交付与可交互资产的区别。

## 质检与修复

**面数合格，为什么报告仍显示未通过？** [样例报告](asset-validation/examples/TongWater_550.json)中，瓶身 2,554 面，瓶盖 432 面，合计 2,986 面。问题来自基础色文件 `T_TongWater_550_BC.png`。确认用途后，应按规范改为 `T_TongWater_550_D.png`，再复检副本。

![水瓶文件质检，显示三角面合计及基础色命名错误](docs/images/file-review.png)

该报告来自一次独立送检，展示的是文件检查结果。仓库未附送检原件，示例可看修复预览。要生成副本，请选择自己的交付包。

| 检查项 | 工具可以检查 | 仍需人工确认 |
| --- | --- | --- |
| 命名与清单 | 前缀、分隔符、贴图后缀、同批重名、任务部件与贴图缺失 | 英文名是否准确、是否应该直接复用 |
| 网格 | 尺寸、变换、三角面预算、重复面、退化面、孤立几何、非流形边 | 轴心用途、朝向、轮廓、平滑、碰撞 |
| 主 UV | 缺失、越界、退化和单网格内重叠 | 有意堆叠、拉伸、像素密度及跨部件复用 |
| 贴图 | 解码、分辨率、位深、通道数和可选的完整 PBR 清单 | 实际通道内容、法线方向、材质观感 |

```mermaid
flowchart LR
    A["原始交付包"] --> B["只读质检"]
    B --> C["预览路径和修复项"]
    C --> D["人工勾选"]
    D --> E["生成独立副本"]
    E --> F["按原规则复检"]
    F --> G["对比报告与变更记录"]
```

[工作台修复](asset-repair/使用说明.md)支持整理文件名和目录、清理符合条件的孤立点、灰度基础色 PNG 扩展为 RGB，以及同规格 AO、粗糙度、金属度合成 ORM。原件保留。任务调度中的自动返修仅处理单纯的孤立点错误，并受返修次数限制。

成功生成副本后，`delivery/` 存参检文件，`report.html` 和 `report.json` 存复检结果，`repair.json` 记录变更。**是否可交付以复检和人工验收为准。**

### 新资产全项目查重

新建资源按完整名称跨目录比较，忽略大小写。尤其要检查交互蓝图 `BP_` 和静态网格体 `SM_`。旧资产保持原样，直接复用时引用原路径。

| 输入 | 结果 |
| --- | --- |
| 已有 `/Game/A/BP_Chair`，拟新建 `/Game/B/BP_Chair` | 名称已占用，换目录仍然重名 |
| 同批提交 `SM_Chair_01` 和 `sm_chair_01` | 同批重复 |
| 同一套资产的 `BP_Chair` 和 `SM_Chair` | 前缀不同，可以成套使用。两个名称仍分别检查占用 |

工作台优先查本机工程和项目内容插件，离线时回退到本地索引。没有索引仍可查本批重名。查重不预留名称，创建前须在 UE 复核。

![名称查重同时显示已占用路径、同批重复和离线待复核状态](docs/images/name-check.png)

## UE 与交互验收

### 先检索已有蓝图

[资产检索](asset-search/references/search.md)支持从 `.uproject`、Content 目录或 JSON 清单建立本地索引，生成可离线打开的检索页。查洗衣机可同时筛选「开合」和「容器取放」，再看父类、组件模板、引用网格和动作线索。索引需主动更新，已有工程只作参考。

### 按材质槽导入

[UE 导入工具](asset-ue-import/使用说明.md)按清单匹配材质槽，导入静态网格、贴图并创建或复用材质实例。依次执行 `preflight` 预检、`apply` 新建、`verify` 回读。导入前通过 UE 资产注册表再次核对名称，遇到冲突停止。

| 母材质 | 典型用途 | 配置重点 |
| --- | --- | --- |
| `M_PBR` | 硬表面、包装印刷 | 基础色、法线、ORM |
| `M_Leaf` | 叶片 | 基础色、Mask、法线，可选 ORM |
| `M_Translucent` | 薄塑料、纱帘 | 基础色，按需接 Mask、AO |
| `M_Decal` | 标识、污渍 | 配合贴花组件使用 |
| `M_Glass` | 透明瓶身、玻璃 | 单独的粗糙度贴图、颜色和透明度参数 |

当前导入配置面向 TongSIM，使用[母材质路径表](asset-ue-import/profiles/TongSIM.json)及对应工程目录。其他项目可先试用独立质检和清单预览。实际导入前需适配工程定位、路径约束、材质参数与类名。

### 蓝图验收要验证动作

[蓝图检查](asset-interaction/使用说明.md)读取已有 BP 的父类、组件和引用，生成可填写的验收单。单个工程外文件只能提供包内信息。在工程中可进一步读取组件模板、层级和约束，最终由测试人在目标版本中实测。

以瓶盖为例，查到独立瓶盖组件，只能说明存在这项配置。还要实际取下瓶盖，移动瓶身，检查两者能否独立运动，再装回并检查对齐。验收单填写后导出 JSON。参考蓝图的测试结果不能替代目标蓝图验收。

## 命令行示例

在仓库根目录的 PowerShell 中运行。下面三条命令可用于熟悉流程，不写入 UE，也不推进任务。

```powershell
# 查看五类母材质配置下的水瓶绑定方案，无需启动 UE
python -X utf8 asset-ue-import/scripts/material_plan.py asset-ue-import/examples/TongWater.json

# 查看任务当前阶段与下一步
uv run --script asset-production/scripts/dispatch.py next asset-workspace/TongWater_001/task.json

# 预览部件、贴图和动作的制作安排
uv run --script asset-production/scripts/dispatch.py plan asset-workspace/TongWater_001/task.json --design asset-planning/examples/TongWater_001.design.json
```

检查实际交付包时，把下方路径换成本机目录。此例要求完整 PBR 贴图，所有 FBX 合计不超过 3,000 三角面。

```powershell
python -B -X utf8 asset-validation/scripts/validate.py "D:\交付\椅子" --max-triangles 3000 --require-pbr
```

## 模块索引

| 入口 | 主要内容 |
| --- | --- |
| [工作台与工具库](asset-tools/使用说明.md) | 桌面启动器、检查记录、检索、规范浏览。附 [启动器源码](asset-tools/workbench/launcher/Launcher.cs) 和 [构建脚本](asset-tools/workbench/launcher/build.ps1) |
| [制作规范](asset-specification/README.md) | 10 类主题，涵盖命名、目录、网格、材质、交互、场景、特效、音频、TA 工具、案例与验收 |
| [任务调度](asset-production/references/dispatch.md) · [工作区](asset-workspace/README.md) | 任务单、状态、交付回执、修订历史、人工评审 |
| [需求拆解](asset-planning/references/planning.md) | 按任务和设计说明生成制作计划 |
| [资产检索](asset-search/references/search.md) | 本地索引、动作线索、可复用候选 |
| [自动质检](asset-validation/使用说明.md) · [资产修复](asset-repair/使用说明.md) | 独立送检、按单检查、修复副本、复检对照 |
| [工程导入](asset-ue-import/使用说明.md) · [交互验收](asset-interaction/使用说明.md) | 材质配置、回读检查、蓝图静态分析、实测记录 |
| [知识库](asset-knowledge/README.md) · [模板库](asset-templates/README.md) | 预留用于积累复验案例、制作模板和解决办法 |

各模块的 `SKILL.md` 描述调用条件、操作步骤和交付要求，便于 AI 助手按项目规则使用工具。自动建模、自动绘制贴图、自动创建交互 BP、语义标注和资产管理平台入库仍需后续开发或人工完成。

### 参与改进

提交问题时，请附上工具名称、环境版本、最小复现步骤、预期和实际结果。建议使用自行制作的最小样例，分享报告前检查用户名、绝对路径和联系方式。生产任务、项目快照和验收记录保存在本机，提交前请核对文件清单。

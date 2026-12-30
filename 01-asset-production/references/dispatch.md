# 资产生产调度与回执约定 v1.0

## 一、谁负责写什么

一个任务目录保留同一件资产从需求到验收的完整记录。以矿泉水瓶为例，瓶身和瓶盖是两个部件，共用一张任务单。十把不同椅子分十张任务单，使用相同的批次号。

| 角色 | 读取 | 写入 |
| --- | --- | --- |
| `asset-production` | 需求、任务单、当前回执 | 初始化工作区，更新 `state` 和 `history`，给出下一步 |
| 生产模块 | 任务要求、有效文件、相关规范 | 新的交付文件和一份结果回执 |
| `asset-specification` | [规范索引](../../02-asset-specification/README.md)与[验收索引](../../02-asset-specification/09-acceptance/01-review-checklist.md) | 提供规则依据，任务内只记录规范版本 |
| 评审人 | 效果图、交付物、测试报告 | 通过或退回，注明原因和返工范围 |

[工具库](../../15-asset-tools/README.md)提供执行脚本，[模板库](../../14-asset-templates/README.md)提供可复用结构，[经验库](../../13-asset-knowledge/README.md)提供已复验案例。[工作区](../../16-asset-workspace/README.md)保存单次生产记录。四者按需使用，不单独占用生产步骤。

## 二、任务单

[静态椅子模板](../assets/task.json)只交付文件。[矿泉水瓶试点](../../16-asset-workspace/TongWater_001/task.json)包含 UE、交互、标注和效果图确认。字段约束以 [JSON Schema](../task.schema.json) 为准。

| 字段 | 用法 |
| --- | --- |
| `schema_version` | 协议版本。当前为 `1.0` |
| `task_id` | 与工作区目录同名，如 `TongWater_001`。编号不参与 UE 资源命名 |
| `asset` | 英文资产名、展示名、分类、交付版本、原始需求、附件，可选批次号 |
| `spec_revision` | 本次采用的规范所在 Git 提交。可用 `git log -1 --format=%H -- 02-asset-specification` 查看 |
| `requirements` | 每个部件的网格名和轴心、整件 LOD 0 三角面上限、单位与朝向、贴图清单、交互动作及验收标准 |
| `target` | `ue` 为 `null` 时不进引擎。指定工程时记录工程名、版本、Prefab 目录、母材质、实例和可选蓝图。交互任务必须有蓝图。标注和入库分别开关 |
| `workflow` | 是否检索、是否先审效果图、每道质检允许的自动修复次数。设为 0 时直接转人工 |
| `state` | `stage` 当前步骤，`status` 当前状态，`revision` 已接收回执数 |
| `history` | 按顺序记录 UTC 时间、需求摘要值、模块回执和输出文件摘要值。调度器回放历史核对状态 |

建单后首次提交回执前可校对需求。开始后若需求或规范版本变化，新建任务号并提高 `asset.version`。普通返修沿用任务号，只增加 `state.revision`。工程目录使用 UE 包路径，工作区文件使用相对路径和正斜杠。项目名由 UE 工具映射到本机工程，避免将个人盘符写进公共模板。

## 三、阶段和交付

| 阶段 | 责任方 | 交付或条件 |
| --- | --- | --- |
| `plan` | asset-planning | 按[资产规划](../../03-asset-planning/references/planning.md)交付一份计划。首轮用 `source/plan.json`，返工用 `source/r<revision>/plan.json` |
| `search` | asset-search | 可选。检索记录和 `strategy`。`create` 新建，`adapt` 基于素材改造，`reuse` 整套复用。后两者填 `source`，标明素材及版本 |
| `concept → concept_review` | asset-planning → 评审人 | 可选。先交 `concept/` 下的效果图，再人工确认 |
| `model` | asset-modeling | `models/` 下每个部件一个同名 .fbx 文件。完整复用时由检索步骤一起交付模型和贴图 |
| `texture` | asset-texturing | `textures/` 下按清单交付贴图。清单为空或完整复用时跳过 |
| `file_check` | asset-validation | 按[文件质检说明](../../07-asset-validation/使用说明.md)实测有效交付物，回执只引用 `validation/r<revision>/file_check.json` |
| `ue_import` | asset-ue-import | UE 任务导入网格、绑定实例和碰撞，交付工程资产路径和配置记录 |
| `interaction` | asset-interaction | 核对 `BaseObject` 继承，提交 512 × 512 透明 PNG 缩略图、同名 JSON 标注信息文件和 UE 回读记录，保留可复现的测试动作 |
| `annotate` | asset-annotation | 可选。交付类别、属性、用途和语义标注文件 |
| `ue_check` | asset-validation | UE 任务验证比例、材质、碰撞、依赖和每个交互动作，提交工程报告 |
| `repair` | asset-repair | 仅在质检失败且可自动修复时插入。提交修复报告后返回原质检 |
| `final_review` | 评审人 | 对照实际交付物、报告和验收要求明确通过或退回 |
| `publish` | asset-publish | 仅在 `target.publish=true` 且最终通过时派发。将目标库、版本、路径等凭据写入 `output/` |
| `done` | 总调度 | 本次约定范围已结束。未要求发布的任务在最终验收通过后直接结束 |

每次只派发当前步骤。`next.route` 展示正常顺序，检索完成前暂按新建显示。`next.active_outputs` 列出当前可用文件，旧回执仅供追溯。每轮交付使用新路径，如 `models/r3/SM_TongWater_Cap.fbx`，保持资源文件名不变。

交互任务按 `next.interaction_delivery.outputs` 准备文件。提交 `interaction` 的 `done` 回执时，调度器核对 `components.json` 的目标蓝图及继承结果、PNG 的实际尺寸和透明度、JSON 的名称、对象路径和 11 个字段。详见[工作区交付清单](../../16-asset-workspace/README.md#可交互资产交付内容)。即使跳过可选的 `annotate` 阶段，也要交付这两份文件。

## 四、模块怎样交接

阶段开始时读取 `next`。模块独立保存 `result.json`，将任务号、版本、阶段和模块名原样回传。下面是规划完成时的格式示例。规划文件须已实际生成，并与本轮任务、部件、动作、交付清单和检查项一致。命令 `plan --write` 另存 `plan.result.json`，无需手填。

```json
{
  "task_id": "TongWater_001",
  "revision": 0,
  "stage": "plan",
  "module": "asset-planning",
  "actor": "planner",
  "outcome": "done",
  "summary": "确认瓶身与瓶盖独立交付，共用一套贴图，整瓶不超过 3000 个三角面。",
  "outputs": ["source/plan.json"]
}
```

回执公共字段见 `task.schema.json` 内的 `$defs.result`。`outputs` 列出实际交付文件，不包含回执本身。`done` 和质检 `failed` 都要有非空文件。工具缺失或执行中断使用 `blocked`，填写 `summary` 说明原因，不提交虚构的交付物。

**文件质检**　使用 `uv run --script $cli inspect $task --write` 生成实测报告和回执。核实报告后用 `apply` 登记生成的 `file_check.result.json`。提交 `done` 和 `failed` 时会重新实测，对比有效输入、版本、检测数据和回执。仅提示项保留到人工复核，检测未完成则阻塞。外部送审使用独立工具，无需建单。

下面是文件质检通过时的附加字段示例，不能手填替代真实报告。

```json
{
  "checks": {
    "naming": true, "transforms": true, "topology": true,
    "uv": true, "textures": true
  },
  "triangles": {"SM_TongWater_Body": 2554, "SM_TongWater_Cap": 432}
}
```

仅当所有必查项为真、部件齐全且 2,554 + 432 ≤ 3,000 时，调度器才接受该面数结果。`ue_check` 按 `next.checks` 填写，例如 `interaction.RemoveCap`。报告应注明版本、测试步骤、实际结果和问题位置。

**返修规则**

- 质检不通过时提交 `failed`、原因和报告。仅确定可修复的项目附 `auto_fix: true`。两个质检步骤分别计数，人工恢复不重置该任务已用次数。
- 文件修复交付新一整套 FBX、贴图及修复报告，替代上一套文件。UE 修复只改工程配置并交报告。若需改模型，退回 `model` 并重走导入和质检。
- 不可自动修复、用尽次数、执行受阻或人工退回均进入 `blocked`。明确返工范围后 `resume` 回到当前或更早的制作步骤，使下游结果和验收失效。已发布任务若需变更新建版本。
- 回执过期、模块不匹配、缺少文件、路径越界或重复提交时拒绝写入。写入使用 `task.lock` 和同目录临时文件替换。若进程异常退出，先核实锁内进程号和任务状态再处理残留锁。

**新增名称查重**

用 `uv run --script 01-asset-production/scripts/dispatch.py names <task.json>` 查询模型、贴图、蓝图和实例的候选名称，不改变任务。直接新建时检查模型、贴图及目标 BP。待检索任务先提示占用情况，选择新建或改造时拦截冲突。文件质检再查实际交付名。材质实例能否复用由导入清单决定。新建前在 UE 复核，既有资产、旧任务和旧回执保持原样。

## 五、运行

在仓库根目录使用 PowerShell。`uv` 按脚本声明准备独立的 Python 依赖。前两条调度命令仅读取任务。

```powershell
$cli = '01-asset-production/scripts/dispatch.py'
$task = '16-asset-workspace/TongWater_001/task.json'
uv run --script $cli check $task
uv run --script $cli next $task
```

新建另一件资产时，复制模板，填写新的任务号、资产信息和交付要求，再执行 `init`。已有同名目录会保留并拒绝重复建单。

```powershell
uv run --script $cli init ./draft.json
uv run --script $cli apply $task ./result.json
```

人工决定使用独立入口。以下命令是不同状态下的用法，`$rev` 取本次实际审阅的版本，`$reviewer` 和 `$note` 填真实评审人和意见。

```powershell
uv run --script $cli review $task approved --revision $rev --actor $reviewer --note $note
uv run --script $cli review $task rejected --revision $rev --actor $reviewer --note $note
uv run --script $cli resume $task --restart-from model --revision $rev --actor $reviewer --note $note
```

`ready` 可派工，`waiting_review` 等待评审，`blocked` 需要处理原因，`completed` 已结束。命令返回码 0 表示操作成功，仍须看任务状态。返回码 2 表示本次输入或文件检查未通过。

**第一版范围**　命令行负责本地建单、路由、交接和复核记录。`check` 核对结构、历史及有效文件摘要，不解析 FBX 几何或启动 UE。`inspect` 使用 Blender 实测文件。UE 内验证与入库仍需对应工具执行。评审人姓名由操作者填写，尚未接入账号权限。

运行[调度测试](../tests/test_dispatch.py)时只创建临时任务。

```powershell
uv run --with "jsonschema>=4.22,<5" --with "Pillow>=11.3" python -m unittest discover -s 01-asset-production/tests
```

## 六、UE 工程实测记录

`ue_check` 需要比例、材质、碰撞、依赖和任务定义的每个交互动作。蓝图任务用[蓝图检查](../../10-asset-interaction/使用说明.md)生成目标验收单。没有蓝图的 UE 任务可用以下第一条命令取得同结构空表。任务进入本阶段后再填写，退回重做后需按新修订重新验收。

```powershell
$tool = "01-asset-production/scripts/dispatch.py"
$task = "16-asset-workspace/TongWater_001/task.json"
python -X utf8 $tool ue-check $task
python -X utf8 $tool ue-check $task --record .\review.json
python -X utf8 $tool ue-check $task --record .\review.json --write
```

`tester` 填实测人员，`build` 填工程版本或构建号。每个检查项在 `actual` 写实际现象，`status` 选 `passed` 或 `failed`。待测、空白、旧版本、参考蓝图和独立记录均不能提交。系统核对记录完整性与回执一致性，实测真实性由测试人负责。

`--write` 保存 `validation/r<修订号>/ue_check.json` 和 `ue_check.result.json`，不推进任务。核对后用 `apply` 提交返回的回执路径。任何一项失败默认交人工定位，通过后进入最终人工评审。提交新的 UE 回执时，调度器会复核实测报告中的任务、蓝图、版本、检查项、测试人和结论。

## 七、文件返修

仅当文件质检报告只包含孤立几何错误、任务还有自动返修次数且已进入 `repair` 时运行。先预览，核对原文件、目标路径和清理范围后再写入。

```powershell
uv run --script $tool repair $task
uv run --script $tool repair $task --write
```

成功时写入新修订的模型和贴图，在 `validation/r<修订号>/` 输出修复记录及 `repair.result.json`。核对后通过 `apply` 提交回执，返回 `file_check`。重新运行 `inspect --write` 并提交新的质检回执。若无法安全清理，按阻塞原因交人工处理。独立交付包请使用[工作台修复](../../08-asset-repair/使用说明.md)。

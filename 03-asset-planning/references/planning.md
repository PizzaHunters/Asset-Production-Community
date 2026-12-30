# 资产规划操作

## 任务单与计划

`task.json` 约定交付标准，`plan.json` 分配制作方法。只改变做法时可以退回规划，改变已经登记的交付要求时另开任务版本。计划的内容约束见 [plan.schema.json](../plan.schema.json)，状态转换见[调度约定](../../01-asset-production/references/dispatch.md)。

| 从需求中提取 | 任务单 | 制作计划 |
| --- | --- | --- |
| 哪些零件要动 | 网格名、轴心 | 部件做法、FBX 清单 |
| 物体表面怎么表现 | 贴图名、工程母材质与实例 | 材质分区、贴图用途、通道与复用方式 |
| 能执行哪些操作 | 动作 ID 和预期结果 | 同一 ID 对应的组件与实现方法 |
| 怎样验收 | 整件 LOD 0 面数上限、验收动作 | 文件和 UE 两组检查项、返修次数 |
| 哪些步骤执行 | 交付目标、流程开关 | 责任模块、建议工具和阶段交付物 |

## 已有任务

以下命令在仓库根目录运行。第一条读任务，第二条只预览计划。

```powershell
$cli = '01-asset-production/scripts/dispatch.py'
$task = '16-asset-workspace/TongWater_001/task.json'
$design = '03-asset-planning/examples/TongWater_001.design.json'
uv run --script $cli next $task
uv run --script $cli plan $task --design $design
```

通过 `--write` 保存计划和回执。首次使用 `source/plan.json` 与 `source/plan.result.json`。返工时使用当前回执版本号，例如 `source/r3/plan.json`。文件相同时重复执行安全，内容不同会停止并保留原稿。省略 `--design` 只能得到按任务约束生成的通用做法，应在正式交接前补充资产特有细节。

```powershell
uv run --script $cli plan $task --design $design --write
```

核实计划并准备进入生产后，才提交本轮生成的 `plan.result.json`。下方命令会推进真实任务。只看设计时不用执行。

```powershell
uv run --script $cli apply $task 16-asset-workspace/TongWater_001/source/plan.result.json
```

## 一句话如何变成新任务

> 制作一台米家洗衣机，要求机器人能够打开盖子、放入衣服、启动洗衣机。

| 使用动作 | 拆解结果 | 验收方式 |
| --- | --- | --- |
| 开盖 | 机盖独立，旋转轴对齐铰链 | 连续开合，检查转轴偏移和穿插 |
| 放入衣服 | 机身留开口，滚筒单独设置容器范围 | 机器人能从开口放入和取出衣物 |
| 启动 | 面板触发状态变化，滚筒转动并播放音效 | 检查状态、转动和声音同步 |

Codex 先按[米家洗衣机案例](../../02-asset-specification/08-examples/01-washing-machine.md)整理[结构化需求](../examples/WashingMachine_001/brief.json)和[制作做法](../examples/WashingMachine_001/design.json)。案例中的 12,000 面预算、目标工程与目录均为演示设定。正式任务应按实际需求填写。

脚本读取结构化 JSON。省略规范版本时读取最近一次变更 `02-asset-specification` 的 Git 提交。缺省使用 cm 和 Y+，只交付文件，检索、效果图评审、标注和发布均关闭，自动修复为 0 次。没有指定硬性面数上限或没有为交互配置工程目标时，必须先补全。

以下示范在新临时目录运行，不改变生产工作区。`draft` 不覆盖已有的不同文件，`init` 不覆盖已有任务。

```powershell
$cli = '01-asset-production/scripts/dispatch.py'
$example = '03-asset-planning/examples/WashingMachine_001'
$demo = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $demo | Out-Null
uv run --script $cli draft "$example/brief.json" --out "$demo/draft.json"
uv run --script $cli init "$demo/draft.json" --workspace $demo
uv run --script $cli plan "$demo/WashingMachine_001/task.json" --design "$example/design.json" --write
```

## 计划校验

- `strategy` 为 `pending_search` 表示尚待检索。`create_or_adapt` 步骤在整套复用时跳过，文件质检保留。关闭检索时直接采用 `create`。
- `apply` 校验任务编号、规划时的回执版本、需求摘要、规范版本、部件、贴图、UE 目标、动作、阶段与验收项。拒绝空文件、空对象、重名键、额外输出和过期计划。阶段完成后，`next` 复核当前计划，`check` 复核全部有效文件与已登记的摘要。
- `standards` 路径相对 `02-asset-specification/`。生成和首次提交时检查当前仓库内的规范文件。`spec_revision` 记录版本，不会自动恢复历史文件。`verify` 记录后续应核实的条件，需在对应制作步骤复查。
- `steps` 中的工具为建议。该命令不会启动 Blender、外部生成服务或 UE，也不会自动验收或发布。

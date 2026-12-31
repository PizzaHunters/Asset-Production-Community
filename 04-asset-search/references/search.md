# 资产检索说明

## 1. 查资产

双击 `04-asset-search/local/TongSIM/index.html`。页面默认显示仿真物体 BP，点“有交互线索”可缩小范围。多选动作时取交集。点击卡片查看父类、组件模板、引用资源和待测动作，复制 UE 包路径。

例如，查洗衣机可同时选“开合”和“容器取放”。查液体容器可同时选“握持姿态”和“内部液体”。查不到时切换“全部蓝图”，再搜索物件或组件英文名。中文词只覆盖部分常用品类。

工作台和离线检索页都能按名称、标签、UE 路径、组件类名和组件模板搜索。用空格分隔多个词可要求同时命中，例如 `WashingMachine GrpcContainerComponent`。按回车或点“搜索”立即查看结果。切换网格和列表时保留当前页和已选资产。

页面和命令都读本地快照。工程离线、平台未接入时仍能查询。快照不会自动更新，使用前核对来源和索引时间。

## 2. 更新索引

在仓库根目录运行，使用 Python 3.10 及以上版本，无额外依赖。

```powershell
$tool = "04-asset-search/scripts/search.py"
$index = "04-asset-search/local/TongSIM"
python -X utf8 $tool scan "D:/TongSim/trunk/TongTestUE5.uproject" --plugins "D:/TongSim/trunk/Plugins/TongSim" --legacy --thumbnails --out $index
```

- `scan` 接受任意 `.uproject` 或内容目录。只读扫描 `.uasset`，不启动 UE，不处理关卡、运行时生成物和已打包游戏。每个文件取一个主资产。无法读取的文件保留为“类型未解析”。
- `--plugins` 可重复指定插件文件或上级目录。仅将明确指定、带 Content 的插件纳入范围。插件包路径按插件名推定，特殊挂载点需在 UE 核对。
- `--legacy` 只按完整包路径和对象名匹配 `Config/owlinfo.json` 来补检索词。缺少旧表也能运行。`--thumbnails` 优先复制名称唯一的蓝图历史预览，缺图时尝试读取包内缩略图。缩略图不代表最新外观。
- 每个来源使用独立输出目录。`index.html` 是内置数据的检索页，`thumbs/` 存预览，`index.json` 供命令和其他模块使用。重扫会更新索引，旧预览文件可能保留。`local/` 已忽略，禁止把本机快照和工程预览混入工具提交。

## 3. 查任务

```powershell
python -X utf8 $tool find "洗衣机" --ability open --ability container --index $index
python -X utf8 $tool find --kind interactive --ability liquid --ability grip --index $index
python -X utf8 $tool find "TongWater" --kind mesh --index $index
python -X utf8 $tool task 16-asset-workspace/TongWater_001/task.json --index $index
```

`find` 支持 `object` 仿真物体、`interactive` 有线索的物体、`bp` 全部蓝图、`mesh` 静态网格、`all` 全部文件和 `unknown` 未解析文件。`--limit` 默认返回前 5 项。`--out` 可另存到新 JSON 文件。

`task` 读取资产名称、类别、部件和交互要求。有交互或指定蓝图时优先查 BP，否则查静态网格。`mesh_references` 列出蓝图引用、索引中确有同名静态网格的任务部件。`matching_templates` 补充同名组件模板。引用与名称匹配不能证明装配、碰撞或动作正确。

- `candidates` 是同类或部件匹配结果。`hints` 是有配置线索的动作。`no_evidence` 是仍需核对的动作。
- `actions` 按要求列出同类命中数量和跨类别参考。`signal` 为空表示未定义静态检查方法。例如独立瓶盖组件不能证明瓶盖可取下或装回。
- 正式 `search` 阶段把报告放在任务目录 `source/r<当前修订号>/search.json`，再按调度约定提交回执。选 `adapt`、`reuse` 须说明来源和版本。整套复用还须交付任务要求的 FBX 和贴图。报告自身不触发步骤跳转。

## 4. 判断交互

物体候选依据蓝图实际类型和已知仿真物体父类或专用组件筛选。普通蓝图、动画蓝图和界面蓝图可在“全部蓝图”中查看。文件名前缀、旧目录和历史标签均不能赋予交互能力。

| 筛选项 | 静态线索 | 需在 UE 实测 |
| --- | --- | --- |
| 握持姿态 `grip` | TWGripAnimComponent | 抓取、跟手、释放 |
| 开合 `open` | GrpcSwitchDoorComponent 或 GrpcSwitchMeshComponent 配合门抓取脚本或物理约束 | 转轴、行程、阻挡、复位 |
| 容器取放 `container` | GrpcContainerComponent | 物品放入、取出和移动 |
| 内部液体 `liquid` | BP_TW_InternalWaterComponent_C | 液面、余量和停止倾倒 |
| 出液特效 `flow` | BP_TW_LiquidFlowOutNiagaraComponent_C | 出液与接收量是否一致 |
| 坐下 `sit` | AnimSlotComponent 加坐姿动画引用 | 落座、占用、起身 |
| 切割 `cut` | TSCutConfigMeshComponent | 模型、碰撞和状态更新 |
| 灯光 `light`、按钮 `button`、媒体 `media` | 相应的专用控制组件 | 状态切换和反馈 |

仅沿已匹配的父蓝图路径追溯。父类线索会标明来源，子类可能覆盖配置。通用 GrabHandleComponent、GrippableStaticMeshComponent 不单独认定为可拿起。代码动态创建、运行时开关和实际效果需另测。

## 5. 独立数据源

没有工程时，可以从 JSON 清单建索引。后续平台接入时把平台字段映射成相同的事实清单。检索逻辑无需直接读取平台或依赖旧工程。

```json
[
  {
    "name": "BP_SampleCup",
    "path": "/Game/Samples/BP_SampleCup",
    "cls": "Blueprint",
    "parent": "/Script/Engine.Actor",
    "components": ["TWGripAnimComponent"],
    "refs": ["/Game/Samples/SM_SampleCup"]
  }
]
```

```powershell
python -X utf8 $tool manifest facts.json --title Sample --out 04-asset-search/local/Sample
python -X utf8 -m unittest discover -s 04-asset-search/tests
```

`name`、`path`、`cls` 必填。`path` 为唯一包路径。`parent`、`native_parent`、`components`、`refs` 可选，分别表示父类、原生父类、组件类名和引用包路径。清单不导入验收状态或预设交互结论。

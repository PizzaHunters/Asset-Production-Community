# 02 - 内容目录结构

## （一）目录结构总则

1. UE 内容文件夹统一使用帕斯卡命名（PascalCase），每个单词首字母大写，如 `TongWorld`、`RocketPistol`。
2. 新建文件夹只使用英文字母和数字，不使用中文、空格、下划线、连字符及其他特殊字符。如 `Zoë` 写成 `Zoe`。
3. 文件夹按用途或物体类别命名。资产名称按类型加前缀，如 `SM_Chair_01`、`MI_Chair_01`。

## （二）项目文件夹

1. 正式资产统一放在 `Content/<项目名>/` 下。TongWorld 项目根目录为 `Content/TongWorld/`。
2. 项目内外的场景和资产不互相引用。实验性资产单独存放，不参与正式关卡。
3. 新建项目专用资源时，名称应能区分所属项目，如 `M_TongMaster`。避免使用 `M_Master` 这类通用名称。

## （三）TongWorld 目录结构

以下为标准目录示意。已有工程沿用现有路径，按需建目录，不保留空文件夹。

```text
Content/TongWorld/
├── Animations/             动画序列、混合空间、动画蓝图
├── Blueprints/             AI、交互、UI 等逻辑蓝图
│   ├── Characters/         角色蓝图
│   └── Object/             场景物体蓝图
├── Characters/             角色网格、动画等配套资源
├── Effects/                特效发射器、Niagara 系统
├── Materials/              共用材质、材质实例、纹理和材质函数
├── Maps/                   主地图、子关卡
├── Prefab/                 地形、建筑、植物、家具等场景资产
├── Sequence/               关卡序列、渲染预设
├── Sounds/                 Sound Wave、Sound Cue 等音频资源
└── UI/                     控件、图标等界面资源
```

## （四）地图（Maps）

1. 主地图和子关卡统一放在 `Content/TongWorld/Maps/` 下。
2. 关卡较多时，按场景或用途分子目录，如 `Maps/Campaign1/`、`Maps/Arenas/`。
3. 主地图路径示例为 `Content/TongWorld/Maps/SDBP_Map_TW_Town.umap`。

## （五）材质库（Materials）

TongWorld 的共用材质库位于 `Content/TongWorld/Materials/`。其他项目使用独立材质库时，可按项目约定放在 `Content/Materials/`。

| 资源 | 存放位置 | 示例 |
| --- | --- | --- |
| 共用母材质 | `Materials/` | `M_PBR` |
| 共用材质实例 | `Materials/Common/` | 通用金属、纯色材质实例 |
| 共用纹理、材质函数 | 按用途放在材质库已有子目录中 | 通用噪声纹理可归入 `Materials/Utility/` |
| 测试、调试材质 | `Materials/Debug/` | 交付前检查正式资产是否仍有引用 |
| 单件资产专用的材质实例、贴图 | 随模型放在对应类别目录下 | `Prefab/Furniture/MI_Chair_01` |

优先复用现有母材质和材质实例。`Utility/`、`Debug/` 为用途示例，材质库已有结构不随意增删或改名。

## （六）模型库（Prefab）

场景模型通常放在 `Content/TongWorld/Prefab/` 下，按物体类别归档。场景物体的交互蓝图放在 `Blueprints/Object/` 下。

以当前工程中的椅子为例，以下路径相对于 `Content/TongWorld/`。

| 资源 | 路径 |
| --- | --- |
| 静态网格体 | `Prefab/Furniture/SM_Chair_01` |
| 专用材质实例 | `Prefab/Furniture/MI_Chair_01` |
| 交互蓝图 | `Blueprints/Object/BP_TW_Chair_01` |

## （七）目录层级与归组

1. 同一类物体的模型、专用材质实例和贴图放在一起。使用内容浏览器的类型过滤器查找资源，避免重复建 `Assets/`、`Meshes/`、`Textures/`、`Materials/`。
2. 同一用途的动画或音频达到 15 个及以上时，放在一起管理。多角色共用动画可放在 `Characters/Common/Animations/` 下，再按需分为 `Locomotion/`、`Cinematic/`。
3. 上述数量规则不适用于纹理和材质。即使岩石贴图数量较多，专用贴图仍随岩石模型存放，通过名称区分归属。

| 资源 | 推荐路径 | 避免重复分层 |
| --- | --- | --- |
| 岩石模型 | `Prefab/Rocks/SM_Rock_01` | `Prefab/Rocks/Meshes/SM_Rock_01` |
| 角色贴图 | `Characters/T_Hero_D` | `Characters/Textures/T_Hero_D` |

## （八）本地测试与转正式

1. 测试模型、材质和蓝图放在 `Content/Developers/<个人名>/`，也可使用独立的 `Content/<个人名>/`。个人测试内容不提交到正式工程。
2. 需要测试时，在内容浏览器中显示开发者内容。正式资产不得依赖个人测试目录。
3. 测试通过后，在 UE 内容浏览器中将资产移到 `Content/TongWorld/` 对应目录。对原目录执行 `Fix Up Redirectors`，修复重定向后复查引用。

## （九）提交前自检

- [ ] 正式资产归入对应项目，地图、模型、交互蓝图和共用材质各自存放正确。
- [ ] 新建文件夹符合命名规则，没有空目录和重复的类型目录。
- [ ] 正式资产未引用个人测试内容、调试材质或其他项目资源。
- [ ] 移动或重命名后已处理重定向，关卡和蓝图中的引用正常。

## 参考文档

- [01 - 资产命名规范](./01-asset-naming.md)

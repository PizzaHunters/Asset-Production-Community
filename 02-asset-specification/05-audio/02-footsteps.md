# 02 - 角色脚步音效配置

> 飞书示例截图使用 Sound，本机 TongSim 工程使用 `Content/TongWorld/Sounds/`。按工程已有目录查找。

## （一）音频素材准备与 Sound Cue 制作

### 1. 音频资源目录结构

**素材存放位置**　在 `Content/TongWorld/Sounds/Character/Footsteps/` 下按地面类型管理原始音频，同级放置蓝图调用的 Sound Cue。

包含 Carpet（地毯）、Concrete（水泥地）、Grass（草地）、Gravel（砾石）、Laminate（复合地板）、Metal（金属）、MuddyGravel（泥浆砾石）、Pebbles（鹅卵石）、Stone（石头）、Tile（瓷砖）、Water（水面）、Wood（木质）等文件夹。

![脚步音效库](../images/footsteps/01_footstep_library.png)

**原始素材与 Sound Cue 的区别**　文件夹内保存的是音频原始素材（Sound Wave，即导入引擎的 WAV 波形文件）。Sound Cue（声音提示）则是在原始素材基础上组合而成的音频节点资源，用于将多个素材拼接、叠加，并增加随机播放等逻辑，使同一地面的脚步声音在多次触发时产生差异，避免机械重复感。以下以木头（LightWood）为例说明制作过程。

### 2. 以木头为例制作 Sound Cue

**原始素材的导入与命名**　木质轻踩（`Light_Wood`）音效的原始素材存放于 `Content/TongWorld/Sounds/Character/Footsteps/Wood/Light_Wood/WAV` 目录，共 36 个 WAV 文件，命名依次为 LightWood1 ~ LightWood36，遵循“材质子类_序号”规则，便于批量管理与后续引用。建议各素材在响度、时长上保持相对一致，以保证随机播放时的听感稳定。

![木地板脚步采样](../images/footsteps/02_wood_samples.png)

**Sound Cue 节点连线**　打开 Sound Cue 资源 `LightWood_GameReady`，在节点图中将多个 Wave Player（波形播放器）节点的 Output 引脚连接到 Random（随机）节点的输入，再由 Random 节点输出至最终的 Output（扬声器输出）节点。每次触发播放时，Random 节点会从接入的多个 Wave Player 中随机选择一个播放，实现脚步声音的随机化，避免重复。

![随机播放节点](../images/footsteps/03_random_cue.png)

**Sound Cue 常用属性设置**　在 Sound Cue 编辑器左侧的属性面板中，可进行以下常用配置。

- **Volume Multiplier（音量乘数）**　对整体音量进行倍率缩放，示例设置为 0.75。
- **Pitch Multiplier（音高乘数）**　对整体音高进行倍率缩放，示例保持默认 1.0。
- **Attenuation（衰减）**　设置声音随距离的衰减方式，示例未单独设置（None），沿用全局衰减配置。
- **Virtualization Mode（虚拟化模式）**　示例设置为 Restart，控制声音超出可听范围后声音实例的处理策略。
- **Prime on Load（加载时预载）**　勾选后资源在加载阶段即预载入内存，减少首次播放时的加载延迟。
- **Disable Random Branch Culling（禁用随机分支裁剪）**　Random 分支较多时勾选，可避免未被选中的分支被系统裁剪而导致的无声问题。

以上参数以示例项目配置为准，实际项目中可根据音效设计与性能要求灵活调整。

### 3. 六种地面类型的 Sound Cue 清单

根据场景需求，共制作 6 种地面类型的 Sound Cue，基本覆盖场景中的地面内容。

| 地面类型 | 对应 Sound Cue 资源 | 说明 |
| --- | --- | --- |
| 水泥地（Concrete） | `Concrete_GameReady` | 水泥路面脚步音效 |
| 草地（Grass） | `Grass_GameReady` | 草地脚步音效 |
| 木制地面（LightWood） | `LightWood_GameReady` | 木质轻踩脚步音效 |
| 泥土地（MuddyGravel） | `MuddyGravel_GameReady` | 泥土地/泥浆砾石脚步音效 |
| 鹅卵石地（Pebbles） | `Pebbles_Option_1_GameReady` | 鹅卵石地面脚步音效 |
| 石头地面（Stone） | `Stone_GameReady` | 石头地面脚步音效 |

## （二）定义地面声音类型

### 1. 声音类型（Surface Type）的定义

**六种地面声音类型**　为配合脚步音效系统，首先需要定义声音类型（Surface Type）。参考已制作的 Sound Cue，共设置 6 种声音类型，基本覆盖场景中的地面内容。

- 水泥地（Concrete）
- 草地（Grass）
- 木制地面（Wood / LightWood）
- 泥土地（Mud / MuddyGravel）
- 鹅卵石地（Pebbles）
- 石头地面（Stone）

**定义位置与方式**　Surface Type 在物理材质（Physical Material）的属性面板中定义，选中物理材质资源后，在 Details 面板的 Physical Properties（物理属性）分组下，将 Surface Type 设置为对应的地面类型。示例项目中可用的 Surface Type 选项包括 Default、MySurfaceType、Wood、Metal、Grass、Stone、Concrete、Pebbles、MuddyGravel 等，其中 MySurfaceType 为项目自定义的默认表面类型。

### 2. 新增物理材质

**创建位置与命名规范**　新增的 6 种脚步音效物理材质统一放置在 `Content/TongWorld/Materials/Phys` 目录下，命名遵循“`PM_FootStepSounds_`地面类型”规则。

![地面物理材质](../images/footsteps/04_physical_materials.png)

- `PM_FootStepSounds_Concrete` —— 水泥地
- `PM_FootStepSounds_Grass` —— 草地
- `PM_FootStepSounds_Mud` —— 泥土地
- `PM_FootStepSounds_Pebbles` —— 鹅卵石地
- `PM_FootStepSounds_Stone` —— 石头地面
- `PM_FootStepSounds_Wood` —— 木制地面

**勾选对应的 Surface Type**　在每种物理材质资源的 Details 面板中，将 Physical Properties → Surface Type 设置为对应的地面类型（例如木质物理材质选择 Wood），使脚步音效系统能够根据角色脚下的物理材质识别地面类型，并触发对应的 Sound Cue。

![表面类型选择](../images/footsteps/05_surface_type.png)

## （三）为不同地面配置物理材质

### 1. 配置方法

在场景中，对每一类地面材质（Material）设置其物理材质，选中地面物体或地面材质资源，在 Details 面板中找到 Phys Material（物理材质）属性，将其指定为对应地面类型的脚步物理材质。配置完成后，角色踩到该地面时，引擎即可通过物理材质上的 Surface Type 匹配到对应的脚步音效。

### 2. 示例 · 石头地板

**以石头地板为例**　选中地面材质资源，在 Details 面板中将 Phys Material 设置为 `PM_FootStepSounds_Stone` 。保存后角色在石头地板上行走时，即会播放石头地面的脚步音效。

![地面物理材质覆盖](../images/footsteps/06_floor_override.png)

## （四）角色蓝图的修改

### 1. 挂载角色音频组件

在角色蓝图（Character Blueprint，示例资源为 `SDBP_Aich_AIBabyV8`）中，为角色挂载 Character Audio Component（角色音频组件）。挂载后可在右侧 Details 面板中配置角色音效相关参数（如“角色音效”分组下的启用开关与“角色自身声音”映射）。

### 2. 配置脚步声音参数

**脚步声音（按地面材质）结构**　组件提供 脚步声音（按地面材质） 配置项，其数据结构为 Map（映射），键为地面声音类型（Surface Type），值为对应的声音配置，每条配置包含“可选声音”与“音量”两个字段。示例角色中该 Map 共包含 8 个条目，MySurfaceType、Wood、Metal、Grass、Stone、Concrete、Pebbles、MuddyGravel，其中 MySurfaceType 为项目自定义类型，Metal 等条目可预先占位，供后续扩展使用。

![角色蓝图声音映射](../images/footsteps/07_character_audio.png)

**各地面材质的声音配置**　对 Map 中的每个地面类型条目进行配置。

- **可选声音**　声音资源数组，可配置一个或多个声音资源，播放时从中随机选取。示例中 Wood 条目配置的可选声音为 LightWood_ 系列资源。
- **音量**　该地面类型脚步声音的播放音量。示例中 Wood 条目的音量为 3.0。

**音量调试**　配置完成后，进入游戏或 PIE（Play In Editor，编辑器内试玩）模式进行实际行走测试，根据听感逐一调整各地面类型的音量值，确保不同地面之间的音量平衡与整体听觉效果符合预期。如整体偏大或偏小，也可回到 Sound Cue 侧调整音量乘数（Volume Multiplier）。

调试时可先固定角色在单一地面上行走，确认该地面音效与音量无误后，再切换其他地面逐一验证，最后做整体平衡。

## 参考文档

- [01 - 环境音效配置](./01-ambient-audio.md)
- [04 - 材质贴图规范](../01-asset-standards/04-materials-and-textures.md)

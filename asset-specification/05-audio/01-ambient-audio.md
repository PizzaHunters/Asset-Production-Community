# 01 - 环境音效配置

> 飞书示例截图使用 Sound，本机 TongSim 工程使用 `Content/TongWorld/Sounds/`。按工程已有目录查找。

## （一）环境音效类型概述

### 1. 环境音效的两种类型

**全局音效（Global）**　不依赖具体位置、在关卡范围内持续播放的环境音效，角色在任何位置都能听到，多用于整体氛围声。

**区域音效（Local / 局部）**　绑定在场景中特定位置的音效，仅在指定区域内播放，并随角色与声源的距离产生音量衰减，多用于鸟鸣、溪流、风声等定点环境音。

## （二）环境音效素材与场景放置

### 1. 音效素材的存放位置

环境音效素材统一存放于 `Content/TongWorld/Sounds/Environment` 目录下，与角色脚步音效（Footsteps）、物体音效（Tools）等分类目录并列管理，便于统一检索与引用。

**素材命名与内容**　环境音素材采用 `SW_` 前缀加语义名称。

- **`SW_Bird_Song_01`**　鸟鸣音效。
- **`SW_Stream_01`**　溪流音效。
- **`SW_Wind_Tree_01`**　风吹树木音效。

Sound Wave 是 WAV 等音频文件导入引擎后生成的声音资源。

![环境音资源](../images/ambient-audio/01_environment_waves.png)

### 2. 放置到场景中

**直接拖入场景**　在内容浏览器中选中环境音效素材（Sound Wave），直接拖入场景视口（Level），引擎会自动生成对应的环境音效 Actor。

**放置层级与类型**　在 Outliner（大纲列表）中，将生成的环境音效 Actor 放置到 Sounds > Environment 文件夹下，与素材目录保持对应，便于场景管理。其 Type 显示为 Ambient Sound（环境音）。

![大纲中的环境音](../images/ambient-audio/02_ambient_actor.png)

## （三）全局音效配置方式

### 1. 配置入口

选中场景中的环境音效 Actor，在右侧 Details 面板中找到音频组件（Audio Component）的 Sound 参数分组，即可进行全局音效的配置。

### 2. 常用参数配置

在音频组件的 Sound 参数分组中，可配置以下常用参数，以鸟鸣音效（`SW_Bird_Song_01`）为例，界面。

- **Sound**　指定播放的音频资源（Sound Wave），示例为 `SW_Bird_Song_01`。
- **Volume Multiplier（音量乘数）**　整体音量倍率，示例为 0.7。
- **Pitch Multiplier（音高乘数）**　整体音高倍率，示例为 1.0。
- **Low Pass Filter Frequency（低通滤波器频率）**　声音低通滤波的截止频率，示例为 20000.0（全频段通过）。
- **Priority（优先级）**　声音播放优先级，示例为 1.0。
- **Play Multiple Instances（允许多实例播放）**　勾选后允许同一声音叠加播放多个实例。
- **Source Effect Chain（源效果链）**　附加的声音效果链，示例为 None（无）。

![全局音效参数](../images/ambient-audio/03_sound_parameters.png)

## （四）区域音效配置方式

### 1. 基础配置

区域音效首先完成（三）中全局音效的基础配置（指定 Sound 资源、音量乘数、音高乘数等参数），在此基础上再增加衰减（Attenuation）配置，实现随距离变化的听感效果。

### 2. Attenuation（衰减）配置

**开启衰减相关选项**　勾选 Allow Spatialization（允许空间化）与 Override Attenuation（覆盖衰减），使该音效支持空间位置感知，并启用自定义衰减设置。

**音量衰减（Attenuation (Volume)）设置**　勾选 Enable Volume Attenuation（启用音量衰减）后，设置以下参数。

- **Attenuation Function（衰减函数）**　Linear（线性）。
- **Attenuation Shape（衰减形状）**　Box（盒体）。
- **Extents（范围）**　X / Y / Z 分别为 4500 / 250 / 100。
- **Falloff Distance（衰减距离）**　2800.0，即超过核心范围后音量随距离衰减至无声的距离。

**空间化（Attenuation (Spatialization)）**　勾选 Enable Spatialization（启用空间化），使声音具有 3D 方位感，角色可依据声源方向与距离感知声音位置。

![盒状衰减范围设置](../images/ambient-audio/04_box_attenuation.png)

### 3. 衰减范围说明

配置完成后，在场景视口中可以看到衰减范围的线框示意，图中橙色方块的中心方块为核心声音位置（该范围内音量最大），大的外圈方块为衰减范围边界（超出后音量衰减至无声）。

![场景内的衰减范围](../images/ambient-audio/05_falloff_bounds.png)

## （五）注意事项

### 1. 全局与区域音效的选择

**适用范围**　需要全场景持续播放、不受位置影响的氛围音，使用全局音效。需要绑定在具体位置、随距离产生音量变化的环境音（鸟鸣、溪流、风声等），使用区域音效。

**类型确认**　同一素材既可作为全局音效直接使用，也可作为区域音效并配置衰减，具体按场景设计需求决定。

### 2. 衰减参数需与场景规模匹配

**范围设置**　Extents（盒体范围）与 Falloff Distance（衰减距离）应根据实际场景尺寸设置，避免范围过小导致声音过早消失，或范围过大导致衰减效果不明显。

**衰减形状选择**　盒体（Box）形状便于配合室内或规整区域。室外开阔区域可考虑改用 Sphere（球体）等形状，使衰减边界更贴合自然听感。

### 3. 素材规范与音量平衡

**命名与存放规范**　环境音效素材统一使用“SW_”前缀命名，并存放于 `Content/TongWorld/Sounds/Environment` 目录。场景中的环境音效 Actor 统一放置到 Outliner 的 Sounds > Environment 文件夹下。

**音量平衡**　环境音默认音量不宜过大，避免盖过角色与交互音效。多个环境音叠加时，注意整体音量平衡。

区域音效配置完成后，建议在场景中实际行走测试，验证衰减范围与听感是否符合预期，再根据测试结果微调 Extents 与 Falloff Distance。

## 参考文档

- [02 - 角色脚步音效配置](./02-footsteps.md)
- [03 - 物体音效配置](./03-object-audio.md)

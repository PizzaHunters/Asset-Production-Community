# 01 - TA 工具使用

## （一）工具面板概览

### 1. 面板分组总览

**分组构成**

**TA 工具面板共包含三个分组**　Base（基础）、Assets（资产）、TongData（数据），各分组下横向排列对应的功能按钮。

![工具面板分组](../images/ta-tools/01_tools_panel.png)

**分组职责**

- **Base**　基础调试工具，目前提供 Set FPS（帧率设置）功能。
- **Assets**　资产处理工具，包含 Application Transform、Modified Pivot、Texture Size 三个常用功能。
- **TongData**　数据同步脚本组，包含 Update、Audit、Statistics、Get Owl 四个按钮，用于同步网页与平台数据。

## （二）Base 分组 · Set FPS 帧率设置

### 1. 功能说明

点击 Set FPS 按钮可开启 FPS（Frames Per Second，每秒帧数）显示，并设置目标最大帧率，用于观察与限制游戏运行帧率，辅助性能调试。

在弹出的 Set FPS properties 窗口中，设置 Target Max FPS（目标最大帧率） 数值（示例为 194），点击 Ok 确认后生效。

![设置目标帧率](../images/ta-tools/02_target_fps.png)

## （三）Assets 分组 · 资产处理工具

### 1. Application Transform（应用变换）

将视口中手动调整的资产的 Scale（缩放） 与 Rotate（旋转） 应用到资产本身，使资产文件保存的变换数据与视口中的调整结果保持一致。

适用于在场景中摆放时对资产做了旋转或缩放微调、希望将这些调整固化到资产文件上的情况。

### 2. Modified Pivot（修改轴心）

调整资产的 Pivot（轴心） 位置，改变资产旋转、放置时所围绕的中心点，当前支持多类轴心预设。

![轴心预设](../images/ta-tools/03_pivot_presets.png)

**轴心类型**　Modified Pivot 的 Assets Type 下拉菜单中提供以下轴心预设。

- **Top of Centroid**　轴心设置到物体顶部中心。
- **Bottom of Centroid**　轴心设置到物体底部中心（示例所选）。
- **Back of Centroid**　轴心设置到物体背部中心。
- **Centroid**　轴心设置到物体质心（几何中心）。
- **Drawer**　抽屉类物体的轴心预设。
- **Left-Opening Door**　左开门类物体的轴心预设。
- **Right-Opening Door**　右开门类物体的轴心预设。

### 3. Texture Size（贴图尺寸）

调整在 Content Browser（内容浏览器） 中选中的贴图（Texture）的尺寸，支持批量处理。

![贴图尺寸选项](../images/ta-tools/04_texture_size.png)

**尺寸选项**　支持 256、512、1024 三档贴图尺寸，按需选择后点击确认，即可批量调整所选贴图的尺寸。

## （四）TongData 分组 · 数据同步脚本

### 1. 功能说明

**脚本构成**　TongData 分组包含 Update、Audit、Statistics、Get Owl 四个按钮，对应四个由 Python 编写的脚本，用于同步网页与平台之间的数据。

该分组面向数据维护场景，常规美术制作过程中无需操作，保持默认状态即可。

## （五）使用方式

### 1. 通过编辑器底部按钮打开

点击编辑器底部栏中的 美术工具箱 / Art Tools 标签，即可打开 TA 工具面板。

![编辑器底部入口](../images/ta-tools/05_toolbar_button.png)

### 2. 通过 Window 菜单打开并常驻视口

**菜单入口**　在编辑器顶部菜单栏点击 Window，在 UserToolBox 子菜单中选择“美术工具箱”或“Art Tools”，即可打开工具面板。

![窗口菜单入口](../images/ta-tools/06_window_menu.png)

![常驻工具面板](../images/ta-tools/07_docked_panel.png)

**常驻使用**　打开后，工具面板可常驻在编辑器视口中（如视口左侧），便于制作过程中随时调用各工具按钮，无需反复切换菜单。

## （六）注意事项

### 1. Set FPS 使用注意

**目标最大帧率**　Target Max FPS 为目标最大帧率而非强制帧率，数值并非越高越好，建议结合项目性能目标合理设置。

### 2. Application Transform 使用注意

**操作前确认资产**　应用变换会直接修改资产数据，操作前请确认选中的资产无误。如需保留原始状态，建议先复制资产或备份。

### 3. Modified Pivot 使用注意

**轴心类型选择**

**选择轴心类型时需注意物体的朝向与形态**　门类物体需区分左开门 / 右开门，抽屉类物体选择 Drawer 预设，避免轴心位置错误导致旋转与放置表现异常。

### 4. Texture Size 使用注意

**贴图分辨率**　批量调整前记录原设置，先选一张确认清晰度，再按用途批量处理。

### 5. TongData 使用注意

**数据安全**　TongData 脚本涉及网页与平台数据同步，请勿随意触发，避免造成数据异常。

日常美术制作中，最常使用的是 Assets 分组下的三个工具（Application Transform、Modified Pivot、Texture Size），可优先熟悉。Set FPS 多用于性能调试。TongData 分组按需由专人维护。

## 参考文档

- [03 - 静态网格体规范](../01-asset-standards/03-static-mesh.md)
- [04 - 材质贴图规范](../01-asset-standards/04-materials-and-textures.md)
- [01 - 场景问题排查](../07-troubleshooting/01-scene-troubleshooting.md)

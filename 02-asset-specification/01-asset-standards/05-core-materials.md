# 05 - 核心材质球使用规范与配置说明

## （一）材质库存放规范

项目中所有通用材质集中管理，统一路径、统一结构，避免因随意新增或改动造成引用丢失与版本冲突。

### 1. 统一存放路径

**TongWorld 项目**　`/Content/TongWorld/Materials/`

**其他项目**　`/Content/Materials/`

### 2. 目录结构管理

**禁止随意新增**　请勿随意新增材质球或文件夹。新材料需求先按（四）中的流程评估后再入库。

**禁止删除或更改现有结构**　不可删除或更改现有目录结构与已有材质球，否则会导致其他资产引用丢失、材质报错。

## （二）核心材质球解析

以下材质球覆盖场景中最常用的表现需求，优先复用现有材质，再考虑新建实例。

### 1. M_PBR（通用主材质）

最常用的基础材质，绝大多数硬表面、纯色与带贴图物体都从它创建实例，不要另起母材质。

在 00-Global 组调整 Use UV Tiling、Specular、Normal 和 ORM。法线与合图的示例默认值分别为 `T_PBR_Default_N` 和 `T_PBR_Default_ORMA`。01-Diffuse 组的 UseDiffuseTexture 控制是否使用颜色贴图，默认贴图为 `T_PBR_Default_D`。在 Roughness 和 Metallic 分组检查各自的贴图开关。

![通用母材质节点](../images/core-materials/01_pbr_graph.png)

![PBR 实例参数](../images/core-materials/02_pbr_parameters.png)

**纯色用法**　取消勾选 Diffuse 分组下的 UseDiffuseTexture，材质即切换为纯色填充，颜色由下方纯色参数控制。不需要贴图的资产统一用这种方式，可省去贴图资源与采样开销。

![关闭颜色贴图后的纯色预览](../images/core-materials/03_pbr_solid_color.png)

### 2. M_Leaf（植物叶片）

草木、叶片类资产的专用材质，内置风力摆动与遮罩裁切，表现自然的层次感与透光效果。

参数按 UV、Diffuse、Mask、Normal、Other、Wind 六组组织。常用取值为 Brightness 1.0、Sub.Color 0.6（叶片透光色）、Specular 0.5、Roughness 0.8，Wind 组控制摆动强度与频率。

**贴图要求**　Textures 区需配置 BaseColor、Mask、Normal 三张贴图（可根据需要是否启动ORM贴图，默认关闭），Mask 用于裁切叶片轮廓并指定摆动区域，缺失时叶片会显示为整块面片。

![叶片材质节点](../images/core-materials/04_leaf_graph.png)

![叶片材质参数](../images/core-materials/05_leaf_parameters.png)

### 3. M_Translucent（半透明）

需要透光或半透效果的物体，如磨砂玻璃、灯罩、纱帘、薄塑料、水杯等。

结构与 PBR 家族一致，按 UV、Diffuse、Mask、Other、Wind 分组。Global Static Switch 中勾选 UseDiffuseTexture 后由贴图驱动颜色，预览窗口默认使用 `T_PBR_Default_D` 与 `T_PBR_Default_Black`。

**注意事项**　半透明材质叠层渲染开销较高，同类物体尽量共用同一实例。大面积使用时注意排序与投影设置，避免出现闪烁或阴影缺失。

![半透明材质节点](../images/core-materials/06_translucent_graph.png)

![半透明实例参数](../images/core-materials/07_translucent_parameters.png)

### 4. M_Decal（贴花）

无需建模即可在表面叠加图案、污渍、裂纹与标识，常用于地面、墙面、地砖细节与破损痕迹。

Booleans 分组勾选 UseAlbedo 启用颜色贴图。Color correction 下 `Out_Value`、Exposure、Opacity、Saturation 默认 1.0。PBR Settings 下 AO intensity 默认 1.0，Normal intensity、Roughness、Specular 默认 0.0。Textures 区配置 Albedo、Normal、ORM 三张贴图。

**注意事项**　贴花需贴近目标表面且朝向正确，避免与模型穿插导致闪烁。不使用时及时隐藏或关闭，减少叠加渲染开销。

![贴花材质节点](../images/core-materials/08_decal_graph.png)

![贴花实例参数](../images/core-materials/09_decal_parameters.png)

### 5. M_Glass（玻璃 / 空物体）

玻璃、窗面、瓶体等透明物体的通用材质。把参数调为纯透明后，同一材质也可用于需要占位但不可见的空物体。

玻璃表现保留默认折射、反射与高光参数，保证厚度与反光可信。作为空物体使用时仅保留透明通道，关闭反射与高光，避免渲染出可见轮廓或投影。

![玻璃材质节点](../images/core-materials/10_glass_graph.png)

### 6. 地形材质（多层级混合）

**图层结构**　按 Layer 01 至 Layer 09 划分层级，每层独立配置一组纹理与参数，通过 LandscapeLayerCoords 统一坐标后混合输出，最多可叠加九层地表。

**图层参数**　单个 Layer 可调 FarColorDistance（默认 20000.0，控制远景颜色过渡距离）、Roughness、Specular 与 Tilling（平铺次数），并关联对应的 _D 颜色贴图与 _N 法线贴图。

![地形图层节点](../images/core-materials/11_landscape_layers.png)

![地形混合网络](../images/core-materials/12_landscape_graph.png)

![地形纹理库](../images/core-materials/13_landscape_textures.png)

![单层参数](../images/core-materials/14_landscape_parameters.png)

**贴图资源位置**　地形贴图统一存放于 `/Content/TongWorld/Materials/Landscape/Textures`，按草地、岩石、地表等类型分类存放，选用时沿用现有命名，不要另建目录。

### 7. 水材质

水面、容器内液体和出水口分别检查材质、蓝图组件与 Niagara 参数。

[03 - 容器液体与水面特效配置](../04-effects/03-liquid-and-water.md) · [04 - 水柱流体特效配置](../04-effects/04-water-stream.md)

**水面表现依赖三部分**　法线贴图驱动的波纹流动、按深度衰减的透明度与颜色过渡、以及与场景匹配的反射折射强度。改动其中任一项都会影响水体与岸边的衔接关系，调整时需整体观察。

### 8. 材质选型速查

| 材质球 | 适用对象 | 关键参数 | 注意事项 |
| --- | --- | --- | --- |
| `M_PBR` | 硬表面、纯色、带贴图物体 | UseDiffuseTexture、Specular、Roughness | 默认首选，实例化使用 |
| `M_Leaf` | 草木、叶片 | Sub.Color 0.6、Roughness 0.8、Wind | 依赖 Mask 裁切轮廓 |
| `M_Translucent` | 磨砂玻璃、灯罩、纱帘 | UseDiffuseTexture、Opacity | 叠层开销高，注意排序 |
| `M_Decal` | 污渍、裂纹、标识 | UseAlbedo、Opacity、Normal intensity | 贴近表面，避免穿插 |
| `M_Glass` | 玻璃、窗面、空物体 | 折射、反射、不透明度 | 空物体需调纯透明 |
| 地形材质 | 地表、山体 | Layer 01–09、FarColorDistance | 贴图放在 Landscape/Textures |
| 水材质 | 水面、水体 | 与 Niagara 联动 | 见水柱流体特效文档 |

## （三）预置通用材质实例

核心材质球之外，材质库已按类别预置了一批通用实例，覆盖场景中最常见的表面，能直接取用就不要新建。

### 1. 已预置分类

- 材质库已预置下列常用通用材质球，包括但不限于。
- 水泥 / Concrete
- 金属 / Metal
- 墙体 / Wall
- 大理石 / Marble
- 布料 / Fabric（支持视差效果，立体感更强）
- 植物 / Plants

![共用材质分类](../images/materials-and-textures/01_material_library_folders.png)

### 2. 目录与取用方式

原图按表面类型归类。TongSim 工程中纯色实例在 `Materials/Base/`，布料、金属等实例在 `Materials/Common/` 下。

## （四）使用规范与建议

### 1. 灯具照明

**改用光源组件**　灯具按项目灯光配置使用光源组件与 TTLamp 控制照明，避免仅靠材质自发光模拟光照。

### 2. 新材质优先用 M_PBR 扩展

**创建实例而非新母材质**　所需材质不在库中时，先用母材质 `M_PBR` 创建材质实例并在实例上调参，便于统一维护与批量替换。

**实例命名与归档**　共用实例按类别、对象和序号命名，如 `MI_Wood_Floor_01`。单件资产专用实例与模型名称对应，避免创建参数相同的副本。

### 3. 新增材质需评估通用性

**向技术美术确认**　确需新增材质或目录时，先由技术美术评估跨场景复用需求，通过后再入库。

**提交与说明**　通过评估的新材质随资产一并提交，并在提交说明中注明用途、使用范围与依赖贴图，方便后续复用与排查。

### 4. 测试贴图与临时资源

**_temp 后缀与临时目录**　仅用于测试的贴图统一加 _temp 后缀并归入临时文件夹，验证完成后及时清理或转为正式资源，不得留在正式目录中。

**清理节奏**　每个版本节点统一清理临时资源，长期未使用的临时贴图直接删除。确认复用的转为正式命名并移入正式目录。

### 5. 常见问题排查

| 现象 | 可能原因 | 处理方式 |
| --- | --- | --- |
| 材质整体发黑 | 贴图未挂载，或 UV 超出 0–1 范围 | 检查 Textures 区贴图与 Use UV Tiling 设置 |
| 材质发白、噪点明显 | Specular、Roughness 取值偏离常规 | 先还原默认值，再按实际表面微调 |
| 叶片显示为整块面片 | 缺少 Mask 贴图或未启用裁切 | 补齐 Mask 并检查裁切开关 |
| 贴花闪烁、边缘抖动 | 与目标表面穿插，或朝向错误 | 贴近表面并校正朝向 |
| 玻璃无反射、看不出厚度 | 反射、折射参数被关闭 | 恢复 `M_Glass` 默认参数 |
| 预置实例丢失或报错 | 目录被移动、重命名或删除 | 还原原路径，禁止改动现有结构 |

## 参考文档

- [04 - 材质贴图规范](./04-materials-and-textures.md)
- [03 - 容器液体与水面特效配置](../04-effects/03-liquid-and-water.md)
- [04 - 水柱流体特效配置](../04-effects/04-water-stream.md)

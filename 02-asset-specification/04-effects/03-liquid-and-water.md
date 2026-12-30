# 03 - 容器液体与水面特效配置

## （一）特效实现

**容器内液体特效通过 材质特效 + 圆柱体 Mesh 实现**　圆柱体网格挂接水体材质，模拟容器中液体的体积与水面效果。

### 1. 水体材质（MFAttr_Water）

焦散等参数主要用于河流和室外水面，杯中液体按实际表现调整。

![水体材质函数](../images/liquid-and-water/01_water_function.png)

水体核心材质函数为 `MFAttr_Water`，由多个材质表达式节点组合实现。

1. **WaterColor**　水体基础颜色参数（默认 0.0236 / 0.125 / 0.177），配合 Color transmission 实现颜色透射。
2. **Turbidity**　浑浊度参数（默认 1.0），基于穿越深度的散射计算，值越大水体越浑浊。
3. **`MF_Caustic`**　焦散效果，根据水深、底部位置与法线计算水下焦散投影。
4. **Fresnel**　菲涅尔控制水面反射（BaseReflectFraction 0.255、Exponent 5.0）。
5. **Objects underwater always darker**　水下物体整体压暗处理。

![波纹与法线节点](../images/liquid-and-water/02_wave_normals.png)

材质函数中另包含流动与扭曲逻辑。

1. **Distortion**　基于 Scene Depth 与 `MF_RealDepth` 计算屏幕空间扭曲，模拟水面对场景的折射。
2. **Flow direction and speed**　Flow Angle（0~359°）与 FlowSpeed（0.1）控制水体表面流动方向与速度。
3. **Normals**　`MF_Wave_3B_Normals` / `MF_Wind_Gusts_Normals` 叠加波与风扰动法线，经 `MF_NLerp` 混合。
4. **Normals Edge attenuation**　法线边缘衰减，避免侧视时法线异常。
5. **Clear sides from normals and distortion**　侧视视角下清理侧边法线与扭曲，保证容器侧壁液体表现正确。

### 2. 圆柱体 Mesh 与材质实例

**液体体积由圆柱体网格承载**　Static Mesh 使用 `SM_Water` / `SM_WaterBottle`，材质使用 `MI_Water` 材质实例，通过实例参数控制水色、波浪、流动与焦散等效果（详见开放接口部分）。

## （二）开放接口

容器液体特效对外提供材质参数、组件与事件三类接口，供资产蓝图接入与控制。

### 1. 材质参数接口（Layer Parameters）

![水体图层参数](../images/liquid-and-water/03_layer_parameters.png)

`MI_Water` 材质实例按 Layer Parameters 分组暴露可调参数，其中 WaterColor 为核心控制项。

1. **01 - Water**　MaxDepth（20.0）、Turbidity（1.0）、WaterColor——控制液体基础颜色。
2. **02 - Waves**　WaveSize（80.0）、WaveStrength（2.0）——水面波浪强度与尺度。
3. **03 - Flow**　FlowSpeed（0.005）、FlowDirection（0.0）——表面流动方向与速度。
4. **04 - Effects**　UseSphericalCaustics、CausticSize（20.0）、CausticIntensity（10.0）、WindGusts（1.0）、WindGustsSize（100.0）——焦散与风扰动效果。

### 2. 组件接口（BP_TW_InternalWaterComponent）

![容器水位蓝图逻辑](../images/liquid-and-water/04_water_component.png)

`BP_TW_InternalWaterComponent` 继承 Static Mesh Component，位于 `Content/TongWorld/Blueprints/Components/Effect/`，提供以下三个函数。

1. **Set Water Color**　设置液体颜色，写入动态材质实例（Dynamic Water Material）的 WaterColor 参数。
2. **Reset Water Color**　恢复为 Default Water Color 默认颜色。
3. **Set Water Percent**　设置水位百分比，通过 Base Water Scale 换算为圆柱 Mesh 的 Relative Scale 3D，实现液面升降。

### 3. 事件接口

组件在 Event Graph 中通过 Get Component by Class 获取 Food Energy 组件并绑定 On Residue Volume Changed 事件，容器内液体残量变化时，HandleResidueVolumeChanged 根据当前/最大残量计算比例，调用 Set Water Percent 驱动水位同步变化。

## （三）容器内液体蓝图配置

![杯内液体组件](../images/liquid-and-water/05_cup_liquid.png)

### 1. 配置方式

以 `BP_TW_WhiteCup` 为例，容器内液体通过挂接 `BP_TW_InternalWaterComponent` 配置。

1. **挂接组件**　在容器蓝图（如 `BP_TW_WhiteCup`）中添加 `BP_TW_InternalWaterComponent` 组件，位于 Base Component 之下。
2. **圆柱 Scale**　调整组件 Scale（示例 0.3, 0.3, 0.2）贴合容器内壁。
3. **网格与材质**　Static Mesh 指向 `SM_WaterBottle`（液体圆柱网格），Material Element 0 指向 `MI_Water` 材质实例。
4. **Default Water Color**　在 Details 面板配置默认液体颜色，作为 Reset Water Color 的恢复基准。

### 2. 注意事项

1. 分别调节 `MI_Water` 的 WaterColor 和组件的 Default Water Color。两者的颜色处理逻辑不同，在实际光照下对比注入和重置后的颜色。

> 榨汁机等按物品改变水色的资产，需在物品表配置 8 位 sRGB 颜色。原稿使用 `Item_FoodDrink.xls`，本机工程可查 `Content/Config/CSV/Item/Item_FoodDrink.csv`。

1. 圆柱体 Mesh 轴心必须为底部中心，缩放水位时才能从底部向上生长，否则液面会整体上下移动。
2. 圆柱体 Scale 需贴合容器内壁尺寸，避免液体溢出容器或悬空。
3. 水位变化由 Food Energy 残量事件（On Residue Volume Changed）驱动，请勿绕过组件逻辑直接缩放 Mesh，避免与实际残量不同步。
4. 尽量不要动材质函数 `MFAttr_Water` 内部节点及特效本身。需要调节时优先通过 `MI_Water` 材质实例的 Layer Parameters 调整。

## （四）水面场景制作

![场景水面布置](../images/liquid-and-water/06_water_scene.png)

在主地图中布置水面。TongSim 工程的水材质位于 `Content/TongWorld/Materials/Water/`。原稿中的 `MLPool_01` 对应本机示例 `MI_Pool_01`。

### 1. 资源构成

1. **`M_Water_Main`（Material）**　水面主材质，基于 `MFAttr_Water` 材质函数构建。
2. **`MFAttr_Water`（Material Function）**　水体属性材质函数（WaterColor、Turbidity、焦散、菲涅尔等逻辑）。
3. `MI_Pool_01` / `MI_Pool_02` / `MI_Pool_03`（Material Instance），池水材质实例，不同水池可选用不同实例。
4. **`SM_Water`（Static Mesh）**　水面网格体。
5. **`PM_PhysMat_Water`（Physical Material）**　水的物理材质。

### 2. 场景布置

在 Outliner 的 Water 文件夹下组织水面 Actor。

1. **水面 Actor**　`SM_Water`、Water、Water2 等 StaticMeshActor 使用 `SM_Water` 网格，Material Element 0 指向 `MI_Pool_01` 材质实例，摆放在池塘等水面位置。
2. **PostProcessWater**　PostProcessVolume，用于水下视角的色调与雾效处理。
3. **`BP_TW_CameraTriggerArea`**　相机触发区域，进入水面时触发相机状态切换。

### 3. 材质调整

水面颜色与效果通过 `MI_Pool_01` 材质实例的 Layer Parameters 调整（WaterColor 控制水色，与容器液体文档一致）。水面网格统一使用 `SM_Water`。

### 4. 水下效果

水下效果由 PostProcessWater（PostProcessVolume）整体实现，水面材质（`SM_Water` / `M_Water_Main`）只渲染水面表面一层，不包含水下体积效果。相机进入水面后（`BP_TW_CameraTriggerArea` 触发），画面由后处理体积接管，通过「色调压暗 + 雾效 + 镜头效果 + 锐化」叠加出水下观感。

1. **色调与压暗（Color Grading）**　Saturation / Contrast / Gamma / Gain / Offset、Midtones / Highlights 将画面整体压暗并偏向蓝绿，是「越往下越暗」色调层面的主要来源。
2. **雾效**　深度 / 距离雾使深处更浓，进一步加深纵深感。
3. **镜头效果（Lens）**　Chromatic Aberration（色差，Intensity 5.0）、Vignette（暗角，Intensity 1.0）、Depth of Field（景深，Focal Distance 15.0）、Bloom（Intensity 0.0，关闭以模拟水下弱光）。
4. **Ambient Occlusion（AO）**　Intensity 1.0 / Radius 500，加深接触阴影。
5. **锐化（`M_Unsharp`）**　挂载在 Post Process Materials 上的后处理材质，补偿雾化导致的画面发糊。只提升清晰度，不改变颜色深浅。

![水下后处理材质](../images/liquid-and-water/07_underwater_filter.png)

`M_Unsharp` 材质说明（上图）。

1. **材质属性**　Material Domain 设为 Post Process（后处理），Blend Mode 为 Opaque，Shading Model 为 Default Lit。
2. **锐化原理**　基于 USM 算法——对 SceneTexture:PostProcessInput0（场景输入画面）进行邻域采样，常量 0.001 / 0 / -0.001 经 Append 组合成 UV 偏移，Add 叠加到 TexCoord[0] 得到偏移采样坐标。多个邻域采样结果 Add 求和后经 Divide（除以 4.0）取平均作为模糊画面，Subtract 计算中心采样与模糊画面的差值提取高频细节，Multiply 控制锐化强度，最终与原始画面 Add 叠加输出。
3. **色度控制**　Desaturation（Fraction）对锐化分量做去饱和处理，控制锐化叠加时的色度贡献，避免低饱和水下画面锐化后产生色边。仅作用于锐化分量，不改变整体色调明暗。

**后处理挂载**

1. 将 `M_Unsharp` 添加到 PostProcessWater（PostProcessVolume）的 Post Process Materials 数组，或接入进入水面时切换的相机后处理链。
2. **与 `BP_TW_CameraTriggerArea` 相机触发区域配合**　进入水面时启用水下后处理（色调、雾效与锐化），离开时自动恢复，避免岸上画面被错误叠加。

## 参考文档

- [05 - 核心材质球使用规范与配置说明](../01-asset-standards/05-core-materials.md)
- [03 - 容器类可交互资产配置](../02-interaction/03-containers.md)
- [04 - 水柱流体特效配置](./04-water-stream.md)

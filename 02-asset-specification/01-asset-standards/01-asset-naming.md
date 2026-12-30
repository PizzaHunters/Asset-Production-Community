# 01 - 资产命名规范

## （一）命名总则

1. 所有 UE 资产必须带资源类型前缀，大小写按对照表执行。
2. 名称简短，能看出是什么物体、哪个部件。同一项目内，同类资源保持统一写法。
3. 名称只使用英文字母、数字和下划线。各字段之间用一个下划线分隔。

### 名称唯一性

1. TongSIM 项目内，所有新增资产名称必须唯一，重点检查蓝图（`BP_`）和静态网格体（`SM_`）。新资产不得与已有资产或同批新增资产重名。
2. 按完整资源名查重，包含前缀和后缀，不含目录和文件扩展名，不区分大小写。`BP_Chair_01` 与 `SM_Chair_01` 可成套使用。已有 `SM_Chair_01` 时，在其他目录新增 `SM_Chair_01` 或 `sm_chair_01` 均属重名。
3. 历史重名保留，已有名称仍视为占用。直接引用已有资源属于复用，复制后另存为新资产须重新查重。
4. 重名时仅修改新增资产的名称，补充部件、变体或未占用的编号，复查通过后再创建或导入。

### 命名格式

`<AssetTypePrefix><AssetName>[_Descriptor][_Variant]`

`资产类型_资产名称[_用途或特征][_变体]`

尖括号内填写实际内容，方括号内的字段可省略。命名时不保留括号。前缀自带一个下划线，例如 `SM_` 加 `Chair` 写成 `SM_Chair`。

| 字段 | 填写方式 | 示例 |
| --- | --- | --- |
| AssetTypePrefix | 按资源类型选取前缀 | `SM_`、`BP_`、`MI_` |
| AssetName | 用简短的英文名称表示物体 | `Chair`、`Couplet` |
| Descriptor | 按需补充部件、用途或特征 | `Lid`、`RedFu` |
| Variant | 区分同一资产的不同版本，优先使用颜色、材质、季节等特征 | `Red`、`Wood`、`Winter` |

无法用名称区分变体时，从 `01` 开始按两位数字递增，如 `01`、`02`、`03`，尽量不用三位数。

### 命名示例

| 资产 | 名称 |
| --- | --- |
| 角色 Bob 的复古衣服 | `SM_Cloth_Retro_Bob` |
| 红色福字对联蓝图 | `BP_Couplet_RedFu_01` |
| 洗衣机机盖 | `SM_WashingMachine_Lid` |
| 洗衣机滚筒 | `SM_WashingMachine_Drum` |

## （二）资源类型前缀与后缀

表内前缀已包含末尾的下划线。贴图按用途在名称末尾添加后缀。

### 1. 通用类型（Most Common）

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Level / Map | `SDBP_Map_` | 地图统一存放在 `Maps` 目录下 |
| Blueprint | `BP_` | 蓝图 |
| Material | `M_` | 项目默认使用一个母材质 |
| Material Instance | `MI_` | 材质实例        |      |                                          |
| Static Mesh | `SM_` | 静态网格体 |
| Skeletal Mesh | `SK_` | 骨骼网格体 |
| Level Sequence | `LS_` | 关卡序列 |
| Texture | `T_` | 后缀见第 5 项纹理对照表 |

### 2. 动作（Animations）

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Aim Offset | `AO_` | 瞄准偏移 |
| Aim Offset 1D | `AO_` | 一维瞄准偏移 |
| Animation Blueprint | `ABP_` | 动画蓝图 |
| Animation Composite | `AC_` | 动画合成 |
| Animation Montage | `AM_` | 动画蒙太奇 |
| Animation Sequence | `A_` 或 `AS_` | 动画序列，同一项目内统一写法 |
| Blend Space | `BS_` | 混合空间 |
| Blend Space 1D | `BS_` | 一维混合空间 |
| Level Sequence | `LS_` | 关卡序列 |
| IK Rig | `Rig_` | IK 绑定 |
| Skeletal Mesh | `SK_` | 骨骼网格体 |
| Skeleton | `SKEL_` | 骨架 |
| IK Retarget | `RTG_` | IK 重定向 |

### 3. 蓝图（Blueprints）

| 资源类型 | 前缀 | 示例 |
| --- | --- | --- |
| Blueprint | `BP_` | `BP_Couplet_RedFu_01` |

### 4. 材质（Materials）

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Material | `M_` | 材质 |
| Material Function | `MF_` | 材质函数 |
| Material Instance | `MI_` | 材质实例 |
| Material Parameter Collection | `MPC_` | 材质参数集合 |
| Subsurface Profile | `SSP_` | 次表面散射配置 |
| Physical Material | `PM_` | 物理材质 |

### 5. 纹理（Textures）

| 资源类型 | 前缀 | 后缀 | 说明 |
| --- | --- | --- | --- |
| Texture | `T_` | 按用途选取 | 通用纹理 |
| Diffuse / Albedo / BaseColor | `T_` | `_D` | 基础颜色 |
| Normal | `T_` | `_N` | 法线 |
| Roughness | `T_` | `_R` | 粗糙度 |
| Metallic | `T_` | `_M` | 金属度 |
| Alpha / Opacity | `T_` | `_A` | 独立透明度贴图 |
| Ambient Occlusion | `T_` | `_AO` | 环境光遮蔽 |
| Bump | `T_` | `_B` | 凹凸 |
| Emissive | `T_` | `_E` | 自发光 |
| Mask | `T_` | `_Mask` | 遮罩 |
| Specular | `T_` | `_S` | 高光 |
| ORM | `T_` | `_ORM` | 按 RGB 顺序合并环境光遮蔽、粗糙度、金属度 |
| Texture Cube | `TC_` | — | 立方体贴图 |
| Render Target | `RT_` | — | 渲染目标 |
| Cube Render Target | `RTC_` | — | 立方体渲染目标 |

**纹理合并**

1. `_ORM` 的 R 通道存环境光遮蔽（AO），G 通道存粗糙度（Roughness），B 通道存金属度（Metallic）。
2. 基础色贴图带透明信息时，可保留 `_D`，也可写成 `_DA`。同一项目内统一写法。
3. 非必要不合并 RGBA 四个通道。需要在基础色贴图中保存蒙版时，使用 Alpha 通道。

### 6. 杂项（Miscellaneous）

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Camera Anim | `CA_` | 摄像机动画 |
| Data Asset | 按具体资源类型选取 | 原表中的 `*_` 是占位写法，实际名称不含星号 |
| Data Table | `DT_` | 数据表 |

### 7. 物理（Physics）

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Physical Asset | `PHYS_` | 物理资产，物理材质用 `PM_` |

### 8. UI

| 资源类型 | 前缀 | 说明 |
| --- | --- | --- |
| Widget Blueprint | `WBP_` | 控件蓝图 |

## （三）成套资产命名示例

以通院矿泉水为例，瓶身和瓶盖分开命名。下表示例中，两者共用一套贴图。

| 资源 | 名称 |
| --- | --- |
| 瓶身 | `SM_TongWater_Body` |
| 瓶盖 | `SM_TongWater_Cap` |
| 材质实例 | `MI_TongWater` |
| 基础色 | `T_TongWater_D` |
| 法线 | `T_TongWater_N` |
| ORM | `T_TongWater_ORM` |
| 独立遮罩 | `T_TongWater_Mask` |
| 交互蓝图 | `BP_TongWater` |

## （四）命名自检

- [ ] 新增资产已核对项目已有名称和同批交付清单，重点检查 `BP_`、`SM_`。
- [ ] 前缀与 UE 资源类型一致，未自造或混用前缀。
- [ ] 名称仅含 `A-Z`、`a-z`、`0-9` 和 `_`，不含中文、全角字符、空格、反斜杠或 `# ! @ $ %` 等特殊符号。
- [ ] 避免使用项目列出的特殊单词，如 `Windows`。
- [ ] 同一资产的模型、材质实例和贴图能通过资产名称对应，贴图后缀与实际用途一致。
- [ ] 变体名称可区分，使用编号时从 `01` 开始。

## 参考文档

- [Epic · Recommended Asset Naming Conventions in Unreal Engine Projects（UE 5.8）](https://dev.epicgames.com/documentation/unreal-engine/recommended-asset-naming-conventions-in-unreal-engine-projects?application_version=5.8)

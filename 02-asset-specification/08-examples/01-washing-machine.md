# 01 - 米家洗衣机资产制作配置说明

## （一）项目需求与内容拆解

以「米家洗衣机」为例，从项目需求出发拆解资产制作内容，形成可执行的任务清单。

### 1. 项目背景与目标

项目需求为复原米家洗衣机，用于「仿真模拟机器人使用小米洗衣机」的交互场景。资产需按 1:1 比例还原外观，并满足机器人在场景中的开盖、操作面板等交互行为。

### 2. 功能拆解

**开关盖子**　机盖可开合，开盖后露出内部滚筒与内腔，为机器人取放衣物提供空间。

**滚筒转动**　滚筒需要在清洗、甩干等状态下转动，转速与时长由蓝图控制。

**HUD 操控界面**　洗衣机顶部操控面板可点击，点击后切换对应功能状态并给出反馈。

### 3. 素材需求拆解

**模型部分**　1:1 复刻小米洗衣机外观，需制作洗衣机机身、内部空腔、滚筒内芯（无细致仿真需求，只需是一个滚筒即可）、洗衣机机盖、HUD 操控界面。

**声音素材**　按钮、开盖、关盖、进水、清洗、甩干共 6 类动作音效，另有结束提示音。

### 4. 参考图整理

推荐使用 PureRef、Figma 等软件快速搜集与拼版参考图，按整机外观、机盖细节、内腔结构、HUD 面板分类整理，制作过程中随时对照。

![整机参考图](../images/washing-machine/01_reference_board.png)

### 5. 制作策略与分批计划

整体按「静态资产制作 → 导入 UE → 蓝图配置」三个阶段推进。静态资产内部再按机身 → 内腔与滚筒 → 机盖 → HUD 面板分批制作，每批完成即按模型标准自检，避免集中返工。

## （二）静态资产制作

制作前核对[资产命名规范](../01-asset-standards/01-asset-naming.md)、[内容目录结构](../01-asset-standards/02-content-directory-structure.md)、[静态网格体规范](../01-asset-standards/03-static-mesh.md)、[材质贴图规范](../01-asset-standards/04-materials-and-textures.md)、[核心材质球使用规范与配置说明](../01-asset-standards/05-core-materials.md)。

### 1. 制作前准备

**效果图与比例参考**　先用手绘或 AI 生成机身、桶盖的三视图，按实物尺寸确认体块和比例。

![机身三视图](../images/washing-machine/02_body_views.png)

![机盖三视图](../images/washing-machine/03_lid_views.png)

**手工建模**　制作高低模、展开 UV、制作材质、烘焙贴图并导出。

**AI 辅助制作**　可用 Tripo、GPT、Meshy 等平台生成基础模型，再人工修整布线、UV 与材质。以 Tripo 为例，下方为平台生成与修整过程示意。

![生成模型布线](../images/washing-machine/04_mesh_wireframe.png)

![模型外形预览](../images/washing-machine/05_mesh_preview.png)

![检查 UV](../images/washing-machine/06_uv_layout.png)

![修整后检查](../images/washing-machine/07_mesh_cleanup.png)

**网上素材**　直接下载现成资产时，需保证合理布线、UV 完整并包含 PBR 贴图，格式尽量以 FBX、OBJ 为主。部分 Fab 资产已适配 UV，可直接使用。

### 2. 导出 & 交付包清单规范

**模型产出**　采用 FBX 或 OBJ 交付。机身、滚筒和机盖分别命名为 `SM_WashingMachine_SH_Body`、`SM_WashingMachine_SH_Drum` 和 `SM_WashingMachine_SH_Lid`。

机身材质实例使用 `MI_WashingMachine_SH_Body`。旧截图中的 WaterMachine 为早期写法，正文采用工程中 WashingMachine 的拼写。

**贴图产出**　以机身标准三贴图交付为例。

| 贴图类型 | 命名 | 用途 |
| --- | --- | --- |
| Diffuse（BaseColor） | `T_WashingMachine_SH_Body_D` | 基础颜色 |
| Normal | `T_WashingMachine_SH_Body_N` | 法线细节 |
| ORM | `T_WashingMachine_SH_Body_ORM` | 遮蔽 / 粗糙度 / 金属度 |

**贴图规则**　纯色件可复用通用实例，保留 UV。项目现有样例目录中只有机身基础色和法线两张专用贴图，表中的 ORM 是三贴图交付示例。

![导出文件示例](../images/washing-machine/08_export_files.png)

**提交模型资产**　按项目分类整理源模型和贴图，逐项核对交付清单。

### 3. 模型标准检查

**模型标准必须检查**　以下各项在提交前逐条核对，任一项不通过都需返修后再提交。

**模型质量**

- 全部面法线朝外。内壁法线朝空腔内侧
- **单面模型检查**　无黑面、反转面。Blender/Max 导出前统一法线
- **透明件（玻璃搁板、屏幕玻璃）**　双面材质，或者双面法线
- **导出前**　孤立顶点、重叠面、零面积三角面全部清理

**朝向**　保持朝向为 UE 中 Y 轴的正方向（不同软件可能不一致，导出前确认）。

**比例与旋转**

- 保持真实比例和旋转方向，不要在 UE 中进行缩放。
- **单位**　厘米 / 毫米，UE 单位厘米
- **验收**　导入 UE 后用测量工具校验长宽高，误差≤2mm。

**UV**

- 检查 UV0 利用率，最低 70%，推荐 ≥ 80%。共用贴图的部件合并计算。
- 同类部件（抽屉、搁板）可复用 UV（实例贴图，节省显存）
- **拉伸控制**　无严重拉伸，接缝放在隐蔽位置（背面、底部、门缝）
- 壳体内壁、背板、底部低关注度区域，UV 占比压缩，优先给正面、屏幕、门正面

**命名**　检查贴图与模型命名是否符合规范。

**轴心**　检查轴心，默认为底部中心。铰链结构则放在其转动轴。

**面数**　案例原稿给出一般资产 500–3,000 面、简单硬表面部件控制在三位数以内的参考值。实际按任务预算和第 03 篇的分级建议执行，注明单件与整机的三角面数。

![机身变换](../images/washing-machine/10_body_transform.png)

![机盖转轴](../images/washing-machine/11_lid_pivot.png)

## （三）静态资产导入 UE

静态资产制作完成后，按项目规范导入 UE，完成材质、贴图与碰撞配置。

### 1. 导入与目录规范

**导入位置**　根据不同项目导入对应内容目录下，放入对应的内容浏览器文件夹，便于统一管理与复用。

**材质球选择**　选取通用材质球创建材质实例，不同项目不要混用。

| 项目 | 通用材质球路径 |
| --- | --- |
| TongWorld（TW） | `/Game/TongWorld/Materials/M_PBR.M_PBR` |
| TongAI | `/Game/Materials/M_PBR.M_PBR` |

**共用实例位置**

- TW 项目为 `/Game/TongWorld/Materials/Common`
- 其他项目为 `/Game/Materials/Common`

**关联贴图**　机身使用专用实例和对应贴图，检查材质槽与模型的对应关系。

**复用通用实例**　滚筒（Drum）复用通用金属材质，机盖（Lid）复用纯白色材质，无需为每个部件新建实例。

![导入的网格与材质](../images/washing-machine/12_imported_assets.png)

### 2. 碰撞体制作

**常规资产**　大部分资产添加一个 Box 碰撞体即可，保证包裹完整、无多余突出。

**容器类资产**　洗衣机这类容器必须用碰撞体把内部空腔隔出来，避免角色或物体穿模进入机身内部。碰撞体应贴合外轮廓，内腔单独留出可放置空间。

![机身碰撞](../images/washing-machine/13_body_collision.png)

![机盖碰撞](../images/washing-machine/14_lid_collision.png)

![滚筒空腔碰撞](../images/washing-machine/15_drum_collision.png)

### 3. 导入后检查清单

**基础标准复核**

**再次确认**　朝向 UE 中 Y 轴正方向。保持真实比例与旋转方向，不在 UE 中缩放。UV0 利用率 ≥ 70%，推荐 ≥ 80%。贴图与模型命名规范。轴心位置正确（默认底部中心，铰链在转动轴）。面数符合要求。

**目录与材质**　确认资产放在对应内容浏览器目录下，不要新增材质球。

**命名一致性**　保持材质、贴图、模型命名一致。

**碰撞检查**　检查碰撞体包裹是否完整、容器内外腔是否正确隔断。

### 4. 资产性能建议

**LOD 与面数控制**　主要资产按需制作 LOD，远景自动切换低模。重复出现的小型资产尽量共用同一套低面数模型。

**贴图尺寸**　核心近景资产贴图不超过 2048，远景或小型资产控制在 512–1024。同类资产复用同一张贴图集，减少显存占用。

**碰撞简化**　非交互装饰物使用简化碰撞体。容器类资产只保留必要的隔断碰撞，避免复杂碰撞带来的性能开销。

完成以上检查后，静态资产即可交付。大部分不可交互资产到此结束。

## （四）蓝图配置（可交互资产）

部分可交互资产还需进一步配置，下面仍以洗衣机为例展开。本阶段把静态资产变成可交互对象，机盖开合、滚筒转动、面板点击与音效反馈。

[01 - 静态网格体转蓝图配置说明](../02-interaction/01-mesh-to-blueprint.md)

### 1. 交互功能拆解

**机盖开关**　机盖绕铰链轴旋转。打开后可放入或取出物体。

**滚筒转动**　按清洗、甩干等状态驱动滚筒旋转，转速、方向与持续时间可配置。

**HUD 界面点击**　面板按钮响应点击，切换工作状态，并联动滚筒、音效与界面反馈。

**声音反馈**　按钮、打开盖、关闭盖、进水、清洗、甩干、结束提示音效与对应动作同步触发。

### 2. 蓝图制作

**组件拼接**

**在资产蓝图（如 `BP_WashingMachine_SH`）中组织**　机身、滚筒、机盖 的 Static Mesh 组件。其中机盖需要用 `GrpcSwitchMesh` 组件，详情参考铰链类资产配置。

[02 - 铰链类可交互资产配置](../02-interaction/02-hinges-and-drawers.md)

![机身与机盖蓝图拼装](../images/washing-machine/16_blueprint_parts.png)

**添加容器**　将 `GrpcContainer` 挂在滚筒下，检查范围是否贴合内腔，避开筒壁与机盖。

![滚筒容器范围](../images/washing-machine/17_drum_container.png)

[03 - 容器类可交互资产配置](../02-interaction/03-containers.md)

**添加 HUD 操控界面**　控件逻辑需与开发和策划确认。下面以一张面板图示范布局。

- 新建 Widget Blueprint，依次添加 Canvas Panel、Border 和 Image。设置图像尺寸，将锚点和对齐方式调到中心。

![新建控件蓝图](../images/washing-machine/18_widget_menu.png)

![面板控件布局](../images/washing-machine/19_widget_layout.png)

- 在洗衣机蓝图中添加 Widget 组件，指定刚创建的控件类，调整尺寸和位置。

![面板位置与大小](../images/washing-machine/20_panel_placement.png)

**完整蓝图**

![完整蓝图组件层级](../images/washing-machine/21_blueprint_overview.png)

### 3. 配置注意事项

**轴心与旋转**　机盖旋转依赖正确的轴心（转动轴），蓝图内不要用缩放补偿角度。

**交互点与碰撞**　交互点需避开碰撞体，内腔碰撞不能阻挡放置点。

**命名与复用**　蓝图、组件、变量命名保持统一。同类资产复用同一套逻辑时使用父类蓝图或组件。

## （五）联调自检

- [ ] 开盖后能取放测试物，合盖过程中无穿插。
- [ ] 面板状态、滚筒启停和对应音效同步。
- [ ] 清洗、甩干、停止后，滚筒和循环音效均按状态切换。

## 参考文档

- [03 - 静态网格体规范](../01-asset-standards/03-static-mesh.md)
- [04 - 材质贴图规范](../01-asset-standards/04-materials-and-textures.md)
- [01 - 静态网格体转蓝图配置说明](../02-interaction/01-mesh-to-blueprint.md)
- [02 - 铰链类可交互资产配置](../02-interaction/02-hinges-and-drawers.md)
- [03 - 容器类可交互资产配置](../02-interaction/03-containers.md)
- [03 - 物体音效配置](../05-audio/03-object-audio.md)
- [01 - 资产验收索引](../09-acceptance/01-review-checklist.md)

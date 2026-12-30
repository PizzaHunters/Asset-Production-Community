# 01 - 静态网格体转蓝图配置说明

## （一）适用范围

需要点击、抓取、开关、切换状态或由程序驱动的物体，转换为项目蓝图后挂载组件，配置属性与交互事件。

仅作为环境装饰、不参与任何交互的资产可保留静态网格体，无需转换。

## （二）核心概念

### 1. BaseObject

TongSim 定义的抽象 Actor 类别，即 `BaseObject`。所有资产蓝图都以它为父类。

**挂载内容**　`BaseObject` 上挂载了平台所用到的数据、组件以及各种接口，蓝图继承后即可直接使用这些能力。

### 2. BaseComponents 组件

`BaseComponents` 是承载静态网格体的组件容器，模型必须挂载到该组件下才能被平台识别与显示。

**层级要求**　组件层级中上层的 `BaseComponents` 不能为空，必须包含实际网格体，否则资产无法正常加载。

## （三）配置步骤

整个转换过程分为新建蓝图、挂载网格体、保存验证三步。

### 1. 新建蓝图类

**创建前查重**　按[资产命名规范](../01-asset-standards/01-asset-naming.md)分别核对拟新增的 `BP_` 和 `SM_` 名称。直接挂载已有网格体时保留原名。

**创建入口**　在内容浏览器任意空白处右键，选择新建蓝图类（Blueprint Class）。

**选择父类**　父类选择 `BaseObject`，确保继承平台定义的抽象 Actor 及数据、组件与接口能力。

![选择 BaseObject 作为父类](../images/mesh-to-blueprint/01_select_base_object.png)

![新建的蓝图编辑器](../images/mesh-to-blueprint/02_blueprint_editor.png)

### 2. 挂载静态网格体

**拖入组件**　将制作好的静态网格体（mesh）拖入蓝图的 `BaseComponents` 组件，作为其子项挂载。

确认 Mesh 挂在 `BaseComponents` 之下，避免误挂到根节点或其他组件下，保证平台能正确读取。

默认变换下，模型相对位置归零，缩放保持 `1, 1, 1`。

![挂载网格并检查变换](../images/mesh-to-blueprint/03_attach_mesh.png)

### 3. 保存与验证

**保存资产**　保存蓝图即完成基础配置。建议保存在与静态网格体相同的内容目录下，便于查找与复用。

**验证方式**　将蓝图拖入场景，确认模型正常显示、组件完整，并能被平台识别、响应交互调用。

## （四）规范与注意事项

### 1. 命名规范

**资产名称对应**　模型与蓝图的资产名和编号一致，类型前缀各自保留。例如 `SM_Chair_01` 对应 `BP_Chair_01`。

### 2. 常见问题排查

**资产无法被识别**　依次检查父类、`BaseComponents` 层级以及蓝图和网格体的资产名与编号。

**模型不显示**　检查 mesh 是否挂在 `BaseComponents` 之下，以及组件是否被隐藏、缩放是否异常。

### 3. 检查清单

- [ ] 蓝图与模型的资产名、编号一致，前缀分别为 `BP_` 和 `SM_`。
- [ ] 父类为 `BaseObject`
- [ ] `BaseComponents` 组件非空且已挂载 mesh
- [ ] 资产保存在对应内容目录
- [ ] 场景中拖入验证通过

## 参考文档

- [01 - 资产命名规范](../01-asset-standards/01-asset-naming.md)
- [02 - 内容目录结构](../01-asset-standards/02-content-directory-structure.md)
- [03 - 静态网格体规范](../01-asset-standards/03-static-mesh.md)
- [02 - 铰链类可交互资产配置](./02-hinges-and-drawers.md)

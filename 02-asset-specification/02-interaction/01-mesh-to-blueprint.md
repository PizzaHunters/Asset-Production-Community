# 01 - 静态网格体转蓝图配置说明

## （一）适用范围

需要点击、抓取、开关、切换状态或由程序驱动的物体，转换为项目蓝图后挂载组件，配置属性与交互事件。

仅作为环境装饰、不参与任何交互的资产可保留静态网格体，无需转换。

## （二）核心概念

### 1. BaseObject

所有新增可交互蓝图必须直接或间接继承 TongSIM 的抽象类 `BaseObject`（`/Script/GrpcComponents.BaseObject`）。历史资产不追溯整改。

**挂载内容**　`BaseObject` 上挂载了平台所用到的数据、组件以及各种接口，蓝图继承后即可直接使用这些能力。

### 2. BaseComponents 组件

`BaseComponents` 是承载静态网格体的组件容器，模型必须挂载到该组件下才能被平台识别与显示。

**层级要求**　组件层级中上层的 `BaseComponents` 不能为空，必须包含实际网格体，否则资产无法正常加载。

## （三）配置步骤

整个转换过程分为新建蓝图、挂载网格体、保存验证三步。

### 1. 新建蓝图类

**创建前查重**　按[资产命名规范](../01-asset-standards/01-asset-naming.md)分别核对拟新增的 `BP_` 和 `SM_` 名称。直接挂载已有网格体时保留原名。

**创建入口**　在内容浏览器任意空白处右键，选择新建蓝图类（Blueprint Class）。

**选择父类**　选择 `BaseObject` 或其派生类。在 UE 中核对目标蓝图的实际继承链。

![选择 BaseObject 作为父类](../images/mesh-to-blueprint/01_select_base_object.png)

![新建的蓝图编辑器](../images/mesh-to-blueprint/02_blueprint_editor.png)

### 2. 挂载静态网格体

**拖入组件**　将制作好的静态网格体（mesh）拖入蓝图的 `BaseComponents` 组件，作为其子项挂载。

确认 Mesh 挂在 `BaseComponents` 之下，避免误挂到根节点或其他组件下，保证平台能正确读取。

默认变换下，模型相对位置归零，缩放保持 `1, 1, 1`。

![挂载网格并检查变换](../images/mesh-to-blueprint/03_attach_mesh.png)

### 3. 保存与验证

**保存资产**　按[内容目录结构](../01-asset-standards/02-content-directory-structure.md)将场景物体交互蓝图保存到 `Content/TongWorld/Blueprints/Object/` 下。

**验证方式**　将蓝图拖入场景，确认模型正常显示、组件完整，并能被平台识别、响应交互调用。

## （四）交互资产交付

每个新增可交互蓝图随附一张 `<蓝图名>.png` 和一个 `<蓝图名>.json`。两份文件单独交付，不覆盖工程中的原图或已有资产。

### 1. 缩略图

**命名**　缩略图文件名与 BP 资产名完全一致，保留 `BP_` 前缀、大小写、下划线和编号，仅添加 `.png` 扩展名。例如 `BP_Chair_01` 对应 `BP_Chair_01.png`。

**画面**　按目标 BP 的实际装配状态渲染。正面朝向镜头，主体完整居中，标识清晰。用柔光表现材质和轮廓，透明材质保留反射、折射和透光效果。

**导出**　与定稿渲染图保持相同的模型、材质、灯光、机位和构图，仅隐藏背景与地面。导出 **512 × 512 像素**的透明 PNG，保留 Alpha 通道。不得带有灰底、棋盘格、底板或编辑器界面。

### 2. JSON 标注信息文件

顶层键为蓝图名，`Path` 填实际蓝图对象路径。批量汇总时，每个蓝图对应一个顶层键。资产信息与交互验收记录分开保存。

以下以 `BP_Chair_01` 为例。

```json
{
  "BP_Chair_01": {
    "Path": "/Game/TongWorld/Blueprints/Object/BP_Chair_01.BP_Chair_01",
    "Type": "chair",
    "Owl": "chair",
    "Color": "Unknow",
    "Shape": "Unknow",
    "FoodCategory": "None",
    "HungryValue": "0.0",
    "ThirstyValue": "0.0",
    "SleepyValue": "0.0",
    "BoredomValue": "0.0",
    "AssetValue": "0.0"
  }
}
```

11 个字段的值均为字符串。`Type` 和 `Owl` 按各自的业务定义填写。颜色、形状未知时填 `"Unknow"`，无食品分类时填 `"None"`，数值为零时填 `"0.0"`。

## （五）规范与注意事项

### 1. 命名规范

**资产名称对应**　模型与蓝图的资产名和编号一致，类型前缀各自保留。例如 `SM_Chair_01` 对应 `BP_Chair_01`。

### 2. 常见问题排查

**资产无法被识别**　依次检查父类、`BaseComponents` 层级以及蓝图和网格体的资产名与编号。

**模型不显示**　检查 mesh 是否挂在 `BaseComponents` 之下，以及组件是否被隐藏、缩放是否异常。

### 3. 检查清单

- [ ] 蓝图与模型的资产名、编号一致，前缀分别为 `BP_` 和 `SM_`。
- [ ] 蓝图直接或间接继承 `BaseObject`
- [ ] `BaseComponents` 组件非空且已挂载 mesh
- [ ] 资产保存在对应内容目录
- [ ] 场景中拖入验证通过
- [ ] 缩略图文件名与 BP 名称一致，PNG 为 512 × 512 像素，主体完整、背景透明，无底板和界面元素
- [ ] 同名 JSON 的顶层键、对象路径与蓝图一致，11 个字段齐全，值均为字符串

## 参考文档

- [01 - 资产命名规范](../01-asset-standards/01-asset-naming.md)
- [02 - 内容目录结构](../01-asset-standards/02-content-directory-structure.md)
- [03 - 静态网格体规范](../01-asset-standards/03-static-mesh.md)
- [02 - 铰链类可交互资产配置](./02-hinges-and-drawers.md)

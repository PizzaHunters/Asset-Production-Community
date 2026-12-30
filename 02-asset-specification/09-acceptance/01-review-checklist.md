# 01 - 资产验收索引

按交付内容选择检查项。历史资产不追溯整改，复用时核对是否满足本次需求。单项标准和操作图示见对应文档，任务单有明确要求时一并核对。

## （一）基础资产

| 检查对象 | 核对重点 | 详细规范 |
| --- | --- | --- |
| 资源命名 | 前缀、资产名、部件、变体与贴图后缀。新增名称与全项目及同批资产查重，重点检查 `BP_`、`SM_` | [资产命名规范](../01-asset-standards/01-asset-naming.md) |
| 目录与依赖 | 共用和专用资源归属、测试引用 | [内容目录结构](../01-asset-standards/02-content-directory-structure.md) |
| 静态网格体 | 面数、朝向、比例、轴心、法线、UV、碰撞。各贴图组 UV0 利用率最低 70%，推荐 ≥ 80% | [静态网格体规范](../01-asset-standards/03-static-mesh.md) |
| 材质与贴图 | 母材质、实例、ORM 通道、压缩和实际尺寸 | [材质贴图规范](../01-asset-standards/04-materials-and-textures.md) · [核心材质球使用规范与配置说明](../01-asset-standards/05-core-materials.md) |

## （二）按功能复查

| 交付内容 | 验证动作 | 详细配置 |
| --- | --- | --- |
| 交互资产 | 核对新增蓝图是否直接或间接继承 `BaseObject`。拖入关卡，验证组件、初始状态、开合行程和取放 | [静态网格体转蓝图配置说明](../02-interaction/01-mesh-to-blueprint.md) · [铰链类可交互资产配置](../02-interaction/02-hinges-and-drawers.md) · [容器类可交互资产配置](../02-interaction/03-containers.md) |
| 交互资产交付文件 | 逐个核对 PNG 缩略图和 JSON 标注信息文件，去掉扩展名后必须与 BP 资产名完全一致。缩略图为 512 × 512 像素，与定稿渲染图的材质、光照、机位和构图一致，主体完整、背景透明。JSON 顶层键和对象路径与蓝图一致，11 个字段均为字符串 | [交互资产交付](../02-interaction/01-mesh-to-blueprint.md) |
| 场景 | 复查门口、坡道、区域边界和场景标识 | [导航配置](../03-miscellaneous/01-navigation.md) · [建筑与房间盒子配置](../03-miscellaneous/03-room-and-zone-boxes.md) · [场景问题排查](../07-troubleshooting/01-scene-troubleshooting.md) |
| 农场 | 核对生长阶段、生成点、采收与再次挂果 | [果树与作物配置](../03-miscellaneous/02-crops.md) |
| 生物特效 | 复查种类、数量、范围和样条线路径 | [昆虫特效配置](../04-effects/01-insects.md) · [鸟群特效配置](../04-effects/02-birds.md) |
| 水体 | 复查液位、颜色、出水位置及启停 | [容器液体与水面特效配置](../04-effects/03-liquid-and-water.md) · [水柱流体特效配置](../04-effects/04-water-stream.md) |
| 音效 | 进出衰减区、切换地面、触发并停止动作 | [环境音效配置](../05-audio/01-ambient-audio.md) · [角色脚步音效配置](../05-audio/02-footsteps.md) · [物体音效配置](../05-audio/03-object-audio.md) |

## （三）验收记录示例

| 资产或关卡 | 版本 | 检查结果 | 问题与复现步骤 | 复验结果 |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

完整案例见 [米家洗衣机资产制作配置说明](../08-examples/01-washing-machine.md)。

## 参考文档

- [02 - 三维资产展示与标注平台](../10-references/02-asset-platform.md)

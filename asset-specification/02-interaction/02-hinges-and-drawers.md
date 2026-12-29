# 02 - 铰链类可交互资产配置

## （一）概述

带门、盖子、抽屉等可动部件的资产，需要先拆分模型，再在蓝图里通过物理约束还原真实开合。

### 1. 为什么要拆分并配置约束

**单体资产的局限**　门、盖子或抽屉和主体合成同一个网格后，无法独立设置部件的运动范围。

**拆分加约束的作用**　把可动部件拆成独立 mesh 并在蓝图中重新组装，再用 `PhysicsConstraint` 限定运动轴与行程，即可实现真实可控的开合、抽拉效果。

### 2. 适用资产类型

**门 / 盖子（旋转类）**　以旋转轴为中心开合的资产，如冰箱左右门、洗衣机机盖、柜门等。

**抽屉（伸缩类）**　沿单一方向抽拉的资产，如柜体抽屉、储物盒等。

## （二）模型拆分与组件准备

拆分与组件挂载是可动部件配置的第一步，决定后续约束能否正确工作。

### 1. 按可动部件拆分 mesh

**拆分原则**　带门、盖子、抽屉等资产需要将组件拆分，并在蓝图中拼成一个完整的资产。以冰箱为例，拆分为 3 个 mesh，主体、左门、右门。

**轴心位置**　门的中心点（轴心）必须位于旋转轴，保证转动时绕铰链轴开合，避免绕模型中心旋转。

### 2. 挂载 GrpcSwitchMesh

**组件作用**　门类、盖子等可旋转的可交互部件，需要添加 `GrpcSwitchMesh` 组件作为承载容器。

![冰箱门的组件与轴心](../images/hinges-and-drawers/01_fridge_door.png)

**放置要求**　将门 / 盖子放置在此组件中，作为 `GrpcSwitchMesh` 的子项，不要挂在蓝图根节点或其他组件下。

### 3. 添加 PhysicsConstraint

**位置要求**　还需添加 `PhysicsConstraint` 组件，放置在门的轴心位置，与旋转轴严格对齐。

## （三）门 / 盖子的旋转配置

旋转类资产的关键是约束朝向，朝向正确才能沿预期方向开合。

### 1. 约束朝向

**右门**　右门向右打开，示例中沿 Z 轴从 0° 旋转至 90°。

**约束轴与交互方向**　约束局部坐标中，X 正方向转向 Y 正方向为 90°。视图中的红色预览标示开门方向。

**左门**　水平翻转左门的约束，使其局部旋转仍为 X 正方向转向 Y 正方向，左右两扇门分别向外开启。

**盖子**　盖子同理，按实际开合方向设置约束朝向即可。

### 2. GrpcSwitchMesh 参数

约束配置完成后，需要在 `GrpcSwitchMesh` 组件上设置以下参数。

![约束朝向与红色开合预览](../images/hinges-and-drawers/02_hinge_direction.png)

![GrpcSwitchMesh 参数](../images/hinges-and-drawers/03_door_settings.png)

- **Physics Constraint Name**　约束的命名，需要与 `PhysicsConstraint` 组件名称对应一致，一个门对应一个约束。
- **Door type**　保持默认的「旋转」。只有抽屉等伸缩类资产才改为线性。
- **Max Open Angular or Distance**　打开角度，默认 90 度。约束类型为 Linear 时，该值表示抽拉距离。
- **Start state**　0 为关、1 为开，默认为关。特殊需求要求初始为打开时，在场景内将该值改为 1，不要直接在蓝图里修改。
- **Is Auto Door**　是否为自动门。勾选后需要再加一个 BoxCollision，触碰后门会自动打开。

### 3. 自动门配置

**BoxCollision 触发**　勾选 Is Auto Door 后，在门前方添加 BoxCollision 作为感应区域，角色或物体进入时自动开门。

![自动门触发盒范围](../images/hinges-and-drawers/04_auto_door_trigger.png)

### 4. 碰撞检查

**内部空腔**

**检查碰撞与内部空腔**　容器类资产需为内腔单独做碰撞隔断，避免开门后物体穿模或掉落。

## （四）抽屉的伸缩配置

抽屉为可伸缩的可交互资产，整体思路与门一致，差异在轴心位置与约束类型。

### 1. 拆分与轴心

**拆分要求**　同样需要拆分抽屉为独立 mesh，检查碰撞，并配置到 `GrpcSwitchMesh` 组件中。

**轴心位置**　与门不同，抽屉的轴心位于抽屉前面这一面的中心，`PhysicsConstraint` 也放置在该位置。

**组件准备**　添加 `PhysicsConstraint` 组件后，确保其与抽屉轴心对齐，再进入约束类型设置。

![抽屉前面中心轴心](../images/hinges-and-drawers/05_drawer_pivot.png)

![抽屉线性约束](../images/hinges-and-drawers/06_drawer_linear.png)

### 2. 约束类型改为 Linear

**Type 设置**　将约束的 Type 调整为 Linear（线性），运动方式由旋转变为沿单一方向平移。

**Max Distance**　此时 Max Open Angular or Distance 不再表示角度，而是抽拉距离，按抽屉实际行程填写。

### 3. 配置预览

预览抽拉动作，确认抽屉沿单一方向平移、行程正确、无侧向偏移。

![抽拉行程预览](../images/hinges-and-drawers/07_drawer_travel.png)

## （五）检查清单

- [ ] 可动部件已拆分，主体与门 / 盖子 / 抽屉为独立 mesh
- [ ] **轴心位置正确**　门在旋转轴，抽屉在前面这一面的中心
- [ ] `GrpcSwitchMesh` 已挂载且包含对应部件
- [ ] `PhysicsConstraint` 名称与 `GrpcSwitchMesh` 中的 Physics Constraint Name 一致
- [ ] 左右门分别按设计方向打开，红色预览与实际运动一致。
- [ ] 打开角度 / 抽拉距离符合需求，Start state 按场景需要设置
- [ ] 碰撞与内部空腔检查通过，开合无穿模

## 参考文档

- [01 - 静态网格体转蓝图配置说明](./01-mesh-to-blueprint.md)
- [03 - 容器类可交互资产配置](./03-containers.md)
- [01 - 米家洗衣机资产制作配置说明](../08-examples/01-washing-machine.md)

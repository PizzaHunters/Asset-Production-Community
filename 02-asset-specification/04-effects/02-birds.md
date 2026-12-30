# 02 - 鸟群特效配置

## （一）特效实现

### 1. 资源结构

鸟特效资产统一存放于 `Content/TongWorld/Effects/Animals/Birds` 目录。

![鸟群资源](../images/birds/01_bird_systems.png)

1. **`NS_Bird_Flying`（Niagara Emitter）**　飞鸟基础发射器，被各鸟群系统共用。
2. **`NS_Crow_Flying`**　乌鸦飞行系统。
3. **`NS_Pigeon_Flying`**　鸽子飞行系统。
4. **`NS_Seagull_Flying`**　海鸥飞行系统。

### 2. 基础发射器（NS_Bird_Flying）

![飞鸟共用发射器](../images/birds/02_flying_emitter.png)

`NS_Bird_Flying` 是三种鸟群系统共用的基础发射器。

1. **Spawn Rate**　按速率持续生成鸟粒子。
2. **Particle Spawn**　Initialize Particle 001 初始化粒子（Lifetime 默认 5.0、Color、Position、Mass 1.0 等）。Add Velocity 赋予初始飞行速度。Sphere Location 在球形区域内随机出生位置。Dynamic Material Parameters 传递动态材质参数。
3. **Particle Update**　Particle State 管理生命周期。Solve Forces and Velocity 求解力与速度。
4. **Render**　Mesh Renderer 渲染鸟网格。

**注意**　编辑该发射器会影响 3 个依赖资产（乌鸦/鸽子/海鸥系统），改动前需评估影响范围。

### 3. 鸟群系统差异（以乌鸦为例）

![乌鸦系统](../images/birds/03_crow_system.png)

`NS_Crow_Flying` 在基础发射器上增加群体生成、缩放和材质控制。

1. **Spawn Burst Instantaneous**　鸟群批量瞬时生成。
2. **Scale Mesh Size**　控制鸟的网格缩放。
3. **Dynamic Material Parameters 001**　叠加第二组动态材质参数（如羽毛颜色变化）。

System 层 Loop Behavior 设为 Infinite，Loop Duration 5.0。User Parameters 暴露 USER ConstantSpawn、USER Lifetime、USER RetriggerRate、USER SpawnAmount、USER SpawnRadius、USER Speed 等参数，供蓝图侧调整。

### 4. 效果表现

鸟群以 Mesh 形式渲染，沿样条线路径飞行，通过 Add Velocity 与 Solve Forces and Velocity 模拟飞行速度与姿态，翅膀扇动由蓝图侧的 Flap Speed 驱动，整体呈现鸟群列队飞行的效果。

## （二）蓝图

### 1. 样条线飞行（BP_Bird_Spline）

![鸟群样条线蓝图](../images/birds/04_bird_spline.png)

通过 `BP_Bird_Spline`（父类 Actor）实现鸟群沿样条线飞行，组件包括 DefaultSceneRoot 与 Spline（样条线路径）。

1. **Construction Script 逻辑**　Get Bird Meshes 获取鸟的网格资源。UpdateBird 更新鸟的位置与姿态。Preview Spline Angles 预览样条线角度。RandomiseOffsets 随机化每只鸟的偏移，实现错落队形。
2. **Animation 参数**　Preview Spline Points 预览样条线路径点。Is Loop（勾选）控制是否循环飞行。Starting Position（0.0）设定起始位置。Loops Per Minute（5）控制绕行速度。Randomise Start（0.0）随机起始点。Randomise Offset（50.0）随机偏移量。
3. **Bird 参数**　Number Of Birds（5）控制鸟的数量。Bird Scale（1.0）控制鸟的大小。Flap Speed（1.0）控制翅膀扇动速度。Bird Mesh 指定鸟的网格（如 `SM_Seagull`，可按乌鸦/鸽子/海鸥切换）。

## （三）注意事项

1. **系统选择**　乌鸦/鸽子/海鸥分别对应 `NS_Crow_Flying` / `NS_Pigeon_Flying` / `NS_Seagull_Flying`。蓝图 `BP_Bird_Spline` 的 Bird Mesh 需与目标鸟种匹配（如 `SM_Seagull` 对应海鸥）。
2. **共用发射器影响面**　三种鸟群共用 `NS_Bird_Flying` 基础发射器，直接修改发射器内部模块会影响 3 个依赖资产，需改动时应先评估影响范围。
3. **尽量不动 Niagara 发射器内部**　需要调节鸟的数量、飞行速度、出生范围时，优先通过 User Parameters 或蓝图侧 Bird / Animation 参数（Number Of Birds、Flap Speed、Loops Per Minute、Randomise Offset）调整。
4. **翅膀扇动**　翅膀扇动由蓝图 Flap Speed 驱动，与粒子系统分离。调整飞行观感时优先改 Flap Speed 与 Loops Per Minute，保留共用发射器的设置。
5. **样条线路径**　鸟群沿 Spline 飞行，Is Loop 控制循环、Randomise Start / Randomise Offset 控制随机队形。样条线点数量与分布决定飞行轨迹，摆放场景时注意路径合理性。

## 参考文档

- [01 - 昆虫特效配置](./01-insects.md)

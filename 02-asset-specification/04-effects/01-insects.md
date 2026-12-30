# 01 - 昆虫特效配置

## （一）特效实现

### 1. 资源结构

![昆虫特效资源](../images/insects/01_swarm_systems.png)

昆虫特效位于 `Content/TongWorld/Effects/Animals/Insects`，共 5 类。

1. **`NS_Bee_Swarm`**　蜜蜂群
2. **`NS_Butterfly_Swarm`**　蝴蝶群（下文以此举例）
3. **`NS_Dragonfly_Swarm`**　蜻蜓群（悬停/批量生成，下文举例）
4. **`NS_Flies_Swarm`**　苍蝇群
5. **`NS_Moth_Swarm`**　飞蛾群

各系统共用发射器 `NE_InsectSwarm`，带 Swarm 的系统由粒子 spawn 产生昆虫，在指定球形区域内随机飞行。

### 2. 区域随机飞行（以蝴蝶为例）

![蝴蝶群发射器](../images/insects/02_butterfly_emitter.png)

`NS_Butterfly_Swarm` 由 `NE_InsectSwarm` 驱动。

1. **Spawn Rate**　按 USER SpawnRate（默认 5.0）持续生成昆虫粒子。
2. **Particle Spawn**　Initialize Particle 初始化粒子。Sphere Location 在球形区域（USER SphereRadius 默认 50.0）内随机出生位置。Dynamic Material Parameters 传递动态材质参数。
3. **Particle Update**　Particle State 管理生命周期。Curl Noise Force 产生随机扰动。Point Attraction Force 提供吸引力，使昆虫在区域内聚散。Solve Forces and Velocity 求解力与速度。Scale Mesh Size 控制昆虫大小（USER Size 默认 1.0）。
4. **Render**　Mesh Renderer 渲染昆虫网格。

系统 Loop Behavior 设为 Infinite，在区域内无限随机飞行。

### 3. 悬停/批量生成（以蜻蜓为例）

![蜻蜓瞬时生成](../images/insects/03_dragonfly_burst.png)

蜻蜓系统通过瞬时生成和死亡事件控制悬停。

1. **Spawn Burst Instantaneous**　批量瞬时生成粒子（区别于持续 Spawn Rate）。
2. Generate Death Event + Event Handler - Source: DeathEvent，粒子死亡时广播事件，配合 Receive Death Event 处理，实现蜻蜓原地悬停后的生命周期表现。

## （二）蓝图封装

### 1. 昆虫在范围内出现

![昆虫群蓝图](../images/insects/04_swarm_blueprint.png)

通过 `BP_Particle_Swarm` 将昆虫系统封装进场景，组件包括 DefaultSceneRoot、NiagaraSystem（挂载粒子系统）与 Spline（样条线路径）。

1. **粒子参数（Particle）**　Spawn Amount（默认 5.0）控制生成数量。Spawn Radius（默认 75.0）控制出现范围半径。Particle Size（默认 1.0）控制粒子大小。Particle Template 指定粒子系统资产（如 `NS_Butterfly_Swarm`）。
2. **沿样条线移动（Animation）**　Event BeginPlay 中经 Branch 判断后进入 Loop 循环，通过 Get Spline Length 获取样条线长度，以 Get Location at Distance Along Spline 计算当前位置，再 Set Relative Location 驱动 NiagaraSystem 沿样条线移动，实现昆虫在范围内出现并循环飞行。
3. **参数配置**　Animate Along Spline 开关样条线动画，Starting Position（0.0）设定起始位置，Loops Per Minute（5）控制绕行速度。

### 2. 蝴蝶停下与沿着样条线飞行

![蝴蝶样条线蓝图](../images/insects/05_butterfly_spline.png)

通过 `BP_Butterfly_Spline` 实现蝴蝶停下与沿样条线飞行，核心逻辑在 Construction Script 中。

1. **Set Up Material（设置材质）**　Create Dynamic Material Instance 为蝴蝶创建动态材质实例并赋给 Butterfly Material。若开启 Randomise Colour（随机颜色），通过 Set Scalar Parameter Value 写入 `Randomise_Colours` 与 `Colour_Selector` 标量参数（后者取随机浮点数），实现每只蝴蝶颜色随机。
2. **Set Initial Position（设置初始位置）**　Get Number Of Spline Points 获取样条线点数，Get Transform at Spline Point（Point Index 0、Local 空间）取得起点变换，存入 Start Transform 后经 Set Relative Transform 摆放到样条线起点。

参数区 Butterfly 提供 Randomise Colour（随机颜色开关）、Colour（指定颜色）、Scale（默认 0.5，控制蝴蝶缩放），配合样条线即可让蝴蝶在场景中停留或沿路径飞行。

### 3. 蜻蜓批量spawn与样条线飞行

![蜻蜓样条线蓝图](../images/insects/06_dragonfly_spline.png)

通过 `BP_Dragonfly_Spline` 实现蜻蜓批量生成与沿样条线飞行，组件包括 DefaultSceneRoot、`NS_Dragonfly`（Niagara Particle System Component）与 Spline，核心逻辑在 Construction Script 中。

1. **Set Niagara System Asset**　将 `NS_Dragonfly` 组件的 Niagara System Asset 指向 `NS_Dragonfly_Swarm`（蜻蜓群系统），并 Reset Existing Override Parameters 重置覆盖参数。
2. **Set Starting Point and Scale（设置起始点与缩放）**　Get Number Of Spline Points 获取样条线点数并存入 Number Of Points。按 Starting Point 百分比换算 Current Spline Point。Get Transform at Spline Point（Local 空间）取得该点变换，分别写入 Start Point Location / Rotation / Scale，完成蜻蜓在样条线起始点的批量摆放与缩放。

`NS_Dragonfly` 组件的 User Parameters 暴露 Size（1.0）、SpawnRate（5.0）、SphereRadius（50.0），与 Niagara 系统中的参数一一对应，可在蓝图 Details 面板直接调整。

## （三）注意事项

1. **系统选择**　5 种昆虫（蜜蜂/蝴蝶/蜻蜓/苍蝇/飞蛾）对应各自的 NS_*_Swarm 系统，蓝图挂载时在 Particle Template / Niagara System Asset 中选对资产。
2. **区域随机飞行 vs 样条线飞行**　带 Swarm 的系统（Spawn Rate + Sphere Location + Curl Noise）在球形区域内随机飞行。样条线飞行（`BP_Particle_Swarm` / `BP_Butterfly_Spline` / `BP_Dragonfly_Spline`）通过 Spline 组件控制路径，两种模式按场景需求选择。
3. **尽量不动 Niagara 发射器内部**　需要调节密度、范围、大小时优先通过 User Parameters（Size / SpawnRate / SphereRadius）调整，避免改动 `NE_InsectSwarm` 内部模块影响所有昆虫系统。

## 参考文档

- [02 - 鸟群特效配置](./02-birds.md)

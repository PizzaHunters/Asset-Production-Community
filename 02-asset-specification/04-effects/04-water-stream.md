# 04 - 水柱流体特效配置

适用于水龙头、饮水机和榨汁机等出水口。

## （一）特效实现

![水柱与水花发射器](../images/water-stream/01_leak_emitters.png)

方案基于 Niagara 粒子系统实现，资产名为 `NS_Water_Leak`，通过 4 个发射器模拟水从出水口流出、下落、落地铺开与溅射。

### 1. 系统结构

`NS_Water_Leak` 由 4 个发射器组成。

1. **Flow**　主水柱发射器，负责水流的持续喷射与下落。
2. **FlowDummy**　事件触发器，跟随主水柱运动并在粒子死亡时广播事件。
3. **Splat**　落地水花贴片，响应死亡事件后在落点生成平铺水渍。
4. **Splash**　溅射水珠，响应死亡事件后从落点向四周飞溅。

### 2. Flow —— 主水柱发射器

Flow 负责水柱主体的喷射与下落。

1. **Spawn Rate**　按 USER SpawnRate（默认 500）持续生成粒子，控制出水量。
2. **Particle Spawn**　Initialize Particle 完成粒子初始化。Sphere Location 在球形区域内随机出生位置，模拟水从出水口喷出的分散形态。
3. **Particle Update**　Gravity Force 施加重力使水柱下落。Collision 检测与地面等场景物体的碰撞。Solve Forces and Velocity 求解力与速度。Color 与 Scale Sprite Size 控制水色与粒子大小。Kill Particles 在生命周期结束或命中后销毁粒子。
4. **Render**　Sprite Renderer 以面向摄像机的精灵渲染水粒子。

### 3. FlowDummy —— 事件触发器

与 Flow 共用相近的发射链路（Sphere Location 出生、重力下落、碰撞、Kill Particles），差异在于 Particle Update 阶段多出 Generate Death Event，粒子在生命周期结束或被 Kill 时广播死亡事件，并携带事件发生位置，供下游 Splat / Splash 发射器接收。

### 4. Splat —— 落地水花贴片

通过 Event Handler - Source: DeathEvent 监听 FlowDummy 广播的死亡事件，并用 Receive Location Event 在事件位置生成粒子，表现水柱落地后向四周铺开的水渍。

1. **Align Sprite to Mesh Orientation**　让贴片贴合地面/受击面方向。
2. **Sprite Rotation Rate**　贴片持续旋转，形成水花向四周扩散的形态。
3. **Scale Sprite Size**　随生命周期由小变大，模拟水渍扩散后渐隐。

Render 同样使用 Sprite Renderer。

### 5. Splash —— 溅射水珠

同样通过 Event Handler - Source: DeathEvent 监听死亡事件并在落点生成粒子，表现水珠向四周飞溅的细节。

1. **Add Velocity**　在 Particle Spawn 阶段给粒子附加随机方向初速度，产生向四周溅射的效果。
2. **Particle Update**　Solve Forces and Velocity 让溅射粒子受重力回落。Color 与 Scale Sprite Size 控制水珠外观。

Render 同样使用 Sprite Renderer。

## （二）开放接口

`NS_Water_Leak` 对外提供参数、组件与事件三类接口，水龙头/饮水机等资产蓝图可据此接入和控制特效。

### 1. 参数接口（User Parameters）

系统暴露 3 个用户参数，可在 Niagara 编辑器 User Parameters 面板中查看，也可在蓝图运行时通过 Set Niagara Variable 节点动态修改。

1. **USER SpawnRate（Float）**　出水速率，值越大水量越猛。
2. **USER WaterColor（LinearColor）**　水柱与飞溅粒子颜色。
3. **USER WaterScale（Float）**　粒子整体缩放，适配不同出水口尺寸。

### 2. 组件接口（Niagara Component）

![出水组件蓝图](../images/water-stream/02_flow_component.png)

组件接口由蓝图 `BP_TW_LiquidFlowOutNiagaraComponent` 实现（存放位置，`Content/TongWorld/Blueprints/Components/Effect/BP_TW_LiquidFlowOutNiagaraComponent.uasset`），父类为 TWState Niagara Component，直接作为出水口资产（水龙头、饮水机等）的 Niagara 组件挂接使用。

1. **事件绑定**　Event Begin Play 中先通过 Is Dedicated Server 分支排除专用服务器。随后 Get Component by Class 获取 ItemProduction 组件，绑定 On Production Started / On Production Ended 事件，同时获取 ObjectState 组件并绑定 On State Changed 事件。
2. **开始出水**　HandleProductionStarted 根据 Item Id 调用 Try Get Item Liquid Flow Color 查询液体颜色，经 Select Color 选择后通过 Set Color 写入 WaterColorName 参数，并 Set Active State 激活水柱特效。
3. **停止出水**　HandleProductionEnded 通过 Set Active State 关闭水柱特效。

组件属性中 Niagara System Asset 指向 `NS_Water`，User Parameters 面板暴露 SpawnRate（默认 500）、WaterColor、WaterScale（默认 0.5），可在 Details 面板直接调整或在蓝图中动态设置。

### 3. 事件接口（Niagara Events）

系统内部由 FlowDummy 产生 DeathEvent（粒子死亡事件），除驱动 Splat / Splash 外，也可在蓝图侧订阅该事件，用于触发落水音效、水面涟漪或游戏逻辑反馈。

## （三）蓝图配置

### 1. 关于榨汁机蓝图配置

![榨汁机出水口](../images/water-stream/03_juicer_outlet.png)

以 `BP_TW_Blender_01` 为例，水柱特效通过 FlowOutNiagaraComponent 挂接在资产上，由交互点触发启停。

1. **PrefabInteract**　交互点，玩家交互后触发出水流程，激活 FlowOutNiagaraComponent 播放水柱特效。
2. **PrefabPlace**　杯子等容器的放置位置，物体放置于此处以承接流出的水。
3. **PrefabPut**　向榨汁机投递物体的位置，用于投递水果等物料。
4. **FlowOutNiagaraComponent**　Niagara System Asset 指向 `NS_Water`（水柱系统），User Parameters 暴露 SpawnRate（默认 500）、WaterColor、WaterScale（默认 0.5），在 Details 面板中随组件挂接位置（Location 0, 14.09, 183.8）对齐出水口。

### 2. 饮水机蓝图配置

![饮水机出水口](../images/water-stream/04_dispenser_outlet.png)

以 `BP_TW_WaterDispenser` 为例，水柱特效通过 FlowNiagaraComponent 挂接在饮水机上，由交互点触发启停。

1. **PrefabInteract**　交互点，玩家交互后触发出水流程，激活 FlowNiagaraComponent 播放水柱特效。
2. **PrefabPlace**　杯子等容器的放置位置，物体放置于此处以承接流出的水。
3. **FlowNiagaraComponent**　Niagara System Asset 指向 `NS_Water_Leak`（水柱系统），User Parameters 暴露 SpawnRate（默认 500）、WaterColor、WaterScale（默认 0.5），在 Details 面板中随组件挂接位置（Location 9, 0, 98）对齐出水口。

### 3. 水龙头蓝图配置

![水龙头出水口](../images/water-stream/05_faucet_outlet.png)

以 `BP_TW_Tap_01`（父类 `BP_Base_Tap`）为例，水柱特效通过 FlowNiagaraComponent 挂接在水龙头上，由交互点或感应触发启停。

1. **PrefabInteract**　交互点，玩家交互后触发出水流程，激活 FlowNiagaraComponent 播放水柱特效。
2. **PrefabPlace**　杯子等容器的放置位置，物体放置于此处以承接流出的水。
3. **PrefabAuto**　自动出水触发点（感应式），物体进入范围内自动开启水流。
4. **FlowNiagaraComponent**　Niagara System Asset 指向 `NS_Water_Leak`（水柱系统），User Parameters 暴露 SpawnRate（默认 500）、WaterColor、WaterScale（默认 0.5），在 Details 面板中随组件挂接位置（Location 11, 13.5, 1.91）对齐出水口。

水龙头另挂 Grpc Collision Shape、Grpc Pose、Grpc Effect、Object Audio、Attribute 等组件，用于碰撞、姿态、音效与属性联动。

## （四）注意事项

1. 将组件挂载至需要出水的蓝图中，调整好位置、水流宽度。
2. 出水颜色按物品表的 8 位 sRGB 数据配置，见[03 - 容器液体与水面特效配置](./03-liquid-and-water.md)。
3. 尽量不要动组件内内容以及 Niagara 特效本身。需要调节时优先通过组件的 User Parameters（SpawnRate、WaterColor、WaterScale）调整。
4. `NS_Water_Leak` 为共享水柱系统，多个资产可能引用同一资源。直接修改系统内部会全局影响所有使用方，如需差异化表现应复制系统或通过实例参数覆盖。
5. 组件挂载位置必须对齐出水口，偏移会导致水柱偏离出水口。
6. 出水启停由生产/状态事件驱动（On Production Started / Ended、On State Changed），请勿绕过蓝图逻辑直接激活组件，避免与物品生产状态不同步。

## 参考文档

- [03 - 容器液体与水面特效配置](./03-liquid-and-water.md)
- [03 - 物体音效配置](../05-audio/03-object-audio.md)

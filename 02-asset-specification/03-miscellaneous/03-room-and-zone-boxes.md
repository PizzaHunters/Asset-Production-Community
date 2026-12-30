# 03 - 建筑与房间盒子配置

> 飞书原稿只列出 BP RoomBox 和 BP ZoneBox。以下路径来自本机 TongSim 工程，检查步骤供场景搭建时参考。

## （一）查找蓝图

| 原稿名称 | 资源名 | 内容浏览器路径 |
| --- | --- | --- |
| BP RoomBox | `BP_RoomBox` | `/Game/MapData/BP_RoomBox` |
| BP ZoneBox | `BP_ZoneBox` | `/Game/Blueprints/Objects/BP_ZoneBox` |

两个蓝图均包含 `BoxComponent`。在同项目已配置的关卡中找到对应实例，先核对用途、所在关卡与组件范围。

## （二）范围检查建议

1. 俯视检查盒体边界与房间墙线或目标区域是否对齐，重点看门洞和相邻区域的交界。
2. 侧视检查盒体上下限，避免把楼上、楼下的空间一并框入。
3. 分别在区域内部、交界处和外部验证项目实际返回的区域信息。记录异常点、关卡名和实例名，复查相邻盒体是否重叠或漏盖。

原稿未给出建筑层级、区域编号、重叠判定和必填字段。上述检查不设定这几项的取值或验收阈值。

## 参考文档

- [01 - 导航配置](./01-navigation.md)
- [01 - 场景问题排查](../07-troubleshooting/01-scene-troubleshooting.md)

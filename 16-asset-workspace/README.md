# 生产任务工作区

每项任务使用独立目录，将需求、过程文件和验收记录放在一起。以下为目录示例。

```text
TongWater_001/
├── task.json        任务单、制作要求与当前状态
├── references/      参考图与需求附件
├── concept/         效果图与确认记录
├── source/          源文件
├── models/          模型
├── textures/        贴图
├── validation/      质检报告与复验记录
├── preview/         预览图
└── output/          交付文件
```

任务单记录资产编号、目标工程、部件、预算、交互要求和交付路径。正式交付前按[验收索引](../02-asset-specification/09-acceptance/01-review-checklist.md)复核。大体积源文件和交付包沿用项目的资产存储方式。

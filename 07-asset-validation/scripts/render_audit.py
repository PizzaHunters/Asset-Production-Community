"""Portable, print-friendly Chinese report. Never embed paths as executable links."""
from html import escape
from pathlib import Path
from file_audit import LABELS

STATE = {"pass": "文件自动检查通过", "review": "需要复核", "fail": "未通过", "incomplete": "检查未完成"}
LEVEL = {"error": "不符合", "warning": "需复核", "incomplete": "未完成"}
STYLE = """
*{box-sizing:border-box} body{margin:0;background:#f0f3f6;color:#14283a;font:15px/1.65 'Microsoft YaHei UI',system-ui,sans-serif}
main{max-width:1160px;margin:32px auto;background:white;padding:42px 52px;border-top:5px solid #aa2130}
header,.section{display:flex;justify-content:space-between;gap:18px;align-items:center;flex-wrap:wrap}
.tag{font-weight:750;color:#ac2334;font-size:14px;letter-spacing:.04em}
h1{font-size:30px;line-height:1.35;margin:12px 0 6px;overflow-wrap:anywhere}
h2{font-size:20px;margin:32px 0 10px}
h3{margin:0;font-size:18px}
small,.muted,footer{color:#556a7c;font-size:13px}
.outcome{font-size:23px;font-weight:700}
.fail,.error{color:#b21e35}.review,.warning,.incomplete{color:#945305}.pass{color:#097452}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);background:#162c40;color:white;margin:26px 0 14px;padding:22px 26px;gap:20px}
.metrics b{font-weight:650;font-size:26px;line-height:1.3;display:block}
.metrics span{display:block;color:#d6e1ea;font-size:13px;margin-top:5px}
.ruleline{display:flex;flex-wrap:wrap;gap:8px 24px;font-size:14px;font-weight:600}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;font-size:14px;font-variant-numeric:tabular-nums}
th{background:#eaf0f5;font-size:13px;white-space:nowrap}
td,th{padding:11px 12px;border-bottom:1px solid #dce4eb;vertical-align:top}
td.file{min-width:160px;max-width:300px;overflow-wrap:anywhere;font-weight:550}
td em{font-style:normal;font-weight:650;white-space:nowrap}
tr:last-child td{border-bottom:1px solid #bdcbd6}
.instruction{color:#42586a} .nowrap{white-space:nowrap}p{margin:.5em 0}
footer{border-top:1px solid #ced8e0;padding-top:12px;margin-top:25px}
button{background:#fff;color:#21384b;border:1px solid #a9bdcb;font:inherit;font-size:13px;cursor:pointer;padding:6px 15px}
button:hover{background:#eaf0f5}
summary{cursor:pointer;font-weight:600;margin-top:18px}ul{margin:10px 0 12px;padding-left:22px}
details,li{overflow-wrap:anywhere}
@media(max-width:760px){main{margin:0;padding:21px 16px}.metrics{grid-template-columns:1fr 1fr;padding:16px}h1{font-size:24px}}
@media print{body,main{margin:0;background:white;padding:0}main{border:0}.metrics,.metrics span{background:white;color:#152839;padding:6px 0}h2{break-after:avoid}tr{break-inside:avoid}button{display:none}.scroll{overflow:visible}td,th{font-size:10px;padding:5px}}
"""


def esc(value):
    return escape(str(value), quote=True)


def table(header, rows):
    return ('<div class="scroll"><table><thead><tr>' +
            "".join(f"<th>{esc(h)}</th>" for h in header) +
            "</tr></thead><tbody>" + "".join("<tr>" + row + "</tr>" for row in rows) +
            "</tbody></table></div>")


def html(report, title, when):
    r = report
    rules, status = r["rules"], r["status"]
    scope = "独立验收" if not rules["task_id"] else "对照任务单 " + rules["task_id"]
    limit = f'上限 {rules["budget"]:,}' if rules["budget"] else "未设置上限"
    pbr = "要求完整 PBR 贴图组" if rules["pbr"] else "按任务清单检查贴图" if rules["task_id"] else "按提交内容检查贴图"
    metrics = [(f'{r["model_count"]} / {r["texture_count"]}', "FBX / 贴图文件"),
               (f'{r["triangles"]:,}', f"已统计的 LOD 0 三角面 · {limit}"),
               (r["errors"], "不符合项"), (f'{r["warnings"]} / {r["incomplete"]}', "需复核 / 未完成")]
    body = [f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>{esc(title)} · 资产质检</title><style>{STYLE}</style></head><body><main>
<header><div class="tag">TongSIM / TongWorld　资产文件质检</div><button onclick="window.print()">打印 / 保存 PDF</button></header>
<div class="section"><h1>{esc(title)}</h1><div class="outcome {status}">{STATE[status]}</div></div>
<div class="muted">{esc(when)}　·　{esc(scope)}　·　{esc(pbr)}</div>
<div class="metrics">"""]
    body.extend(f"<div><b>{value}</b><span>{esc(label)}</span></div>" for value, label in metrics)
    body.append('</div><div class="ruleline">')
    for group in r["checks"]:
        levels = {item["severity"] for item in r["issues"] if item["group"] == group}
        level = next((v for v in ("error", "incomplete", "warning") if v in levels), None)
        if not level and not r["checks"][group]:
            level = "incomplete"
        body.append(f'<span class="{level or "pass"}">{LABELS[group]}　{LEVEL.get(level, "通过")}</span>')
    body.append("</div>")
    if "name_check" in r:
        check = r["name_check"]
        body.append(f'<p class="muted">拟新增名称查重 · {len(check["rows"])} 个名称。{esc(check["message"])}</p>')
    if r["incomplete"]:
        body.append('<p class="warning">部分检测未完成。仅统计已成功读取的内容，不能作为整包通过依据。</p>')
    if r["status"] == "review":
        body.append('<p class="warning">硬性检查项未发现错误。请在人工验收时逐项核对以下提示。</p>')
    if r["issues"]:
        body.append("<h2>问题与修改建议</h2>")
        rows = []
        for i in sorted(r["issues"], key=lambda v: list(LEVEL).index(v["severity"])):
            level = i["severity"]
            rows.append(f'<td><em class="{level}">{LEVEL[level]}</em><br><small>{LABELS[i["group"]]}</small></td>'
                        f'<td class="file">{esc(i["file"])}</td><td>{esc(i["message"])}</td>'
                        f'<td class="instruction">{esc(i["fix"])}</td>')
        body.append(table(["结论", "文件 / 对象", "实测问题", "处理建议"], rows))

    models, textures, ignored = [], [], list(r["skipped"])
    for name, info in r["measurements"].items():
        if "error" in info:
            continue
        if "meshes" not in info:
            textures.append(f'<td class="file">{esc(name)}</td><td>{esc(info.get("format", ""))}</td>'
                            f'<td class="nowrap">{info["width"]} × {info["height"]}</td><td>{info["channels"]}</td>'
                            f'<td>{info["depth"]} bit</td>')
            continue
        ignored.extend(name + " · " + n for n in info.get("ignored", []))
        for m in info["meshes"]:
            size = " × ".join(f"{v:.2f}" for v in m["size_cm"])
            overlap = "未测" if m["uv_overlap"] is None else m["uv_overlap"]
            uv = f'{m["uv_outside"]} / {overlap}' if m["uv_layers"] else "缺失"
            models.append(f'<td class="file">{esc(name)}<br><small>{esc(m["name"])}</small></td>'
                          f'<td>{m["triangles"]:,}</td><td>{m["vertices"]:,}</td><td>{size}</td>'
                          f'<td>{m["degenerate"]} / {m["duplicates"]}</td><td>{m["non_manifold"]}</td>'
                          f'<td>{uv}</td>')
    if models:
        body.append("<h2>网格实测</h2>")
        body.append(table(["FBX / 网格", "三角面", "顶点", "尺寸 XYZ（cm）", "退化 / 重复面", "非流形边", "UV 越界 / 重叠"], models))
        body.append('<p class="muted">按导入后的单网格统计，UV0 越界按面角计数，重叠按三角形对计数。尺寸为场景空间包围盒。</p>')
    if r.get("uv_utilization"):
        body.append("<h2>UV0 利用率</h2>")
        rows = []
        for group in r["uv_utilization"]:
            value, minimum, target = group["percent"], group["minimum"], group["target"]
            label = esc(group["texture_set"] or "单网格估算")
            members = "<br>".join(
                esc(item["mesh"]) + (" · 未测" if item["percent"] is None else f' · {item["percent"]}%')
                for item in group["members"])
            if value is None:
                level, verdict = "incomplete", "未测"
            elif value < minimum:
                level, verdict = "error", "不合格"
            elif value < target:
                level, verdict = "warning", "建议优化"
            else:
                level, verdict = "pass", "达到推荐值"
            total = "—" if value is None else f"{value}%"
            rows.append(f'<td class="file">{label}</td><td class="file">{members}</td>'
                        f'<td>{total}</td><td>{minimum}% / {target}%</td><td class="{level}">{verdict}</td>')
        body.append(table(["贴图组", "参与网格及各自占比", "去重利用率", "最低 / 推荐", "结论"], rows))
        body.append('<p class="muted">按 UV0 在 0–1 内的覆盖面积计算，重叠只计一次。'
                    '共享贴图按整组判断，单个部件不单独考核。无贴图引用时按单网格估算，仅部分材质可识别时请补齐引用再测。</p>')
    elif models:
        body.append('<p class="muted">UV0 利用率未测。</p>')
    if textures:
        body.append("<h2>贴图实测</h2>")
        body.append(table(["文件", "格式", "分辨率", "通道数", "每像素位数"], textures))
    body.append("<h2>人工与工程复核</h2><ul>" + "".join(f"<li>{esc(t)}</li>" for t in r["manual"]) + "</ul>")
    if ignored:
        body.append(f"<details><summary>未计入的文件与对象（{len(ignored)}）</summary><ul>" +
                    "".join(f"<li>{esc(n)}</li>" for n in ignored) + "</ul></details>")
    body.append(f'<footer>资产制作规范 01 命名、03 静态网格体、04 材质贴图　·　检查器 v{esc(r["version"])}　·　自动检查不代替最终验收</footer></main></body></html>')
    return "".join(body)

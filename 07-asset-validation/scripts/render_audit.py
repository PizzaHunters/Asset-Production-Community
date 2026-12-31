"""Portable, print-friendly Chinese report. Never embed paths as executable links."""
from html import escape
from file_audit import LABELS

STATE = {"pass": "文件自动检查通过", "review": "需要复核", "fail": "未通过", "incomplete": "检查未完成"}
LEVEL = {"error": "不符合", "warning": "需复核", "incomplete": "未完成"}
# Lum 1.0. Keep the static palette and glyphs embedded so reports work offline.
MARK = ('<svg class="mark" aria-hidden="true" viewBox="0 0 128 128">'
        '<path d="M12 31L36 17V68L65 85L93 69V45L116 31V80L65 111L12 80Z M41 41L65 27L89 41L65 54Z"/></svg>')
ICONS = {
    "print": "M6 9V3h12v6M6 17H4q-2 0-2-2v-4q0-2 2-2h16q2 0 2 2v4q0 2-2 2h-2M6 14h12v7H6zM18 11.5h.2",
    "success": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6",
    "error": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9l6 6m0-6-6 6",
    "warning": "M10.7 4a1.5 1.5 0 0 1 2.6 0l8.2 14a1.5 1.5 0 0 1-1.3 2.3H3.8A1.5 1.5 0 0 1 2.5 18ZM12 9v4m0 3v.2",
}
STYLE = """
:root {
  --paper:#FFFFFF; --ground:#F6F6F6; --wash:#EDEDED; --line:#DEDEDE; --edge:#808080;
  --muted:#616161; --text:#252525; --ink:#111111; --over:#333333; --on:#FFFFFF;
  --ok:#177446; --warning:#8F5200; --error:#B33434;
  --font:"Inter","Helvetica Neue","Segoe UI",Arial,"Noto Sans SC","PingFang SC","Microsoft YaHei UI",sans-serif;
  --mono:ui-monospace,"SF Mono","Cascadia Mono",Consolas,monospace;
  color-scheme:light; color:var(--text); background:var(--paper); font:15px/1.6 var(--font);
}
@media screen and (prefers-color-scheme:dark) {
  :root {
    --paper:#151515; --ground:#1E1E1E; --wash:#2B2B2B; --line:#393939; --edge:#858585;
    --muted:#B0B0B0; --text:#E8E8E8; --ink:#FAFAFA; --over:#DFDFDF; --on:#151515;
    --ok:#86D5A4; --warning:#F4C778; --error:#FF9898; color-scheme:dark;
  }
}
* { box-sizing:border-box }
body,h1,h2,p,ul { margin:0 }
main { width:min(1080px,calc(100% - 64px)); margin:0 auto; padding:24px 0 40px; overflow-wrap:anywhere }
header,.section,.tag,.outcome,.ruleline,.ruleline>span,.verdict,button {
  display:flex; align-items:center; gap:8px;
}
header,.section,.ruleline { flex-wrap:wrap; justify-content:space-between; gap:12px 24px }
header { padding-bottom:20px; border-bottom:1px solid var(--line) }
.tag { color:var(--ink); font-size:16px; font-weight:600 }
svg { display:block; width:18px; height:18px; flex:none }
.mark { width:28px; height:28px; margin-left:-2px; fill:currentColor }
button {
  border:0; border-radius:99px; cursor:pointer; background:var(--ink); color:var(--on);
  height:32px; padding:0 16px; font:500 14px var(--font);
}
button:hover { background:var(--over) }
:focus-visible { outline:2px solid var(--text); outline-offset:4px }
@media (prefers-reduced-motion:no-preference) {
  button,tbody tr { transition:background-color 150ms }
}
.section { margin:32px 0 8px }
h1,h2 { color:var(--ink); font-weight:600; letter-spacing:-.02em }
h1 { font-size:36px; line-height:44px }
h2 { margin:40px 0 16px; font-size:24px; line-height:32px }
small,.muted,footer { color:var(--muted); font:13px/20px var(--font) }
.meta { display:flex; flex-wrap:wrap; gap:4px 20px }
time,td.file,td.file small { font:13px/20px var(--mono) }
.outcome { font-size:20px; font-weight:600 }
.outcome svg { width:24px; height:24px }
.fail,.error { color:var(--error) }
.review,.warning,.incomplete { color:var(--warning) }
.pass { color:var(--ok) }
.metrics {
  display:grid; grid-template-columns:1fr 1.5fr .85fr 1fr; margin:24px 0 20px;
  padding:24px 0; gap:20px 0; background:var(--ground); border-radius:20px;
}
.metrics>div { padding:0 24px; border-left:1px solid var(--line) }
.metrics>div:first-child { border:0 }
.metrics b { font:600 28px/36px var(--mono); color:var(--ink); display:block }
.metrics span { display:block; color:var(--muted); font-size:13px; margin-top:4px }
.ruleline { justify-content:flex-start; font-size:14px; margin-bottom:16px }
.ruleline>span { flex-wrap:wrap; gap:4px 8px }
.verdict { display:inline-flex; vertical-align:middle; font-style:normal; white-space:nowrap; font-weight:500; gap:6px }
.scroll { overflow:auto; border:1px solid var(--line); border-radius:20px }
table { width:100%; border-collapse:collapse; text-align:left; font-size:14px; font-variant-numeric:tabular-nums }
th { background:var(--ground); white-space:nowrap; font-size:13px; font-weight:500; color:var(--muted) }
td,th { padding:12px; border-bottom:1px solid var(--line); vertical-align:top }
th:first-child,td:first-child { padding-left:20px }
th:last-child,td:last-child { padding-right:20px }
tr:last-child td { border-bottom:0 }
tbody tr:hover { background:var(--ground) }
td.file { min-width:148px; max-width:316px }
@media screen and (min-width:920px) { td:nth-child(2).file { min-width:240px } }
td.file small { color:var(--muted) }
.nowrap { white-space:nowrap }
p { margin-top:12px }
footer { border-top:1px solid var(--line); padding-top:16px; margin-top:32px }
summary { cursor:pointer; font-weight:500; margin-top:20px }
ul { padding-left:20px }
li+li,details ul { margin-top:8px }
li::marker { color:var(--edge) }
@media screen and (max-width:920px) {
  main { width:calc(100% - 40px) }
  .metrics { grid-template-columns:1fr 1fr; padding:16px 0 }
  .metrics>div { padding:0 16px }
  .metrics>div:nth-child(3) { border:0 }
}
@media screen and (max-width:680px) {
  main { width:calc(100% - 32px); padding:16px 0 24px }
  header,.section { gap:12px }
  .tag { font-size:14px }
  .tag span { display:none }
  button { padding:0 12px; font-size:13px }
  .section { margin-top:24px }
  h1 { font-size:26px; line-height:32px }
  h2 { font-size:20px; line-height:28px; margin:32px 0 12px }
  .outcome,.outcome svg { font-size:16px; height:20px }
  .metrics b { font-size:23px; line-height:28px }
  .ruleline { gap:8px 16px; font-size:13px }
  .scroll { overflow:visible; border:0 }
  table,tbody,tr,td { display:block }
  thead { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%) }
  tr { padding:12px 16px; border:1px solid var(--line); border-radius:20px }
  tr+tr { margin-top:8px }
  td,td:first-child,td:last-child,td.file {
    position:relative; padding:4px 0 4px 40%; min-height:28px; font-size:13px;
    min-width:0; max-width:none; border:0; white-space:normal;
  }
  td::before {
    position:absolute; left:0; width:38%; content:attr(data-label);
    color:var(--muted); font:13px/20px var(--font);
  }
}
@media print {
  @page { margin:13mm }
  :root { font-size:10px }
  main { width:100%; padding:0 }
  header { padding-bottom:8px }
  button { display:none }
  .section,h2 { margin:16px 0 6px }
  h1 { font-size:22px; line-height:28px }
  h2,.outcome,.tag { font-size:15px; line-height:20px }
  h2 { break-after:avoid }
  .metrics,.ruleline,tr { break-inside:avoid }
  .metrics { margin:12px 0; padding:8px 0; border:1px solid var(--line); border-radius:8px }
  .metrics>div { padding:0 12px }
  .metrics b { font-size:17px; line-height:20px }
  .scroll { overflow:visible; border:0 }
  .ruleline { gap:4px 12px; margin:0 }
  .verdict { gap:3px }
  svg { width:13px; height:13px }
  td,th,td.file,td.file small,small,footer,.muted,.metrics span,time,.ruleline { font-size:10px; line-height:15px }
  th,td,th:first-child,td:first-child,th:last-child,td:last-child { padding:5px }
  td.file { min-width:92px; max-width:190px }
  p,footer { margin-top:8px }
}
"""


def icon(key):
    return ('<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{ICONS[key]}"/></svg>')


def verdict(level, label, kind="verdict"):
    key = "success" if level == "pass" else "error" if level in ("fail", "error") else "warning"
    return f'<span class="{kind} {esc(level)}">{icon(key)}{esc(label)}</span>'


def esc(value):
    return escape(str(value), quote=True)


def table(header, rows, classes):
    # Each value is an escaped fragment. Repeat its heading for compact layouts.
    headings = [esc(text) for text in header]
    html = ['<div class="scroll"><table><thead><tr>']
    html.extend(f'<th scope="col">{text}</th>' for text in headings)
    html.append("</tr></thead><tbody>")
    for row in rows:
        html.append("<tr>")
        for index, value in enumerate(row):
            cls = f' class="{classes[index]}"' if index in classes else ""
            html.append(f'<td{cls} data-label="{headings[index]}">{value}</td>')
        html.append("</tr>")
    html.append("</tbody></table></div>")
    return "".join(html)


def html(report, title, when, *, comparison_html=""):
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
<header><div class="tag">{MARK}<span>TongSIM / TongWorld</span>资产文件质检</div>
<button type="button" onclick="window.print()">{icon("print")}打印 / 保存 PDF</button></header>
<div class="section"><h1>{esc(title)}</h1>{verdict(status, STATE[status], "outcome")}</div>
<div class="meta muted"><time>{esc(when)}</time><span>{esc(scope)}</span><span>{esc(pbr)}</span></div>
<div class="metrics">"""]
    body.extend(f"<div><b>{esc(value)}</b><span>{esc(label)}</span></div>" for value, label in metrics)
    body.append('</div><div class="ruleline">')
    for group in r["checks"]:
        levels = {item["severity"] for item in r["issues"] if item["group"] == group}
        level = next((v for v in ("error", "incomplete", "warning") if v in levels), None)
        if not level and not r["checks"][group]:
            level = "incomplete"
        body.append(f'<span>{LABELS[group]}{verdict(level or "pass", LEVEL.get(level, "通过"))}</span>')
    body.append("</div>")
    if "name_check" in r:
        check = r["name_check"]
        body.append(f'<p class="muted">拟新增名称查重 · {len(check["rows"])} 个名称。{esc(check["message"])}</p>')
    if r["incomplete"]:
        body.append('<p class="warning">部分检测未完成。仅统计已成功读取的内容，不能作为整包通过依据。</p>')
    if r["status"] == "review":
        body.append('<p class="warning">硬性检查项未发现错误。请在人工验收时逐项核对以下提示。</p>')
    if comparison_html:
        body.append(comparison_html)
    if r["issues"]:
        body.append("<h2>问题与修改建议</h2>")
        rows = []
        for i in sorted(r["issues"], key=lambda v: list(LEVEL).index(v["severity"])):
            level = i["severity"]
            rows.append((f'{verdict(level, LEVEL[level])}<br><small>{LABELS[i["group"]]}</small>',
                         esc(i["file"]), esc(i["message"]), esc(i["fix"])))
        body.append(table(["结论", "文件 / 对象", "实测问题", "处理建议"], rows, {1: "file"}))

    models, textures, ignored = [], [], list(r["skipped"])
    for name, info in r["measurements"].items():
        if "error" in info:
            continue
        if "meshes" not in info:
            textures.append((esc(name), esc(info.get("format", "")),
                             f'{esc(info["width"])} × {esc(info["height"])}',
                             esc(info["channels"]), f'{esc(info["depth"])} bit'))
            continue
        ignored.extend(name + " · " + n for n in info.get("ignored", []))
        for m in info["meshes"]:
            size = " × ".join(f"{v:.2f}" for v in m["size_cm"])
            overlap = "未测" if m["uv_overlap"] is None else m["uv_overlap"]
            uv = f'{m["uv_outside"]} / {overlap}' if m["uv_layers"] else "缺失"
            models.append((f'{esc(name)}<br><small>{esc(m["name"])}</small>',
                           f'{m["triangles"]:,}', f'{m["vertices"]:,}', size,
                           f'{esc(m["degenerate"])} / {esc(m["duplicates"])}', esc(m["non_manifold"]), esc(uv)))
    if models:
        body.append("<h2>网格实测</h2>")
        body.append(table(["FBX / 网格", "三角面", "顶点", "尺寸 XYZ（cm）", "退化 / 重复面", "非流形边", "UV 越界 / 重叠"],
                          models, {0: "file"}))
        body.append('<p class="muted">按导入后的单网格统计，UV0 越界按面角计数，重叠按三角形对计数。尺寸为场景空间包围盒。</p>')
    if r.get("uv_utilization"):
        body.append("<h2>UV0 利用率</h2>")
        rows = []
        for group in r["uv_utilization"]:
            value, minimum, target = group["percent"], group["minimum"], group["target"]
            label = esc(group["texture_set"] or "单网格估算")
            members = "<br>".join(
                esc(item["mesh"]) + (" · 未测" if item["percent"] is None else f' · {esc(item["percent"])}%')
                for item in group["members"])
            if value is None:
                level, result = "incomplete", "未测"
            elif value < minimum:
                level, result = "error", "不合格"
            elif value < target:
                level, result = "warning", "建议优化"
            else:
                level, result = "pass", "达到推荐值"
            total = "—" if value is None else f"{value}%"
            rows.append((label, members, esc(total), f"{esc(minimum)}% / {esc(target)}%", verdict(level, result)))
        body.append(table(["贴图组", "参与网格及各自占比", "去重利用率", "最低 / 推荐", "结论"], rows, {0: "file", 1: "file"}))
        body.append('<p class="muted">按 UV0 在 0–1 内的覆盖面积计算，重叠只计一次。'
                    '共享贴图按整组判断，单个部件不单独考核。无贴图引用时按单网格估算，仅部分材质可识别时请补齐引用再测。</p>')
    elif models:
        body.append('<p class="muted">UV0 利用率未测。</p>')
    if textures:
        body.append("<h2>贴图实测</h2>")
        body.append(table(["文件", "格式", "分辨率", "通道数", "每像素位数"], textures, {0: "file", 2: "nowrap"}))
    body.append("<h2>人工与工程复核</h2><ul>" + "".join(f"<li>{esc(t)}</li>" for t in r["manual"]) + "</ul>")
    if ignored:
        body.append(f"<details><summary>未计入的文件与对象（{len(ignored)}）</summary><ul>" +
                    "".join(f"<li>{esc(n)}</li>" for n in ignored) + "</ul></details>")
    body.append(f'<footer>资产制作规范 01 命名、03 静态网格体、04 材质贴图　·　检查器 v{esc(r["version"])}　·　自动检查不代替最终验收</footer></main></body></html>')
    return "".join(body)

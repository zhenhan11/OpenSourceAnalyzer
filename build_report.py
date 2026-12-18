"""Typeset report.md and original charts into a self-contained printable document."""
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT/"results/data.json").read_text(encoding="utf8"))
styles = """
@page{size:A4;margin:0}
*{box-sizing:border-box}
body{background:#edf1f2;margin:0;color:#172d37;font:11.5pt/1.8 'Microsoft YaHei',sans-serif}
article{width:210mm;height:297mm;padding:17mm 20mm;margin:12px auto;position:relative;background:white;break-after:page}
article:last-child{break-after:auto}
header,footer{display:flex;justify-content:space-between;font-size:9pt;letter-spacing:1px;color:#46616b}
header{border-bottom:1px solid #a9c4c4;padding-bottom:2mm;margin-bottom:6mm}
footer{position:absolute;left:20mm;right:20mm;bottom:13mm}
h1,h2,h3{color:#112d39;line-height:1.45;margin:4mm 0 2mm}
h1{font-size:20pt}article:first-of-type h1{max-width:165mm}h2{font-size:14pt;color:#00665f}h3{font-size:12pt}
p{margin:2.8mm 0;text-align:left}
.sub{font-size:14pt;color:#00665f;margin-bottom:7mm}
.meta,.note{color:#4a646c;font-size:10pt;line-height:1.65}
.flow{color:#00665f;text-align:center;font-size:11pt;font-weight:bold;padding:3mm 0}
table{width:100%;border-collapse:collapse;font-size:10.4pt;margin:4mm 0}
th,td{text-align:left;border-bottom:1px solid #dbe5e4;padding:1.3mm 2mm}
th{background:#e7f1ef;color:#123640}
.end table{font-size:9.3pt;line-height:1.45}
.end td,.end th{padding:.70mm 1.2mm;text-align:right}
.end td:first-child,.end th:first-child{text-align:left}
.end tr:nth-child(11),.end tr:nth-child(21){border-bottom:2px solid #74aba4}
svg{display:block;width:100%}
@media print{article{margin:0}body{background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""


def chart(metric):
    low, high = (4, 9) if metric=="density" else (2.4, 3.6)
    out = ['<svg viewBox="0 0 620 196" style="font-size:12px">']
    for j in range(6):
        y = 167 - 26*j
        out.append(f'<path d="M42 {y}H598" stroke="#dae5e5"/><text x="34" y="{y+4}" text-anchor="end">{low+(high-low)*j/5:.2f}</text>')
    for j in range(10):
        out.append(f'<text x="{42+j*61}" y="186" text-anchor="middle">{j+1}</text>')
    for i, (project, group) in enumerate(data.items()):
        color = ["#00766b","#bd5524","#3b54aa"][i]
        dash = ["none","6 3","2 3"][i]
        x = 135 + 145*i
        out.append(f'<path d="M{x} 13h28" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}"/><text x="{x+35}" y="17">{escape(project)}</text>')
        points = []
        for j, v in enumerate(group["versions"]):
            x, y = 42+j*61, 167-130*(v["summary"][metric]-low)/(high-low)
            points.append(f"{x},{y}")
            out.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')
        out.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}"/>')
    return "".join(out)+"</svg>"


def table(rows):
    text = "<table>"
    for i,row in enumerate(rows):
        cell = "th" if i==0 else "td"
        text += "<tr>"+"".join(f"<{cell}>{escape(v)}</{cell}>" for v in row)+"</tr>"
    return text+"</table>"


def block(text):
    if text.startswith("|"):
        return table([line.strip("|").split("|") for line in text.splitlines()])
    if text in ("@cc","@density"):
        return chart(text[1:])
    if text=="@versions":
        rows = [["项目","标签","日期","行数","函数","复杂度","命中","密度","ρ"]]
        for project,g in data.items():
            for item in g["versions"]:
                v = item["summary"]
                rows.append([project,v["tag"],v["date"],str(v["loc"]),str(v["functions"]),
                             f'{v["cc"]:.3f}',str(v["issues"]),f'{v["density"]:.3f}',f'{v["rho"]:.3f}'])
        return table(rows)
    for mark,tag in [("# ","h1"),("## ","h2"),("### ","h3")]:
        if text.startswith(mark):
            return f'<{tag}>{escape(text[len(mark):]).replace("开源软件代码质量度量", "开源软件<br>代码质量度量")}</{tag}>'
    for mark,style in [("副标题 ","sub"),("表注 ","note"),("图注 ","note"),("流程 ","flow")]:
        if text.startswith(mark):
            return f'<p class="{style}">{escape(text[len(mark):])}</p>'
    style = "meta" if text.startswith(("个人作业","关键词 ")) else ""
    return f'<p class="{style}">{escape(text)}</p>'


pages=(ROOT/"report.md").read_text(encoding="utf-8-sig").strip().split("\n\n---\n\n")
html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Python 开源软件代码质量度量与演化分析</title><style>'+styles+"</style><body>"
for i,page in enumerate(pages,1):
    name="end" if i==len(pages) else ""
    html+=f'<article class="{name}"><header><span>开源软件基础　/　课程研究</span><span>PYTHON　·　AST　·　GIT</span></header><main>'
    html+="".join(block(t) for t in page.split("\n\n"))
    html+=f'</main><footer><span>Requests　/　Flask　/　Click</span><span>{i:02d}　/　{len(pages):02d}</span></footer></article>'
(ROOT/"report.html").write_text(html+"</body></html>",encoding="utf8")

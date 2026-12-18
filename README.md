# Python 开源软件代码质量度量与演化分析

开源软件基础 · 个人课程项目 · [zhenhan11](https://github.com/zhenhan11)

[阅读报告](report.pdf) · [实验数据](results/versions.csv) · [分析程序](analyze.py)

下载源码并解压后双击 **results/index.html** 查看交互看板。页面不依赖服务器或外部字体，只有点击 GitHub 源码链接时需要网络。项目提供 3 个开源仓库的 30 个标签快照，数据来自真实 Git 对象，未执行被分析项目。

## 三分钟演示

1. 打开 Requests，切换“每千行命中数”和“命中总数”。点击曲线上的首尾点，说明绝对数与按规模归一化后的趋势为何不同。
2. 选择 Flask 3.1.3，在源码定位框输入 test_client，筛选“长函数”。打开 app.py 第 669 行，对比函数长度与文档字符串长度。源文件可通过哈希复查。
3. 打开 Click 8.5.1，查看文件修改频率散点图。比较 core.py 与 _textwrap.py，讨论文件规模和函数数量如何影响平均值。
4. 在跨项目表与附录中复核数据。规则命中不等同于真实缺陷，样本也不能代表全部 Python 软件。

## 复现

核心工具使用 Python 3.11 或更新版本与 Git 命令行，使用标准库即可。基准采集使用 Python 3.14.5、Git 2.50.1.windows.1。打开项目目录下的终端。

```powershell
python -m unittest -v
python analyze.py --render
python analyze.py --out reproduced
```

第一条命令离线测试随包基准，第二条从 results/data.json 重建页面，第三条用 projects.json 复采并写入 reproduced。复采首次需要连接 GitHub 下载裸仓库，后续读取 .cache。直接运行 python analyze.py 会覆盖默认 results 下的同名结果文件。使用替代参数 --collect-only 可跳过网页生成。基准 CSV 与 SQLite 保留了完整提交哈希，可逐条核查标签是否移动。

新增实验请复制 projects.json 为 sample.json，选择 GitHub 仓库地址中 github.com/ 后面的 owner/repository、包目录名和实际存在的发布标签。示例配置如下。

```json
{"Requests":{"repo":"psf/requests","package":"requests","tags":["v2.31.0","v2.34.2"]}}
```

```powershell
python analyze.py --config sample.json --out sample-results
```

支持包名目录和 src/包名 目录。不会自动更新已缓存的标签。需要新标签时可运行 git -C .cache/psf--requests.git fetch --tags origin。若同一标签不再指向原提交，请先核对 versions.csv。只使用可信仓库和配置，极大或异常的语法树可能耗尽解析资源。

## 源码导览

|文件|职责|
|---|---|
|collect.py|解析标签，用 ls-tree 和 cat-file --batch 读取快照，按时间窗口聚合 Git 日志|
|metrics.py|AST 访问器、函数作用域、规则阈值、并列秩与相关性|
|analyze.py|命令行、CSV 和 SQLite 导出、HTML 数据嵌入|
|dashboard.html|离线看板模板，实际打开 results/index.html|
|test_analysis.py|17 项测试，包含 30 个基准快照的输出一致性检查|
|validate.py|可选的 SciPy 复算和扣除文档字符串后的阈值实验|
|report.md、build_report.py|可编辑报告正文、表格和图形排版脚本|

复算额外实验时，在装有 SciPy 的独立 Python 环境运行 python validate.py。该脚本读取基准结果及 Git 对象。重建报告使用 python build_report.py，浏览器打开 report.html，按 A4、100% 比例、无边距、启用背景图形并禁用浏览器页眉页脚打印为 PDF。正文、结论及部分表格按原始 30 版本实验撰写，修改数据或阈值后需复核并更新文字、图轴和分页。report.md 使用单独一行的 --- 分页，@cc、@density 和 @versions 分别插入两张图与附录。

## 数据口径

- versions.csv 每行一个项目版本，date 为标签所指提交的 UTC 日期。loc 是含注释与空行的物理行，length 为平均函数跨度，cc 为每函数平均分支复杂度，density 为每千行命中次数，n 为有效文件数，rho 为 Spearman 系数。每个版本独立统计，不对重复源码去重。
- files.csv、functions.csv、issues.csv 每行分别对应一个文件、函数或规则命中。通过 project、tag、path 和 line 定位。具体规则见 metrics.py 的 LIMITS 和报告第 3 章。变更阈值后重新采集，不要只刷新页面。
- months.csv 是仓库月度非合并提交次数，首末月份可能不完整。authors.csv 按 Git 作者名汇总每个窗口前五，可能有同名或别名。没有采集作者邮件。added 和 deleted 仅统计核心包。排除 Git 检测到的纯移动，无法完整关联任意改名或跨模块拆分。
- study.sqlite 对应同名表，data.json 保留嵌套结果。每个文件的平均复杂度先取四位小数，再计算秩。单一取值或没有有效函数时留空。CSV 使用 UTF-8 BOM，部分特殊起始字符会加单引号以便用表格软件打开。
- 仓库缓存、个人配置和 Git 历史不包含在源码压缩包内。本项目为个人作业。Codex 辅助完成了程序编写、数据处理、测试和报告起草。

## 数据来源

[Requests](https://github.com/psf/requests) · [Flask](https://github.com/pallets/flask) · [Click](https://github.com/pallets/click) · [Python ast 文档](https://docs.python.org/zh-cn/3/library/ast.html)


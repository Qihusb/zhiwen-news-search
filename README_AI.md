# 知闻｜给开发 AI 的 README

这是 UCAS 信息检索导论的中文新闻检索项目。**接手任务时，先定位负责的函数，再用同一份数据库复现问题。** 下面的代码事实对应 2026-12-14 的 `c4ca7b0`，后续开发以当前分支为准。

- 看 [验收表](设计与自测.md#checklist) 找功能编号和通过条件。看 [问答案例 Q1–Q4](设计与自测.md#evidence) 复现问答问题。[待开发方案](设计与自测.md#roadmap) 中的字段和功能仍是设计。
- [README](README.md) 面向演示者，包含首次安装、资源准备和操作顺序。[测试记录](测试记录.txt) 是历史快照，不能据此判断当前数据库状态。
- 按组员指定的任务范围开发。当前优先项为 F03 语料统计、F04 更新日志和 I01 证据引用。

## 1. 两分钟定位代码

| 任务 | 优先读这些入口 | 修改后重点验证 |
| --- | --- | --- |
| F01–F04 采集、更新 | [crawler.py](crawler.py) 的 `SITES / extract / crawl`、[archive.py](archive.py) 的 `collect`、[app.py](app.py) 的 `timer / schedule / refresh` | 四站分别统计，已知 URL 去重，单站失败不阻断其他站，新增后立刻可搜索 |
| F02、F07 索引和编码 | [indexer.py](indexer.py) 的 `init / chars / encode / insert / build`、[search.py](search.py) 的 `Catalog.__init__ / query_vector` | 文档、FTS 行号和向量对齐，旧库重建或迁移方案明确 |
| F05–F10、F14 检索排序 | [search.py](search.py) 的 `lookup / Catalog.search / Catalog.heat` | 短语、多词、通配符、同义问法、排序、过滤、跨页和排除自身 |
| F11–F13、F15 推荐与热榜 | [search.py](search.py) 的 `suggest / recommend / excerpt / hot`、[app.py](app.py) 的 `stats` | 补全键盘选择、片段转义、空结果、时间衰减和重复事件 |
| F16 单篇问答 | [static/main.js](static/main.js) 的 `openArticle / ask`、[app.py](app.py) 的 `ask`、[qa.py](qa.py) 的 `passages / answer / ready` | Q1 金额、Q2 缺证，切换文章后不串答，模型失败时保留正文 |
| I01 多篇 AI 搜索 | [static/main.js](static/main.js) 的 `render / overview`、[app.py](app.py) 的 `ask`、[qa.py](qa.py) 的 `answer` | Q3 不能只列标题，Q4 每条结论能找到对应原文。保持单篇问答可用 |
| U01–U02 界面 | [static/index.html](static/index.html)、[static/main.js](static/main.js)、[static/styles.css](static/styles.css)、[static/art.js](static/art.js) | `#home`、`#ai`、`#saved`，桌面和窄屏，前进后退、弹窗、加载失败与重试 |
| M01–M04 安装和交付 | [start.cmd](start.cmd)、[prepare.py](prepare.py)、[launch.py](launch.py)、[verify.py](verify.py) | 干净目录首次启动、离线重启、端口一致、材料和语料版本一致 |

## 2. 选择启动路径

在 **Git 仓库根目录** 执行命令。后端是 Flask + Waitress，前端是原生 JS 和 CSS，无需 npm 构建。支持的完整运行环境是 Windows x64、CPython 3.12。先看工作区，保留其他组员未提交的改动。

```powershell
git rev-parse --show-toplevel
git status --short --branch
git log -1 --oneline
Get-ChildItem -Path data,models -ErrorAction SilentlyContinue
```

**首次运行**　双击 `start.cmd` 或执行 `.\start.cmd`。它准备 `.venv`，优先用 `wheels/`，否则按 [requirements.lock](requirements.lock) 安装。随后 `prepare.py` 校验或下载模型和运行时，缺少归档、直采 JSON、数据库时依次生成。首次联网准备有较大下载和写盘开销。仅改文档或静态页面时可按需做静态检查。

**已有环境和数据**　默认端口为 8765。`launch.py` 会复用端口上已有的知闻服务，另一个目录中的旧 demo 也可能占用该端口。开发调试可选一个空闲端口直启当前版本。若已有进程使用同一份数据库，先确认是否需要独立数据副本，端口不同不会隔离文件。

```powershell
# 终端 A，保持运行。app.py 主入口会启动定时采集。
$env:NEWS_PORT = '18765'
.\.venv\Scripts\python.exe -X utf8 app.py
```

```powershell
# 终端 B，同一仓库根目录
$api = 'http://127.0.0.1:18765/api/'
Invoke-RestMethod -Uri ($api + 'stats') | Select-Object count,live,last,update
.\.venv\Scripts\python.exe -X utf8 verify.py --url $api
# 触及生成、模型或多篇引用时追加
.\.venv\Scripts\python.exe -X utf8 verify.py --url $api --llm
```

**不启动调度的快速检查**　数据和 BGE 已就绪时，可直接用 Flask 测试客户端。不走网络端口，不能用这个方法验证定时调度。导入 `app` 会加载索引、预热向量模型。若数据库不存在还会尝试建库。

```powershell
@'
from app import app
client = app.test_client()
for mode, q in [('keyword', '人工智能'), ('wildcard', '人?智能'), ('semantic', '如何保障老年人的晚年生活')]:
    res = client.get('/api/search', query_string={'mode': mode, 'q': q})
    assert res.status_code == 200 and res.json['items'], (mode, res.status_code)
    print(mode, res.json['total'], res.json['items'][0]['title'])
'@ | .\.venv\Scripts\python.exe -X utf8 -
```

以上示例适用于 PowerShell 7。若管道传递中文乱码，先在当前窗口运行 `$OutputEncoding = [System.Text.UTF8Encoding]::new($false)`。静态检查可以运行 `node --check static/main.js`、`node --check static/art.js` 和 `git diff --check`。

## 3. 现有接口和调用关系

[app.py](app.py) 注册以下接口。POST 使用 JSON。查询参数由 [static/main.js](static/main.js) 组装。普通搜索和 AI 搜索共用 `/api/search`，AI 页还会再请求 `/api/ask`。

| 请求 | 输入 | 响应或副作用 |
| --- | --- | --- |
| `GET /api/stats` | 无 | `count, sources, live, hot, trending, last, update`。`last` 为库中最新发布时间，`update.time` 是最近采集记录时间 |
| `GET /api/suggest` | `q` | 最多 7 个字符串，前端延迟 140 ms 请求，通配模式不触发 |
| `GET /api/search` | `q, mode, sort, page, days, source, cat, similar, saved` | `items, total, page, terms, related, seed, ms`。`ms` 只计后端检索过程 |
| `GET /api/article/<id>` | 正整数文档 ID | 返回正文、来源、原文 URL 等，同时增加持久化和内存阅读量，会改变热度 |
| `POST /api/ask` | `ids` 为 1–4 个 ID，`question` 为 1–220 字 | 当前返回 `answer, model`。参数校验失败通常为 400，推理失败为 503。未实现结构化引用和流式接口 |
| `POST /api/update` | 空 JSON 对象 `{}` | 触发后台采集并写入数据，可轮询 `stats.update`。`running=true` 仅表示任务已触发或正在运行 |

**搜索约定**

- `q` 最多 100 字，`mode` 取 `keyword / wildcard / semantic`，`sort` 取 `relevance / time / heat`。页码从 1 开始，每页 10 条。`days` 用天数，`source` 和 `cat` 按原值匹配。
- `similar` 使用一篇文档的 ID，排除自身。`saved` 是逗号分隔的 ID 字符串，在没有普通查询和相似查询时使用。收藏与历史存在当前浏览器的 localStorage，重建数据库后 ID 可能变化。
- 条目含 `id, title, source, published, category, origin, image, tags, views, snippet, heat, cosine`。正文和原文 URL 从详情接口读取。语义模式最多保留 200 条，相似新闻最多 60 条。时间、热度只在候选集合中重排。
- `#ai` 是前端路由，默认 `semantic`。`overview` 把当前页前四个结果的 ID 按顺序传给 `ask`，`qa.answer` 再按 1 起编号。模型输出的 `[2]` 表示本次输入的第二篇，不能解释为数据库主键 2。

## 4. 容易改错的地方

1. **采集与存储**　`origin=live` 表示四站直采，`archive` 表示历史归档，同一个站点可能出现在两类中。新闻总数随采集变化。单独运行 `crawler.py` 会重写 `live.json` 和 `last.json`，`archive.py` 成功后会替换归档。增量更新走应用的 `refresh`。调试重抓或重建前使用独立副本。
2. **索引一致性**　`docs.id = idx.rowid`。`idx` 是无内容 FTS5 表，正文从 `docs` 读。写入和查询都调用 `chars`。URL、标题分别唯一，`INSERT OR IGNORE` 不会修改旧文档。`indexer.py` 在已有库上只补缺失记录。改分词、正文处理或模型后，设计迁移或从源语料重建，再刷新 `Catalog`。
3. **向量与缓存**　当前 BGE 输入最多 96 token，文档取标题和正文前 110 字。库中每条向量是 512 维 float16，内存是 float32。更换编码器时同时检查 `prepare.py` 的资源与哈希、`verify.py` 的字节数断言、查询指令、向量缓存和相似度阈值。切勿混用不同编码器的向量。
4. **启动与更新**　`prepare.py` 用数据库文件是否存在来判断是否首次建库。若中断后出现空库，先查 `docs`、`idx` 与语料文件，保留现场后再恢复。`app.refresh` 新增成功后替换全局 `catalog`，只手改 SQLite 不会自动刷新内存。重启后端才能加载 Python 改动。
5. **问答链路**　当前为 CPU 版 llama.cpp b6500 与 Qwen2.5-1.5B-Instruct，串行推理。`qa.passages` 使用总计 1,850 个正文字符，四篇各最多 462 字。更换模型还要同步 `prepare.py`、启动参数、`app.py` 返回的名称、前端文案和许可。诊断看 `data/model.log`，不要提交本机日志。
6. **异步界面**　`render` 和 `overview` 用 `version` 识别过期请求，问答弹窗使用 `detail / askToken`。改动时检查快速改词、切换文章和关闭弹窗。继续对新闻文本转义，模型回答用 `textContent` 显示。

## 5. 回归和交接

`verify.py` 同时读取工作目录的 `data/news.db` 和传入的 HTTP 地址。两个来源必须对应同一数据库。它依赖至少三万条记录、四个直采站、特定关键词及社会热榜。新语料缺少样例时先检查数据。多篇问答测试仅校验非空。涉及 AI 搜索时，按 [Q3、Q4](设计与自测.md#evidence) 人工核对每项措施、来源和日期。

`data/`、`static/images/`、模型权重、推理程序、虚拟环境和离线包由 [.gitignore](.gitignore) 排除。提交前检查 `git status --short`，避免带入无关文件。交接时写明任务编号、修改文件、是否需要重建数据、已跑命令和结果、未覆盖风险。只有验证完成后才更新验收表中的状态。

**可直接复制给下一位 AI 的任务示例**

> 处理 I01 的逐条引用。先读 README_AI.md 和设计文档的 Q3、Q4，复现当前页前四篇如何进入问答。保持单篇问答和 answer、model 兼容。让每条可核查的结论能打开正确来源并定位原句，证据不够时说明缺口。复测 Q1–Q4、切换文章和模型不可用场景，列出实际通过项、失败项及改动文件。

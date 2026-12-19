# 知闻 Zhiwen

**面向中文新闻的检索与阅读助手**

知闻将关键词检索、语义检索和新闻问答整合到同一个界面。用户可以搜索新闻、浏览相关报道，也可以围绕问题进行多轮对话，并通过回答中的引用定位新闻原文。

## 功能

- **新闻检索**：支持关键词、语义和混合检索，可按时间、来源和热度筛选或排序。
- **混合排序**：结合 SQLite FTS5 BM25 和 BGE 中文向量检索，使用 RRF 融合两路结果，兼顾关键词匹配与语义相似度。
- **新闻问答**：首页提供 AI 总结；知闻 AI 支持多轮追问、相关新闻预览和带引用的综合回答。
- **引用核查**：回答中的引用可打开对应报道并定位原文片段；缺少可核查依据时显示提示。
- **模型切换**：默认使用 DeepSeek API，也可切换本地 Qwen2.5-1.5B-Instruct。
- **对话管理**：支持新建、置顶、重命名和删除会话，并展示检索与生成过程及耗时。
- **新闻浏览**：提供分类浏览、相似新闻、搜索建议、收藏、社会热榜和新闻采集更新。

## 实现方式

```text
用户问题
   │
   ├─ 关键词检索：SQLite FTS5 + BM25
   └─ 语义检索：BGE 向量编码 + 相似度排序
          │
       RRF 排名融合
          │
   最多 100 条候选报道
          │
   模型筛选最多 10 篇报道
          │
   基于新闻生成回答、分析与引用
          │
   校验引用片段，点击查看原文
```

新闻向量由标题和正文前 110 字生成。混合检索对关键词和向量结果各取前 100 条，按排名进行 RRF 融合。知闻 AI 会结合最近最多三条用户问题改写当前查询；模型提取的关键词用于展示，不等同于关键词检索实际使用的分词结果。

回答的引用片段会校验是否存在于提供给模型的内容及对应新闻正文中，并对回答中的阿拉伯数字进行检查。**引用可定位不代表整段结论或模型分析一定正确**，重要信息仍需结合原文核实。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 前端 | HTML、CSS、JavaScript |
| 服务端 | Python、Flask、Waitress |
| 数据与索引 | SQLite、FTS5、BM25 |
| 语义检索 | BGE-small-zh-v1.5、ONNX Runtime、NumPy |
| 排名融合 | Reciprocal Rank Fusion（RRF） |
| 生成模型 | DeepSeek API / Qwen2.5-1.5B-Instruct、llama.cpp |
| 实时进度 | Server-Sent Events（SSE） |

## 快速开始

当前启动脚本和本地模型运行时面向 **Windows 64 位、Python 3.12**。

### 1. 克隆项目

```powershell
git clone https://github.com/<你的用户名>/zhiwen-news-search.git
cd zhiwen-news-search
```

### 2. 配置 DeepSeek API

复制配置模板：

```powershell
Copy-Item .env.example .env
notepad .env
```

在打开的 `.env` 中填写：

```dotenv
DEEPSEEK_API_KEY=你的密钥
```

`.env` 已加入 Git 忽略规则，请勿提交。也可以通过同名环境变量配置；环境变量优先。使用 API 时，问题、近期对话问题以及筛选所需的报道信息会发送至模型服务，并可能产生费用。

### 3. 启动

```powershell
.\start.cmd
```

首次运行会创建 Python 虚拟环境并安装依赖，下载 BGE、Qwen 和本地推理运行时，获取新闻归档与采集数据，然后建立索引。此过程需要网络，模型与运行时约 1.2 GB，建议预留至少 4 GB 空间。准备时间取决于网络和机器性能。

启动后浏览器会打开应用，通常为 `http://127.0.0.1:8765/`。如果该端口被占用，启动器会使用后续可用端口；以启动窗口显示的地址为准。保持启动窗口打开，按 `Ctrl+C` 可停止该服务。

顶部“模型设置”可切换本地模型；使用本地问答需要准备完成 Qwen 和 llama.cpp。模型文件、数据库、新闻数据与虚拟环境不包含在仓库中，由启动脚本准备。

## 测试

首次准备完成后，在项目目录运行：

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -q
node tests/test_chat_ui.js
```

第二条命令需要安装 Node.js，用于检查对话面板及引用交互状态。单元测试不等同于真实浏览器、模型质量或并发性能测试。

## 项目结构

```text
├── app.py              # HTTP 接口、对话流程与后台更新
├── search.py           # 关键词、向量与混合检索
├── indexer.py          # 新闻入库、全文索引与向量编码
├── qa.py               # 模型调用、报道筛选与引用校验
├── crawler.py          # 新闻采集
├── archive.py          # 历史新闻归档准备
├── prepare.py          # 模型、运行时和数据准备
├── launch.py           # 服务启动与端口选择
├── static/             # 页面、交互与视觉资源
├── tests/              # 接口、引用和前端状态测试
├── .env.example        # API 配置模板
└── start.cmd           # Windows 启动入口
```

## 使用边界

- 本地 Qwen 的生成质量与速度受硬件和上下文限制；筛选失败时，知闻 AI 会回退到检索排序，回答无法通过引用校验时会给出提示。
- 对话和收藏保存在当前浏览器；清理浏览器站点数据会删除这些记录。
- 新闻数据来自公开站点和归档，内容、图片及其权利归各来源所有。转载或对外提供数据前，请确认来源的使用条件。
- 采集和归档依赖第三方站点、数据源与网络环境，可能随来源变化而失败。

## 参考资料

- Robertson & Zaragoza, [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019).
- Cormack, Clarke & Büttcher, [Reciprocal Rank Fusion](https://doi.org/10.1145/1571941.1572114).
- Xiao et al., [C-Pack: Packed Resources For General Chinese Embeddings](https://arxiv.org/abs/2309.07597).
- Lewis et al., [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401).

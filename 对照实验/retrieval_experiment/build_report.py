"""Build the experiment report from the saved quality and latency measurements."""
import csv, json
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

H=Path(__file__).resolve().parent
quality=json.loads((H/'results.json').read_text(encoding='utf-8'))
speed=json.loads((H/'latency_results.json').read_text(encoding='utf-8'))
meta=json.loads((H/'snapshot.json').read_text(encoding='utf-8'))
queries=json.loads((H/'queries.json').read_text(encoding='utf-8'))
doc=Document(); sec=doc.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
styles=doc.styles
for name in ['Normal','Title','Heading 1','Heading 2']:
    st=styles[name];st.font.name='Times New Roman';st._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Microsoft YaHei')
    st.font.color.rgb=RGBColor.from_string('172A38')
styles['Normal'].font.size=Pt(11)
styles['Normal'].paragraph_format.line_spacing=1.1
styles['Normal'].paragraph_format.space_after=Pt(5)
styles['Title'].font.size=Pt(19)
styles['Heading 1'].font.size=Pt(15)
styles['Heading 2'].font.size=Pt(12)
for name in ['Heading 1','Heading 2']:
    styles[name].paragraph_format.space_before=Pt(8)
    styles[name].paragraph_format.space_after=Pt(5)
    styles[name].paragraph_format.keep_with_next=True
for border in styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
footer.add_run('知闻新闻检索实验  ·  ')
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)

def p(text,style=None):return doc.add_paragraph(text,style)
def heading(text):doc.add_heading(text,level=1)
def sub(text):doc.add_heading(text,level=2)
def image(name,width=6.35):
    par=doc.add_paragraph();par.alignment=WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_after=Pt(0);par.add_run().add_picture(str(H/name),width=Inches(width))
def table(headers,rows):
    t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid';t.alignment=WD_TABLE_ALIGNMENT.CENTER
    t.autofit=True
    for cell,text in zip(t.rows[0].cells,headers):
        cell.text=str(text);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        shading=OxmlElement('w:shd');shading.set(qn('w:fill'),'DDE8EF');cell._tc.get_or_add_tcPr().append(shading)
        for run in cell.paragraphs[0].runs:run.bold=True
    for row in rows:
        cells=t.add_row().cells
        for cell,text in zip(cells,row):
            cell.text=str(text);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for row in t.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                para.paragraph_format.space_after=Pt(2)
                for run in para.runs:run.font.size=Pt(9.5)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def newpage():doc.add_page_break()

doc.add_heading('中文新闻检索方法对照实验报告',0)
p('项目：知闻中文新闻检索系统　｜　实验日期：2026 年 12 月 19 日')
p('实验性质：离线探索性评估；相关性为 AI 单标注，尚未人工复核。')
heading('摘要与主要发现')
p('在同一份 33,572 篇新闻快照上，对现有 BM25 关键词检索、BGE 稠密向量检索和实验用 RRF 混合检索进行对照。8 条查询的前五条结果中，混合方法 P@5 为 0.875，稠密向量为 0.750，BM25 流程为 0.700。')
p('时间测试在预热进程中分别执行 80 次：查询重新编码时，BM25、稠密向量、混合的 P50 分别为 4.25、5.23、9.81 ms；向量缓存命中时分别为 4.29、2.92、7.10 ms。耗时仅覆盖检索阶段。')
p('混合方法在本样本中取得较高平均质量，同时产生额外耗时；样本量和标注方式不支持将其解释为普遍最优。系统原有关键词功能已使用 BM25，混合功能只在实验目录中运行。')
heading('实验目标')
p('在项目现有语料与实现条件下，比较三种方法的前列相关性、排序质量、候选池内覆盖和本机查询耗时，明确结果适用范围，为后续是否接入混合检索提供初步证据。')

newpage();heading('1 实验环境与数据')
table(['项目','本次条件'],[
 ['语料与快照',f"{meta['doc_count']:,} 篇；SQLite 一致性备份；检索时不随在线采集变化"],
 ['系统与处理器','Windows 11，Intel Core i7-12700H；实验时后台程序未完全隔离'],
 ['软件环境','Python 3.12.10、SQLite 3.49.1、ONNX Runtime 1.32.0、NumPy 2.5.5'],
 ['代码基线','2c72da622d202c6bf2ff0d0752ad8560c193cd7f'],
 ['检索输入','8 条固定中文查询，覆盖多词、实体短语和自然语言需求'],
 ['模型','项目已有 bge-small-zh-v1.5 量化 ONNX；CPU 推理'],
])
p('快照由当时运行库备份生成，包含直接采集新闻和历史归档；部分归档可能是 RSS 节选。实验比较的是这份本地语料中的检索表现，不能推断全网检索效果。')
p('快照 SHA-256：'+meta['snapshot_sha256'])
sub('固定查询')
p('；'.join(f"{x['id']} {x['query']}" for x in queries)+'。')

newpage();heading('2 对照方法与实验流程')
sub('2.1 三种方法')
p('BM25：复用 search.lookup，采用 SQLite FTS5 字符位置索引，标题权重为 7、正文权重为 1。空格分词采用 AND；单个完整查询无结果时，按现有代码使用 jieba 拆词并求交。该方法包括候选筛选规则，不能简单等同于所有 BM25 实现。')
p('稠密向量：复用项目 BGE 模型，将查询编码并与库中文档向量比较。文档向量来自标题及正文前 110 字，按相似度对全库排序。')
p('混合：两路各取前 50 条，按 RRF 等权融合。每一路排名为 r 的文档获得 1/(60+r)；未进入该路前 50 条则该路得分为零。融合分相同按文档 ID 排序。参数事先固定，未在此题集调优。')
sub('2.2 流程')
p('① 固定运行库快照和查询；② 各方法独立生成排序；③ 每题合并三路各自前五条，随机打乱待评；④ 根据问题与标准判断相关性；⑤ 计算质量指标；⑥ 对同一快照进行时间测试；⑦ 保留标注、排序、样本和脚本，重新计算并核验。')
p('整个实验独立于线上页面，不更改应用的前端、后端或原始数据库。')

newpage();heading('3 检索质量评价')
p('每题将三种方法前 5 条去重合并，共获得 75 个查询—新闻对。AI 助手依据固定标准、标题和正文独立完成二值标注：1 为与问题有实质关联，0 为缺乏充分关联；没有第二位标注者或人工复核。查询设计和评判由同一助手完成，可能存在主观偏差。')
p('P@5 = 前五个位置相关条数 / 5，不足五条的空位按零计；nDCG@5 对靠前相关结果给予更高权重，理想排序由本次候选池构造；候选池内召回@5 = 前五相关条数 / 已标注池内相关总数。各指标均先逐题计算再求平均。')
q=quality['summary']
table(['方法','P@5','nDCG@5','池内召回@5'],[[name,f"{q[key]['p5']:.3f}",f"{q[key]['ndcg5']:.3f}",f"{q[key]['pool_recall5']:.3f}"] for key,name in [('bm25','BM25'),('dense','稠密向量'),('hybrid','RRF 混合')]])
image('comparison.png',6.15)
p('图 1  三种方法的平均质量指标。候选池内召回不是全库召回。')

newpage();heading('4 逐题结果与案例')
image('per-query.png',6.05)
p('图 2  八条查询的 P@5。每条图形从上到下分别为 BM25、稠密向量和混合检索。')
p('“养老服务有哪些新措施”中，稠密向量达到 1.0，混合为 0.6；“机器人在工厂中的应用”中，混合为 1.0，稠密为 0.4。混合方式并非对每个查询都更好。')
p('BM25 共返回 36 条，28 条判为相关；其中“消费者如何保护个人隐私”只返回 1 条，因此前五位置的 P@5 为 0.2。严格求交和较长自然语言问题可能共同影响这一现象。')

newpage();heading('5 时间效率对照')
p('在同一快照、进程已预热条件下，8 条查询各重复 10 次。三种方法、两种向量缓存状态组成 480 次计时；顺序按固定随机种子打乱，单请求串行执行，每组 80 次。P50 为中位数，P95 使用最近秩的第 76 个样本。')
table(['方法','重新编码 P50 / P95','缓存命中 P50 / P95'],[[name,*[f"{speed['summary'][mode][key]['p50_ms']:.2f} / {speed['summary'][mode][key]['p95_ms']:.2f}" for mode in ('uncached','cached')]] for key,name in [('bm25','BM25'),('dense','稠密向量'),('hybrid','RRF 混合')]])
p('单位：毫秒。BM25 不使用查询向量，两组数值是分别运行时的波动。重新编码模拟查询向量未命中缓存；缓存命中使用项目的查询向量缓存。')
image('latency.png',6.15)
p('图 3  已预热进程的检索阶段耗时，P50 与 P95。')

newpage();heading('6 耗时边界、结论与局限')
p(f"一次实验进程中，Catalog 加载和准备耗时 {speed['catalog_init_ms']:.0f} ms，随后首次查询编码（包含 BGE 模型加载）耗时 {speed['first_encode_including_model_load_ms']:.0f} ms。两者不是完整冷启动：未计 Python 进程启动，且未清理操作系统缓存。")
p('上述检索计时包含候选筛选、排序和 RRF 合并；不包含 HTTP、正文读取与摘要生成、浏览器渲染、大模型推理、网络采集或并发排队。因此这些数字不等于用户看到的端到端等待时间。未测峰值内存、并发吞吐，也未隔离其他程序的资源竞争。')
sub('结论')
p('在本次样本和标注下，混合方法的平均 P@5、nDCG@5 及候选池内召回均最高；代价是同时执行两路检索，P50 和 P95 高于单路。仅从本机检索阶段看，三种方式的 P95 均低于 17 ms，但不能据此推断完整页面响应。')
p('对查询进行 10,000 次配对 bootstrap，“混合 P@5 减稠密 P@5”的百分位区间约为 [-0.075, 0.325]，覆盖零。8 条查询不足以支持稳定的总体优势结论，该区间只作探索性参考。')
sub('主要局限与后续工作')
p('查询数量少且为便利样本；标注为 AI 单人判断；池化只覆盖各方法前五条，存在未发现相关文档；文档向量只覆盖正文开头，语料含节选；混合参数未经独立测试集调优。下一步应增加至少 30 条查询，两人独立标注、复核分歧，扩大池深并留出测试集，再增加端到端、并发、内存和不同机器的测试。')

newpage();heading('7 实验产出与复现')
table(['文件','用途'],[
 ['queries.json','8 条查询与相关性判断标准'],['snapshot.db / snapshot.json','冻结数据库与哈希；数据库被 Git 忽略'],
 ['rankings.json / judgments.csv','三路排序和 75 个二值判断'],['per_query.csv / results.json','逐题和平均质量指标'],
 ['latency_samples.csv / latency_results.json','480 次耗时原始记录和汇总'],
 ['comparison.png / per-query.png / latency.png','质量、逐题和时间效率图'],
 ['pool.py / label.py / verify.py','候选生成、原始标注、排名与快照校验'],
 ['evaluate.py / benchmark.py / build_report.py','重新计算指标、时间测试和生成本报告'],
])
p('在项目根目录使用现有 Python 3.12 虚拟环境：')
for cmd in [r'.\.venv\Scripts\python.exe -B -X utf8 对照实验\retrieval_experiment\verify.py',r'.\.venv\Scripts\python.exe -B -X utf8 对照实验\retrieval_experiment\evaluate.py',r'.\.venv\Scripts\python.exe -B -X utf8 对照实验\retrieval_experiment\benchmark.py']:
    para=p(cmd);para.runs[0].font.name='Consolas';para.runs[0].font.size=Pt(9)
p('verify.py 已复算 24 组排名并验证哈希与标注覆盖。evaluate.py 与 benchmark.py 会覆盖对应实验输出；benchmark 的新结果会受当时机器负载影响。label.py 会覆盖原标注，人工复核后不要直接运行。')
p('复现需要项目代码、BGE 模型和 snapshot.db。由于快照被 Git 忽略，分享或换机时需另行携带；语料中的新闻文本及配图权益归来源方所有。')
doc.save(H/'知闻新闻检索对照实验报告.docx')
print(H/'知闻新闻检索对照实验报告.docx')

import json,statistics
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
H=Path(__file__).resolve().parent
S=json.loads((H/'summary.json').read_text(encoding='utf8'));Q=S['qwen-local'];D=S['deepseek-flash']
cases=json.loads((H/'cases.json').read_text(encoding='utf8'))
rows=json.loads((H/'scores.json').read_text(encoding='utf8'))
responses=json.loads((H/'responses.json').read_text(encoding='utf8'))
meta=json.loads((H/'run_metadata.json').read_text(encoding='utf8'))
doc=Document();sec=doc.sections[0];sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
for n in ['Normal','Title','Heading 1','Heading 2']:
 st=doc.styles[n];st.font.name='Times New Roman';st._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Microsoft YaHei');st.font.color.rgb=RGBColor.from_string('192D3B')
doc.styles['Normal'].font.size=Pt(10.5);doc.styles['Normal'].paragraph_format.line_spacing=1.08;doc.styles['Normal'].paragraph_format.space_after=Pt(4)
doc.styles['Title'].font.size=Pt(19);doc.styles['Heading 1'].font.size=Pt(15);doc.styles['Heading 2'].font.size=Pt(12)
for border in doc.styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
for n in ['Heading 1','Heading 2']:doc.styles[n].paragraph_format.keep_with_next=True
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER;footer.add_run('知闻模型对照实验  ');field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
def p(t):return doc.add_paragraph(t)
def h(t):doc.add_heading(t,level=1)
def sub(t):doc.add_heading(t,level=2)
def img(n):
 para=doc.add_paragraph();para.alignment=WD_ALIGN_PARAGRAPH.CENTER;para.paragraph_format.keep_with_next=True;para.add_run().add_picture(str(H/n),width=Inches(6.15))
def table(headers,data):
 t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid'
 trpr=t.rows[0]._tr.get_or_add_trPr();trpr.append(OxmlElement('w:tblHeader'))
 for c,v in zip(t.rows[0].cells,headers):
  c.text=str(v);shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'DDE8EF');c._tc.get_or_add_tcPr().append(shade)
  for r in c.paragraphs[0].runs:r.bold=True
 for row in data:
  for c,v in zip(t.add_row().cells,row):c.text=str(v)
 for row in t.rows:
  for cell in row.cells:
   for para in cell.paragraphs:
    para.paragraph_format.space_after=Pt(2)
    for r in para.runs:r.font.size=Pt(9.5)
 p('')
doc.add_heading('中文新闻综合回答模型对照实验报告',0)
p('实验日期：2026 年 12 月 19 日　实验对象：本地 Qwen2.5-1.5B-Instruct 与 DeepSeek Flash API')
h('摘要')
p(f"在固定的六组新闻证据和问题上，对本地模型与远程模型各进行 18 次请求。首轮回答按照预先制定的五维量表由 AI 助手单独评分，本地模型平均 {Q['mean_score_10']:.2f}/10，DeepSeek Flash 平均 {D['mean_score_10']:.2f}/10。两者的请求完成时间中位数分别为 {Q['median_seconds']:.2f} 秒和 {D['median_seconds']:.2f} 秒。")
p('本实验固定了输入证据，不将结果归因于检索算法；六题规模较小、质量判断未经人工复核，结论只适用于本次样本和运行条件。')
h('1 实验目标与对象')
p('实验考察知闻系统 AI 综合回答中的直接性、事实依据、信息覆盖、引用有效性和表达规范，并记录两类服务的请求完成时间与截断情况。')
table(['项目','本地 Qwen','DeepSeek Flash'],[
 ['模型与运行','Qwen2.5-1.5B-Instruct Q4_K_M，llama.cpp，CPU','deepseek-flash，远程 Chat Completions API'],
 ['输入','相同的系统提示、问题及四段新闻片段','与本地完全相同'],
 ['生成参数','temperature 0.1；max_tokens 320；seed 17','temperature 0.1；max_tokens 320；非思考模式'],
 ['计时范围','预热后的本机 HTTP 请求至完整回答','远程 HTTP 请求至完整回答，包含网络'],
])
p('DeepSeek 官方于 2026 年 12 月 14 日说明 deepseek-flash 指向 V4.1-Flash-1214；接口返回的模型名为别名，无法仅凭返回值独立确认底层版本。非思考模式按官方参数显式关闭思考。')
h('2 数据与实验过程')
p('实验复用检索实验的 33,572 篇冻结语料。前五题使用当前系统的语义检索获取前四篇，并沿用 qa.passages 的选句逻辑和字数预算；第六题复用养老新闻并提问片段中不存在的信息，检查拒答。每题的新闻标题、编号、URL、实际片段与提示词均保存在 cases.json。')
table(['编号','测试问题'],[(x['id'],x['question']) for x in cases])
p('每题每模型执行三次，共 36 次请求。首轮六个回答用于质量评价；三轮均用于耗时统计。实验运行中断一次，已保存的结果保留，重新预热后仅补充缺失请求；这一变化可能影响耗时，不能视作一次连续运行。')
p('本地模型预热后计时，首次加载单独记录；远程首个有效请求纳入统计。远程服务、网络、机器其他进程和输出长度均会影响结果，两组耗时不能视为纯模型推理速度。')
h('3 评价规则')
p('五项各 0—2 分，总分 10 分：直接作答、事实依据、内容覆盖、引用有效性和表达规范。无依据问题要求明确拒答，拒答可不标引用；出现编号不自动视为引用正确。评分只对照模型收到的片段，逐题分数和理由见 scores.csv。')
p('评分由同一 AI 助手完成，非双盲、非双人独立标注，也不是人工金标准。首轮请求有截断时保留该回答并依规则评分，不剔除失败表现。')
h('4 回答效果')
table(['指标','本地 Qwen','DeepSeek Flash'],[
 ['首轮总分均值（满分 10）',f"{Q['mean_score_10']:.2f}",f"{D['mean_score_10']:.2f}"],
 ['首轮含引用编号的回答',f"{Q['first_answers_with_citation']}/6",f"{D['first_answers_with_citation']}/6"],
 ['全部请求达到长度上限',f"{Q['truncated']}/18",f"{D['truncated']}/18"],
 ['请求返回非空',f"{Q['successful']}/18",f"{D['successful']}/18"],
])
img('quality.png');p('图 1  六题首轮回答的五项平均得分。评分依据和逐题理由可在实验目录复核。')
p('养老问题中，本地模型仅返回一条新闻标题；DeepSeek 分项概括平台建设、补贴流程和服务网络，但将评论中的建议与政策措施并列，边界不够清楚。地震问题中，DeepSeek 引用物资转运和伤员救治片段，没有把无关洪水报道作为地震措施。')
p('芯片管制问题中，DeepSeek 首轮回答达到 320 token 上限，末尾引用编号被截断；这说明较完整的前半部分并不能替代输出完整性检查。月球养老院问题中，两者均明确表示报道未提及。')
h('5 回答速度')
table(['方法','成功请求','P50（秒）','P95（秒）','最长（秒）'],[
 ['本地 Qwen',f"{Q['successful']}/{Q['requests']}",f"{Q['median_seconds']:.2f}",f"{Q['p95_seconds']:.2f}",f"{Q['max_seconds']:.2f}"],
 ['DeepSeek Flash',f"{D['successful']}/{D['requests']}",f"{D['median_seconds']:.2f}",f"{D['p95_seconds']:.2f}",f"{D['max_seconds']:.2f}"],
])
img('latency.png');p('图 2  非流式请求完成时间。每组 18 次，按最近秩计算 P95，恰好为该组最大值。')
p(f"本地首次启动测得 {meta['local_start_seconds']:.2f} 秒，未计入表中。远程时间包含网络开销，双方输出长度与分词器不同，不能仅凭请求完成时间推断每 token 推理性能。")
h('6 结论与建议')
p('在本次六题首轮评分中，DeepSeek Flash 的综合回答质量较高；本地模型在若干多篇问题上只复述标题，但在教育应用与无依据拒答题上表现较好。DeepSeek 的输出也发生了长度截断，仍需做证据核对和结果完整性处理。')
p('若以联网条件下的综合问答质量为主要目标，可优先继续验证 DeepSeek；若以离线可用和不依赖第三方服务为主要目标，本地模型仍可作为备选。本次数据不支持对所有中文新闻场景做普遍最优判断。')
p('下一步应扩大查询与难例，至少两人独立评分并核对分歧；分离检索质量与生成质量，测试不同输出上限、并发和多次运行，补充费用及模型版本变更记录。')
h('7 产出与复现')
p('cases.json 保存问题、新闻片段和输入哈希；responses.json 保存三轮原始回答、耗时、结束原因与 token 用量；rubric.md、scores.json 和 scores.csv 保存规则与评分理由；summary.json、quality.png 和 latency.png 保存统计与图表。run_models.py 不保存 API 密钥，重跑需要通过标准输入安全提供。')
p('参考资料：DeepSeek 官方更新日志 https://api-docs.deepseek.com/zh-cn/updates/；DeepSeek 官方思考模式说明 https://api-docs.deepseek.com/guides/thinking_mode/；项目 qa.py、search.py 和固定语料快照。访问日期：2026 年 12 月 19 日。')
doc.save(H/'新闻综合回答模型对照实验报告.docx')
print('Report created')

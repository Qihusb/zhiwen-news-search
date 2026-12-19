"""Evaluate frozen rankings against explicit binary judgments and plot using Pillow."""
import csv,json,math,random,statistics
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
queries=json.loads((HERE/'queries.json').read_text(encoding='utf-8'))
ranks=json.loads((HERE/'rankings.json').read_text(encoding='utf-8'))
with (HERE/'judgments.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
assert all(r['relevance'] in ('0','1') for r in rows), 'Incomplete labels'
labels={(r['query_id'],int(r['doc_id'])):int(r['relevance']) for r in rows}
methods=['bm25','dense','hybrid']; output=[]
for q in queries:
    qid=q['id']; relevant={int(r['doc_id']) for r in rows if r['query_id']==qid and r['relevance']=='1'}
    assert relevant, qid
    for method in methods:
        ids=ranks[qid][method][:5]
        assert all((qid,i) in labels for i in ids)
        gains=[labels[qid,i] for i in ids]
        hits=sum(gains)
        dcg=sum(g/math.log2(i+2) for i,g in enumerate(gains))
        ideal=sum(1/math.log2(i+2) for i in range(min(5,len(relevant))))
        output.append({'query_id':qid,'query':q['query'],'method':method,'returned':len(ids),'hits':hits,
                       'p5':hits/5,'ndcg5':dcg/ideal,'pool_recall5':hits/len(relevant)})
with (HERE/'per_query.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
summary={}
for method in methods:
    data=[r for r in output if r['method']==method]
    summary[method]={k:statistics.mean(r[k] for r in data) for k in ('p5','ndcg5','pool_recall5')}
    summary[method]['hits']=sum(r['hits'] for r in data)
    summary[method]['returned']=sum(r['returned'] for r in data)
# Paired query bootstrap: uncertainty of differences, not a population guarantee.
rand=random.Random(20261219)
diffs=[]
for _ in range(10000):
    sample=[rand.randrange(len(queries)) for _ in queries]
    diffs.append(sum(output[3*i+2]['p5']-output[3*i+1]['p5'] for i in sample)/len(sample))
diffs.sort()
result={'n_queries':len(queries),'n_judgments':len(rows),'summary':summary,
        'hybrid_minus_dense_p5_bootstrap_95_percentile':[diffs[250],diffs[9749]],
        'assessor':'AI assistant, single assessor; no human verification',
        'pool':'Union of top 5 from the three methods, per query'}
(HERE/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

fontpath='C:/Windows/Fonts/msyh.ttc'
font=ImageFont.truetype(fontpath,25); small=ImageFont.truetype(fontpath,20); title=ImageFont.truetype(fontpath,31)
colors=['#e59c56','#488fc5','#59a386']
img=Image.new('RGB',(1300,700),'white'); d=ImageDraw.Draw(img)
d.text((55,30),'中文新闻检索对照：8 条查询，Top 5',font=title,fill='#1a2732')
d.text((55,80),'单次 AI 标注；候选池由三种方法各前 5 条组成',font=small,fill='#586672')
metrics=[('p5','P@5（准确率）'),('ndcg5','nDCG@5（排序质量）'),('pool_recall5','候选池内召回@5')]
for panel,(key,label) in enumerate(metrics):
    x0=70+panel*420; top=160; base=565; height=350
    d.text((x0,115),label,font=font,fill='#263746')
    for j in range(6):
        y=base-height*j/5
        d.line((x0,y,x0+350,y),fill='#e3e9ed',width=1)
        if panel==0:d.text((x0-42,y-12),f'{j/5:.1f}',font=small,fill='#667783')
    for j,m in enumerate(methods):
        x=x0+22+j*112; val=summary[m][key]; y=base-height*val
        d.rounded_rectangle((x,y,x+70,base),radius=5,fill=colors[j])
        d.text((x+4,y-32),f'{val:.3f}',font=small,fill='#263746')
        d.text((x-2,base+12),['BM25','稠密','混合'][j],font=small,fill='#344854')
d.text((55,650),'说明：候选池内召回不是全库召回；结果不代表统计显著或普遍最优。',font=small,fill='#586672')
img.save(HERE/'comparison.png')

img2=Image.new('RGB',(1300,900),'white'); d=ImageDraw.Draw(img2)
d.text((55,25),'各查询的 P@5：混合检索并非每题领先',font=title,fill='#1a2732')
for j,m in enumerate(methods):
    x=470+j*180
    d.rounded_rectangle((x,83,x+24,105),radius=3,fill=colors[j])
    d.text((x+32,79),['BM25','稠密向量','RRF 混合'][j],font=small,fill='#344854')
for j,q in enumerate(queries):
    y=145+j*86
    d.text((55,y+8),q['query'],font=small,fill='#263746')
    for k,m in enumerate(methods):
        value=output[j*3+k]['p5']; yy=y+k*21
        d.rounded_rectangle((475,yy,475+int(660*value),yy+13),radius=3,fill=colors[k])
        d.text((1145,yy-4),f'{value:.1f}',font=small,fill='#263746')
    d.line((55,y+75,1220,y+75),fill='#edf0f2')
d.text((55,855),'P@5 = 前五个位置中相关结果数 ÷ 5；相关性由 AI 单独标注。',font=small,fill='#586672')
img2.save(HERE/'per-query.png')
print(json.dumps(result,ensure_ascii=False,indent=2))

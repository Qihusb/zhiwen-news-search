"""Measure frozen-snapshot algorithm latency, with and without query-vector caching."""
import csv, json, math, platform, random, statistics, sys, time
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np
import indexer, search
from PIL import Image, ImageDraw, ImageFont

indexer.DB=HERE/'snapshot.db'
queries=json.loads((HERE/'queries.json').read_text(encoding='utf-8'))
expected=json.loads((HERE/'rankings.json').read_text(encoding='utf-8'))
start=time.perf_counter(); catalog=search.Catalog(); catalog_ms=(time.perf_counter()-start)*1000
db=indexer.connect()
start=time.perf_counter(); search.query_vector(queries[0]['query']); first_model_ms=(time.perf_counter()-start)*1000

def lexical(q):
    scores,_=search.lookup(db,q,False)
    return sorted((i for i in scores if i in catalog.meta),key=lambda i:(scores[i],catalog.stamps[i]),reverse=True)[:50]
def dense(q,cached):
    vector=search.query_vector(q) if cached else indexer.encode(['为这个句子生成表示以用于检索相关文章：'+q])[0]
    similarities=catalog.vectors@vector
    return [catalog.ids[j] for j in np.argsort(-similarities)[:50]]
def hybrid(q,cached):
    fusion={}
    for ranking in (lexical(q),dense(q,cached)):
        for pos,ident in enumerate(ranking,1):fusion[ident]=fusion.get(ident,0)+1/(60+pos)
    return sorted(fusion,key=lambda ident:(-fusion[ident],ident))[:50]

# Warm model, SQLite pages and all query-vector cache entries before timing.
for q in queries:
    for m in ('bm25','dense','hybrid'):
        ranked=lexical(q['query']) if m=='bm25' else dense(q['query'],True) if m=='dense' else hybrid(q['query'],True)
        assert ranked==expected[q['id']][m],(q['id'],m)
records=[]; rng=random.Random(20261219)
# Randomize a balanced, paired set of tasks. Single threaded requests; NumPy/ORT may use threads.
tasks=[(repeat,q,mode,method) for repeat in range(10) for q in queries for mode in ('uncached','cached') for method in ('bm25','dense','hybrid')]
rng.shuffle(tasks)
for no,(repeat,q,mode,method) in enumerate(tasks,1):
    t=time.perf_counter_ns()
    if method=='bm25':lexical(q['query'])
    elif method=='dense':dense(q['query'],mode=='cached')
    else:hybrid(q['query'],mode=='cached')
    records.append({'query_id':q['id'],'repeat':repeat+1,'cache':mode,'method':method,'ms':(time.perf_counter_ns()-t)/1e6})
    if no%120==0:print(no,'/',len(tasks),flush=True)
db.close()
with (HERE/'latency_samples.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
def percentile(values,p):
    values=sorted(values);return values[math.ceil(p*len(values))-1]
summary={}
for mode in ('uncached','cached'):
    summary[mode]={}
    for method in ('bm25','dense','hybrid'):
        values=[r['ms'] for r in records if r['cache']==mode and r['method']==method]
        summary[mode][method]={'n':len(values),'p50_ms':statistics.median(values),'p95_ms':percentile(values,.95),'mean_ms':statistics.mean(values),'min_ms':min(values),'max_ms':max(values)}
data={'snapshot':'snapshot.db','queries':len(queries),'repetitions_per_query':10,'total_samples':len(records),
      'catalog_init_ms':catalog_ms,'first_encode_including_model_load_ms':first_model_ms,
      'cpu':platform.processor(),'platform':platform.platform(),'python':platform.python_version(),
      'protocol':'Warm process and OS caches; serial retrieval-only; no HTTP, rendering, snippets, article fetch, LLM, concurrency, or full cold start; randomized order.',
      'summary':summary}
(HERE/'latency_results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

f='C:/Windows/Fonts/msyh.ttc'; title=ImageFont.truetype(f,28);font=ImageFont.truetype(f,21);small=ImageFont.truetype(f,18)
im=Image.new('RGB',(1300,670),'white');d=ImageDraw.Draw(im)
d.text((55,25),'检索耗时对照：P50 与 P95（毫秒）',font=title,fill='#1a2732')
d.text((55,71),'预热进程；每方法、每种缓存状态 80 次串行请求；仅检索阶段',font=small,fill='#586672')
vals=[summary[c][m]['p95_ms'] for c in ('uncached','cached') for m in ('bm25','dense','hybrid')]
scale=max(vals)*1.15
for panel,mode in enumerate(('uncached','cached')):
    x0=70+panel*620;y0=170;d.text((x0,120),'查询向量重新编码' if panel==0 else '查询向量缓存命中',font=font,fill='#263746')
    for i,m in enumerate(('bm25','dense','hybrid')):
        y=y0+i*140;a=summary[mode][m]
        d.text((x0,y),{'bm25':'BM25','dense':'稠密向量','hybrid':'RRF 混合'}[m],font=font,fill='#263746')
        for j,key in enumerate(('p50_ms','p95_ms')):
            val=a[key];yy=y+32+j*36; width=int(380*val/scale)
            d.rounded_rectangle((x0,yy,x0+max(1,width),yy+23),radius=3,fill=('#488fc5','#e59c56')[j])
            d.text((x0+width+7,yy-2),f'{val:.1f}',font=small,fill='#263746')
d.rectangle((75,620,96,640),fill='#488fc5');d.text((103,616),'P50',font=small,fill='#263746')
d.rectangle((195,620,216,640),fill='#e59c56');d.text((223,616),'P95',font=small,fill='#263746')
d.text((340,616),'不包含启动、网络、浏览器渲染或大模型生成',font=small,fill='#586672')
im.save(HERE/'latency.png')
print(json.dumps(data,ensure_ascii=False,indent=2))

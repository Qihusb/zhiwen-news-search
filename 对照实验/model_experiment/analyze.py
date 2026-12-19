import json,math,statistics,re,csv
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent
records=json.loads((H/'responses.json').read_text(encoding='utf8'))
scores=json.loads((H/'scores.json').read_text(encoding='utf8'))
models=['qwen-local','deepseek-flash']; dims=['direct','grounding','coverage','citation','format']
labels=['直接作答','事实依据','内容覆盖','引用有效','表达规范']
assert len(records)==36 and len(scores)==12
out={}
for m in models:
 rs=[r for r in records if r['model']==m]; ok=[r for r in rs if r['success']]
 assert len(rs)==18 and all(r['success'] for r in rs)
 first=[r for r in ok if r['repeat']==1]; ss=[r for r in scores if r['model']==m]
 assert len(first)==6 and len(ss)==6
 durations=sorted(r['seconds'] for r in ok)
 out[m]={'requests':len(rs),'successful':len(ok),'median_seconds':statistics.median(durations),'p95_seconds':durations[math.ceil(len(durations)*.95)-1],
         'mean_seconds':statistics.mean(durations),'max_seconds':max(durations),
         'truncated':sum(r.get('finish_reason')=='length' for r in ok),
         'scored_answers':len(ss),'mean_score_10':statistics.mean(sum(s[d] for d in dims) for s in ss),
         'dimension_mean':{d:statistics.mean(s[d] for s in ss) for d in dims},
         'first_answers_with_citation':sum(bool(re.search(r'\[\d+\]',r['answer'])) for r in first),
         'completion_tokens_mean':statistics.mean(r['usage'].get('completion_tokens',0) for r in ok)}
(H/'summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
with (H/'scores.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(scores[0]));w.writeheader();w.writerows(scores)
f='C:/Windows/Fonts/msyh.ttc';title=ImageFont.truetype(f,30);font=ImageFont.truetype(f,20);small=ImageFont.truetype(f,18)
colors=['#4D8FC2','#DA9660']
im=Image.new('RGB',(1250,650),'white');d=ImageDraw.Draw(im)
d.text((45,25),'首轮回答质量对照（每维满分 2 分）',font=title,fill='#1a2732')
d.text((45,68),'6 道题；AI 单人按预先制定的规则评价，未经过人工复核',font=small,fill='#586672')
for j,name in enumerate(['本地 Qwen','DeepSeek Flash']):
 x=740+j*220;d.rectangle((x,115,x+22,137),fill=colors[j]);d.text((x+30,112),name,font=font,fill='#263746')
for i,(dim,label) in enumerate(zip(dims,labels)):
 y=165+i*85;d.text((45,y+18),label,font=font,fill='#263746')
 for j,m in enumerate(models):
  val=out[m]['dimension_mean'][dim];yy=y+j*31
  d.rounded_rectangle((220,yy,220+int(val/2*740),yy+22),radius=3,fill=colors[j]);d.text((980,yy),f'{val:.2f}',font=small,fill='#263746')
d.text((45,602),'引用编号存在不代表引用正确；逐题理由与原文见实验文件。',font=small,fill='#586672');im.save(H/'quality.png')
im=Image.new('RGB',(1250,600),'white');d=ImageDraw.Draw(im)
d.text((45,25),'配对请求完成耗时（秒）',font=title,fill='#1a2732')
d.text((45,70),'每种模型 18 次；本地已预热，远程包含网络及服务端等待',font=small,fill='#586672')
maximum=max(out[m]['p95_seconds'] for m in models)*1.2
for i,m in enumerate(models):
 y=180+i*155;d.text((45,y),['本地 Qwen','DeepSeek Flash'][i],font=font,fill='#263746')
 for j,(k,label) in enumerate([('median_seconds','P50'),('p95_seconds','P95')]):
  value=out[m][k];yy=y+38+j*40;width=max(1,int(value/maximum*700))
  d.rectangle((220,yy,220+width,yy+24),fill=colors[j]);d.text((230+width,yy),f'{value:.2f} s',font=font,fill='#263746')
d.rectangle((60,535,80,555),fill=colors[0]);d.text((90,531),'P50',font=small,fill='#263746')
d.rectangle((180,535,200,555),fill=colors[1]);d.text((210,531),'P95（18 次样本中的最大值）',font=small,fill='#263746')
im.save(H/'latency.png');print(json.dumps(out,ensure_ascii=False,indent=2))

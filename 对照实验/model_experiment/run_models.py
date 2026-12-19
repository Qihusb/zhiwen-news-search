"""Paired QA experiment; use the same private configuration as the application."""
import json,sys,time,requests
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT))
import qa
cases=json.loads((HERE/'cases.json').read_text(encoding='utf-8'))
key=qa.api_key()
if not key:raise SystemExit('请在项目根目录 .env 或环境变量中设置 DEEPSEEK_API_KEY')
outfile=HERE/'responses.json'
records=json.loads(outfile.read_text(encoding='utf-8')) if outfile.exists() else []
def persist():outfile.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
session=requests.Session()
local=requests.Session();local.trust_env=False
def remote(case,rep):
 started=time.perf_counter()
 try:
  response=session.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+key},
      json={'model':'deepseek-flash','messages':case['messages'],'max_tokens':320,'temperature':0.1,'stream':False,'thinking':{'type':'disabled'}},timeout=(15,120))
  elapsed=time.perf_counter()-started
  if response.status_code!=200:return {'case_id':case['id'],'model':'deepseek-flash','repeat':rep,'success':False,'http_status':response.status_code,'seconds':elapsed}
  obj=response.json(); content=obj['choices'][0]['message'].get('content') or ''
  return {'case_id':case['id'],'model':'deepseek-flash','repeat':rep,'success':bool(content.strip()),'http_status':200,'seconds':elapsed,'answer':content,'finish_reason':obj['choices'][0].get('finish_reason'),'usage':obj.get('usage',{}),'returned_model':obj.get('model')}
 except Exception as exc:
  return {'case_id':case['id'],'model':'deepseek-flash','repeat':rep,'success':False,'error_type':type(exc).__name__,'seconds':time.perf_counter()-started}
def qwen(case,rep):
 started=time.perf_counter()
 try:
  response=local.post(qa._url+'/v1/chat/completions',headers={'Authorization':'Bearer '+qa._token},
      json={'messages':case['messages'],'max_tokens':320,'temperature':0.1,'seed':17,'stream':False},timeout=(5,110))
  elapsed=time.perf_counter()-started
  if response.status_code!=200:return {'case_id':case['id'],'model':'qwen-local','repeat':rep,'success':False,'http_status':response.status_code,'seconds':elapsed}
  obj=response.json();content=obj['choices'][0]['message'].get('content') or ''
  return {'case_id':case['id'],'model':'qwen-local','repeat':rep,'success':bool(content.strip()),'http_status':200,'seconds':elapsed,'answer':content,'finish_reason':obj['choices'][0].get('finish_reason'),'usage':obj.get('usage',{})}
 except Exception as exc:
  return {'case_id':case['id'],'model':'qwen-local','repeat':rep,'success':False,'error_type':type(exc).__name__,'seconds':time.perf_counter()-started}

# First real request checks account access, and is included as case m01 / repeat 1.
first=next((r for r in records if r['case_id']=='m01' and r['model']=='deepseek-flash' and r['repeat']==1),None)
if first is None:
 first=remote(cases[0],1);records.append(first);persist()
print('DeepSeek preflight:', 'OK' if first['success'] else f"FAILED status={first.get('http_status','network')} error={first.get('error_type','')}",flush=True)
api_ok=first['success']
t=time.perf_counter()
try:
 qa.ready(); init=time.perf_counter()-t
 warm=qwen(cases[0],0)
 print('Local model warmup:', 'OK' if warm['success'] else 'FAILED',flush=True)
except Exception as exc:
 init=time.perf_counter()-t;warm={'success':False,'error_type':type(exc).__name__}
 print('Local model warmup: FAILED',flush=True)
meta_file=HERE/'run_metadata.json'
if meta_file.exists():
 meta=json.loads(meta_file.read_text(encoding='utf-8'));meta.setdefault('resume_warmups',[]).append({'local_start_seconds':init,'local_warmup_success':warm['success']})
else:meta={'local_start_seconds':init,'local_warmup_success':warm['success'],'warmup_included':False,'deepseek_first_request_is_scored':True,'temperature':0.1,'max_tokens':320,'qwen_seed':17,'deepseek_thinking':'disabled','requests_per_case_per_model':3,'remote_available':api_ok}
meta_file.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
for rep in range(1,4):
 for case in cases:
  for model in (('qwen-local','deepseek-flash') if (rep+int(case['id'][1:]))%2==0 else ('deepseek-flash','qwen-local')):
   if model=='deepseek-flash' and (not api_ok or (rep==1 and case['id']=='m01')):continue
   if model=='qwen-local' and not warm['success']:continue
   if any(r['case_id']==case['id'] and r['model']==model and r['repeat']==rep for r in records):continue
   result=qwen(case,rep) if model=='qwen-local' else remote(case,rep)
   records.append(result);persist()
   print(case['id'],model,rep,'OK' if result['success'] else 'FAIL',f"{result['seconds']:.2f}s",flush=True)
qa.stop();key=None
print('Finished; records:',len(records),flush=True)

"""Local news application with selectable local or remote question answering."""
from pathlib import Path
from contextlib import closing
import json, logging, threading, time, os, datetime
from flask import Flask,request,jsonify,send_from_directory,Response
from waitress import serve
from indexer import connect,insert,build,DB,encode
from search import Catalog
import crawler,qa
from versioning import backend_version

app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=16384
app.json.ensure_ascii=False
APP_VERSION=backend_version()
if not DB.exists():build()
catalog=Catalog()
encode(['新闻检索'])
guard=threading.Lock()
state={'running':False,'error':''}
last_path=Path('data/last.json')
if last_path.exists():state.update(json.loads(last_path.read_text('utf8')))

@app.errorhandler(ValueError)
def bad(e):return jsonify(error=str(e)),400

@app.get('/')
def home():return send_from_directory('static','index.html')

@app.get('/api/stats')
def stats():
    c=catalog
    hot=c.hot()
    words=c.recommend(c.recent[:200],n=80)
    trending=[]
    for w in words:
        if w in ('举行','综合','国家','应急','已致','遇难','全球','企业','正式','响应','客户','重点','建设','召开','活动','多个','启动','记者','国际','预拨','安排','发展','加强','首届','中国式','首次','发布'):continue
        if all(not any(w in c.meta[k]['title'] and v in c.meta[k]['title'] for k in c.recent[:100]) for v in trending):
            trending.append(w)
        if len(trending)>=6:break
    return jsonify(count=len(c.ids),sources=c.sources,live=c.live,hot=hot,trending=trending,
                   last=c.meta[c.recent[0]]['published'],update=state.copy())

@app.get('/api/search')
def search():return jsonify(catalog.search(request.args))

@app.get('/api/suggest')
def suggest():return jsonify(catalog.suggest(request.args.get('q','').strip()[:100]))

@app.get('/api/models')
def models():
    return jsonify(default='deepseek',deepseek_configured=bool(qa.api_key()),
                   models={'deepseek':'DeepSeek Flash（API）','local':'Qwen2.5-1.5B-Instruct（本地）'})

@app.get('/api/version')
def version():return jsonify(service='zhiwen',backend=APP_VERSION)

def get_article(db,k):
    r=db.execute('SELECT id,title,body,source,url,published,category,origin,image,tags FROM docs WHERE id=?',(k,)).fetchone()
    if not r:raise ValueError('未找到该新闻')
    return dict(r)

@app.get('/api/article/<int:k>')
def article(k):
    with closing(connect()) as db:
        d=get_article(db,k)
        db.execute('UPDATE docs SET views=views+1 WHERE id=?',(k,))
        db.commit()
        if k in catalog.meta:catalog.meta[k]['views']+=1
        return jsonify(d)

@app.post('/api/ask')
def ask():
    data=request.get_json() or {}
    q=str(data.get('question','')).strip()
    ids=data.get('ids') or []
    model=data.get('model','deepseek')
    if model not in ('deepseek','local'):raise ValueError('模型选择无效')
    limit=8 if data.get('evidence') is True and model=='deepseek' else 4
    if not isinstance(ids,list) or not q or len(q)>220 or not 1<=len(ids)<=limit:raise ValueError(f'请针对 1 至 {limit} 篇报道提问，问题限 220 字')
    with closing(connect()) as db:docs=[get_article(db,int(k)) for k in ids]
    try:
        result=qa.evidence_answer(docs,q,model) if data.get('evidence') is True else {'answer':qa.answer(docs,q,model)}
        result['model']='DeepSeek Flash（API）' if model=='deepseek' else 'Qwen2.5-1.5B-Instruct（本地）'
        return jsonify(result)
    except RuntimeError as exc:
        return jsonify(error=str(exc)),503
    except Exception:
        app.logger.exception('Model error')
        return jsonify(error='问答启动或推理失败，请检查模型配置和网络后重试。'),503

@app.post('/api/overview')
def overview():
    data=request.get_json() or {}
    q=str(data.get('question','')).strip();model=data.get('model','deepseek');mode=data.get('mode','hybrid')
    if not q or len(q)>100 or model not in ('deepseek','local') or mode not in ('keyword','semantic','hybrid'):
        raise ValueError('查询或模型选择无效')
    opts={'q':q,'mode':mode,'sort':'relevance','page':'1','source':str(data.get('source','')),'days':str(data.get('days','') or '0'),'cat':str(data.get('cat',''))}
    try:
        found=catalog.search(opts,limit=100)['items']
        if not found:return jsonify(answer='没有找到相关报道，无法生成回答。',claims=[],status='insufficient',source_count=0,candidate_count=0)
        ids=qa.select_articles(q,found,model)
        if not ids:return jsonify(answer='候选报道中没有足够相关的信息。',claims=[],status='insufficient',source_count=0,candidate_count=len(found))
        with closing(connect()) as db:docs=[get_article(db,k) for k in ids]
        result=qa.evidence_answer(docs,q,model)
        result.update(source_count=len(docs),candidate_count=len(found),source_ids=ids,model='DeepSeek Flash（API）' if model=='deepseek' else 'Qwen2.5-1.5B-Instruct（本地）')
        return jsonify(result)
    except RuntimeError as exc:return jsonify(error=str(exc)),503
    except Exception:
        app.logger.exception('Model error')
        return jsonify(error='问答启动或推理失败，请检查模型配置和网络后重试。'),503

def chat_input():
    data=request.get_json() or {};question=data.get('question');history=data.get('history',[]);model=data.get('model','deepseek')
    if not isinstance(question,str) or not question.strip() or len(question)>220 or model not in ('deepseek','local'):
        raise ValueError('问题不能为空且最多 220 字，请选择有效模型。')
    if not isinstance(history,list) or len(history)>3 or any(not isinstance(q,str) or len(q)>220 for q in history):
        raise ValueError('历史问题格式无效。')
    return question.strip(),history,model

def chat_steps(question,history,model):
    started=time.perf_counter()
    def event(stage,state,begin,**details):
        return {'type':'progress','stage':stage,'state':state,'seconds':round(time.perf_counter()-begin,3),**details}
    begin=time.perf_counter()
    try:
        yield event('分析问题','running',begin)
        analysis=qa.analyze_question(question,history,model)
        yield event('分析问题','done',begin,query=analysis['query'],keywords=analysis['keywords'],fallback=analysis['fallback'])
        begin=time.perf_counter();yield event('混合检索','running',begin)
        found=catalog.search({'q':analysis['query'],'mode':'hybrid','sort':'relevance','page':'1'},limit=100)['items']
        yield event('混合检索','done',begin,count=len(found))
        if not found:
            yield {'type':'result','data':dict(answer='没有找到相关报道，无法回答。',claims=[],status='insufficient',articles=[],analysis=analysis,candidate_count=0),'total_seconds':round(time.perf_counter()-started,3)};return
        begin=time.perf_counter();yield event('筛选报道','running',begin)
        selection='model'
        try:ids=qa.select_articles(analysis['query'],found,model)
        except RuntimeError:
            if model!='local':raise
            # A small local model may fail to emit ten valid IDs. Preserve the
            # original relevance order and disclose the fallback to the client.
            ids=[item['id'] for item in found[:10]]
            selection='retrieval'
        yield event('筛选报道','done',begin,count=len(ids),selection=selection)
        if not ids:
            yield {'type':'result','data':dict(answer='候选报道中没有足够相关的信息。',claims=[],status='insufficient',articles=[],analysis=analysis,candidate_count=len(found)),'total_seconds':round(time.perf_counter()-started,3)};return
        begin=time.perf_counter();yield event('读取报道','running',begin)
        with closing(connect()) as db:docs=[get_article(db,k) for k in ids]
        yield event('读取报道','done',begin,count=len(docs))
        begin=time.perf_counter();yield event('生成回答并校验引用','running',begin)
        result=qa.evidence_answer(docs,analysis['query'],model,chat=True)
        yield event('生成回答并校验引用','done',begin,status=result['status'])
        byid={item['id']:item for item in found}
        articles=[{k:byid[i][k] for k in ('id','title','source','published','snippet','rank_score')} for i in ids]
        result.update(articles=articles,analysis=analysis,candidate_count=len(found),selection=selection,model='DeepSeek Flash（API）' if model=='deepseek' else 'Qwen2.5-1.5B-Instruct（本地）')
        yield {'type':'result','data':result,'total_seconds':round(time.perf_counter()-started,3)}
    except RuntimeError as exc:yield {'type':'error','error':str(exc),'total_seconds':round(time.perf_counter()-started,3)}
    except Exception:
        app.logger.exception('Chat error')
        yield {'type':'error','error':'知闻 AI 暂时无法完成检索或回答，请检查模型设置和网络。','total_seconds':round(time.perf_counter()-started,3)}

@app.post('/api/chat')
def chat():
    question,history,model=chat_input()
    for item in chat_steps(question,history,model):
        if item['type']=='result':return jsonify(item['data'])
        if item['type']=='error':return jsonify(error=item['error']),503

@app.post('/api/chat/stream')
def chat_stream():
    question,history,model=chat_input()
    def stream():
        for item in chat_steps(question,history,model):
            yield 'data: '+json.dumps(item,ensure_ascii=False)+'\n\n'
    return Response(stream(),mimetype='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})

def refresh():
    global catalog
    try:
        with closing(connect()) as db:
            found,sites=crawler.crawl({r[0] for r in db.execute('SELECT url FROM docs')})
            live_path=Path('data/live.json')
            saved=json.loads(live_path.read_text('utf8')) if live_path.exists() else []
            if found:
                seen={x['url'] for x in saved}
                saved.extend(x for x in found if x['url'] not in seen)
                tmp=live_path.with_suffix('.tmp')
                tmp.write_text(json.dumps(saved,ensure_ascii=False),'utf8')
                tmp.replace(live_path)
            added=insert(db,found) if found else 0
        if added:catalog=Catalog()
        info=dict(time=datetime.datetime.now().isoformat(' ','seconds'),sites=sites,added=added)
        if all(x['errors'] and not x['found'] for x in sites):raise RuntimeError('四站均未连接成功，保留本地索引。')
        last_path.write_text(json.dumps(info,ensure_ascii=False),'utf8')
        state.update(info)
    except Exception as e:
        app.logger.exception('Update error')
        state['error']=str(e)[:140]
    finally:
        state['running']=False
        guard.release()

def schedule():
    if guard.acquire(blocking=False):
        state.update(running=True,error='')
        threading.Thread(target=refresh,daemon=True).start()
@app.post('/api/update')
def update():
    if not request.is_json:return jsonify(error='请求格式有误'),400
    schedule()
    return jsonify(running=True)

def timer():
    while True:
        if not last_path.exists() or time.time()-last_path.stat().st_mtime>=6*3600:schedule()
        time.sleep(900)
if __name__=='__main__':
    logging.basicConfig(level=logging.INFO)
    threading.Thread(target=timer,daemon=True).start()
    serve(app,host='127.0.0.1',port=int(os.environ.get('NEWS_PORT','8765')),threads=8)

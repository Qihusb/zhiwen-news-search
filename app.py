"""Run from this folder with python app.py. Local-only, no API key required."""
from pathlib import Path
from contextlib import closing
import json, logging, threading, time, os, datetime
from flask import Flask,request,jsonify,send_from_directory
from waitress import serve
from indexer import connect,insert,build,DB,encode
from search import Catalog
import crawler,qa

app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=16384
app.json.ensure_ascii=False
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
    data=request.get_json()
    q=str(data.get('question','')).strip()
    ids=data.get('ids') or []
    if not q or len(q)>220 or not 1<=len(ids)<=4:raise ValueError('请针对 1 至 4 篇报道提问，问题限 220 字')
    with closing(connect()) as db:docs=[get_article(db,int(k)) for k in ids]
    try:return jsonify(answer=qa.answer(docs,q),model='Qwen2.5-1.5B-Instruct')
    except Exception:
        app.logger.exception('Model error')
        return jsonify(error='本地问答启动或推理失败，请检查 data/model.log 后重试。'),503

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

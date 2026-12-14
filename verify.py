"""Check a running instance. Pass --llm to include Qwen generation."""
import argparse,sqlite3,time,statistics as st,re,json
from pathlib import Path
import requests
p=argparse.ArgumentParser()
p.add_argument('--llm',action='store_true')
p.add_argument('--url',default='http://127.0.0.1:8765/api/')
args=p.parse_args()
s=requests.Session()
s.trust_env=False
def get(route='search',**params):
    r=s.get(args.url+route,params=params,timeout=15)
    r.raise_for_status()
    return r.json()
db=sqlite3.connect('file:data/news.db?mode=ro',uri=True)
stats=get('stats')
print('total',stats['count'],'live',stats['live'],'last update',stats['update'])
n,urls,bodies,vectors=db.execute('select count(*),count(distinct url),count(distinct body),sum(length(vector)=1024) from docs').fetchone()
print('docs/unique URLs/unique bodies/vectors',n,urls,bodies,vectors)
assert n==urls==vectors==stats['count'] and n>=30000 and len(stats['live'])>=4
assert db.execute("select count(*) from docs where length(body)<85 or url not like 'http%'").fetchone()[0]==0
assert db.execute('select count(*) from idx').fetchone()[0]==n
assert all(db.execute("select category from docs where id=?",(d['id'],)).fetchone()[0]=='社会' for d in stats['hot']) and stats['hot']
assert all(Path('static/images',img).is_file() for img, in db.execute("select image from docs where image!=''"))
assert get('suggest',q='人工智')
for q,mode in [('人工智能','keyword'),('人?智能','wildcard'),('新*汽车','wildcard'),('如何保障老年人的晚年生活','semantic')]:
    r=get(q=q,mode=mode)
    print(mode,q,r['total'],r['items'][0]['title'])
    assert r['items'] and r['related'] and all(i['snippet'] for i in r['items'])
    if mode=='wildcard':
        for i in r['items']:
            title,body=db.execute('select title,body from docs where id=?',(i['id'],)).fetchone()
            assert any(re.search(q.replace('*','.*').replace('?','.'),t,re.S) for t in [title,body])
    if mode=='semantic':
        v=[i['cosine'] for i in r['items']]
        assert v==sorted(v,reverse=True)
    ms=[]
    for _ in range(20):
        start=time.perf_counter()
        get(q=q,mode=mode)
        ms.append((time.perf_counter()-start)*1000)
    print('warm HTTP median / p95 (ms)',round(st.median(ms),1),round(sorted(ms)[18],1))
for sort,key in [('time','published'),('heat','heat')]:
    v=[i[key] for i in get(q='地震',sort=sort)['items']]
    assert v and v==sorted(v,reverse=True)
top=get(sort='time',source='人民网')['items']
assert top and all(i['source']=='人民网' for i in top)
k=top[0]['id']
similar=get(similar=k)
assert similar['seed']==top[0]['title'] and all(d['id']!=k for d in similar['items'])
assert get(q='zxyzznosucharticle831279')['total']==0
assert s.get(args.url+'search',params={'mode':'wildcard','q':'*?'}).status_code==400
assert get(saved=str(k))['items'][0]['id']==k
fresh=db.execute("select id,title from docs where origin='live' order by published desc limit 1").fetchone()
assert fresh[0] in [i['id'] for i in get(q=fresh[1][:80])['items']]
print('Newest searchable:',*fresh)
if args.llm:
    example=get(q='甘肃、宁夏各预拨')['items']
    single=([example[0]['id']],'甘肃省预拨了多少钱？') if example else ([k],'请概括这篇报道。')
    for ids,q in [single,([x['id'] for x in top[:3]],'请分别概括这些报道。')]:
        t=time.time()
        r=s.post(args.url+'ask',json=dict(ids=ids,question=q),timeout=120)
        r.raise_for_status()
        a=r.json()['answer']
        print(q,a,round(time.time()-t,2),'s')
        assert a and (not example or len(ids)>1 or '2000' in a.replace(',',''))
print('PASS')

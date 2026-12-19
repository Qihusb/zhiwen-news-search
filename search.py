"""Retrieval, recommendation and real-time ranking."""
from collections import Counter
from functools import lru_cache
import datetime as dt
import time, math, re
from contextlib import closing
import numpy as np
from indexer import chars, connect, encode, jieba

def excerpt(body,terms):
    text=body.replace('\n',' ')
    hits=[text.lower().find(t.lower()) for t in terms if t]
    start=max(0,min((p for p in hits if p>=0),default=0)-32)
    return ('…' if start else '')+text[start:start+146]+('…' if len(text)>start+146 else '')

@lru_cache(128)
def query_vector(q):
    return encode(['为这个句子生成表示以用于检索相关文章：'+q])[0]

def fuse_rankings(*rankings):
    scores={}
    for ranked in rankings:
        for pos,ident in enumerate(ranked,1):scores[ident]=scores.get(ident,0)+1/(60+pos)
    return scores

def lookup(db,q,wild):
    if wild:raise ValueError('通配符检索已停用')
    terms=q.split()
    terms=[w.strip() for w in terms if chars(w)]
    if not terms:raise ValueError('请至少输入一个汉字、字母或数字')
    def match(words):
        expr=' AND '.join('"'+chars(term)+'"' for term in words)
        sql='SELECT rowid,bm25(idx,7,1) FROM idx WHERE idx MATCH ?'
        args=[expr]
        return {ident:-score for ident,score in db.execute(sql,args)}
    scores=match(terms)
    if not scores and len(terms)==1:
        split=[w for w in jieba.cut(q) if len(w)>1 and chars(w)]
        if len(split)>1:terms=split;scores=match(split)
    return scores,terms

class Catalog:
    def __init__(self):
        self.meta={}
        self.words=Counter()
        self.sources=Counter()
        self.live=Counter()
        self.stamps={}
        vectors=[]
        with closing(connect()) as db:
            for row in db.execute('SELECT id,title,source,published,category,origin,image,tags,views,vector FROM docs ORDER BY id'):
                d=dict(row)
                vectors.append(np.frombuffer(d.pop('vector'),dtype='float16'))
                ident=d['id']
                self.meta[ident]=d
                self.stamps[ident]=dt.datetime.fromisoformat(d['published']).timestamp()
                self.words.update(d['tags'].split())
                self.sources[d['source']]+=1
                if d['origin']=='live':self.live[d['source']]+=1
        self.vectors=np.array(vectors,dtype='float32')
        self.ids=list(self.meta)
        self.positions={k:i for i,k in enumerate(self.ids)}
        self.recent=sorted(self.ids,key=self.stamps.get,reverse=True)
        self.popular=[word for word,_ in self.words.most_common()]
        self.clusters={}
        latest=self.recent[:800]
        mat=self.vectors[[self.positions[k] for k in latest]]
        neighbors=mat@mat.T
        for i,k in enumerate(latest):
            self.clusters[k]=int((neighbors[i]>.79).sum())-1
        self.latest=latest
        self.similarities=neighbors
        self.headlines=[self.meta[i]['title'] for i in self.recent]
    def heat(self,k,now):
        hours=max(0,(now-self.stamps[k])/3600)
        return round((100+18*math.log1p(self.clusters.get(k,0))+12*math.log1p(self.meta[k]['views']))/(1+hours/18)**1.2,3)
    def recommend(self,ids,skip=(),n=7):
        words=Counter(w for i in ids for w in self.meta[i]['tags'].split() if w not in skip and len(w)<=10)
        return [w for w,_ in words.most_common(n)]
    def hot(self):
        now=time.time()
        social=[i for i,k in enumerate(self.latest) if self.meta[k]['category']=='社会' and self.meta[k]['origin']=='live']
        order=sorted(social,key=lambda i:self.heat(self.latest[i],now),reverse=True)
        chosen=[]
        for i in order:
            if all(self.similarities[i,j]<.81 for j in chosen):chosen.append(i)
            if len(chosen)==10:break
        return [dict(id=self.latest[i],title=self.meta[self.latest[i]]['title'],heat=self.heat(self.latest[i],now)) for i in chosen]
    def suggest(self,q):
        if not q:return []
        q=q.lower()
        words=[w for w in self.popular if w.lower().startswith(q) and w.lower()!=q][:4]
        for title in self.headlines:
            if q in title.lower():words.append(title)
            if len(words)>=7:break
        return words
    def search(self,args,limit=10):
        start=time.perf_counter()
        now=time.time()
        q=args.get('q','').strip()
        mode=args.get('mode','hybrid')
        if mode not in ('keyword','semantic','hybrid'):raise ValueError('不支持该检索方式')
        if len(q)>100:raise ValueError('查询不能超过 100 字')
        page=max(1,int(args.get('page') or 1))
        source=args.get('source','')
        cat=args.get('cat','')
        days=int(args.get('days') or 0)
        sort=args.get('sort','relevance')
        def allowed(k):
            d=self.meta[k]
            return (not source or d['source']==source) and (not cat or d['category']==cat) and (not days or self.stamps[k]>=now-days*86400)
        terms=[];scores={};seed='';semantic=False
        with closing(connect()) as db:
            if q and mode=='hybrid' and not args.get('similar'):
                lexical,terms=lookup(db,q,False)
                lex=sorted((k for k in lexical if k in self.meta and allowed(k)),key=lambda k:(-lexical[k],-self.stamps[k],k))[:100]
                sim=self.vectors@query_vector(q)
                dense=[self.ids[j] for j in np.argsort(-sim) if allowed(self.ids[j])][:100]
                scores=fuse_rankings(lex,dense)
                ids=sorted(scores,key=lambda k:(-scores[k],k))[:200]
                if not terms:terms=[w for w in jieba.cut(q) if len(w)>1]
            elif args.get('similar') or (q and mode=='semantic'):
                similar=int(args.get('similar') or 0)
                if similar:
                    if similar not in self.meta:raise ValueError('没有找到这篇新闻')
                    seed=self.meta[similar]['title']
                    vector=self.vectors[self.positions[similar]]
                else:vector=query_vector(q)
                semantic=True
                sim=self.vectors@vector
                ids=[self.ids[j] for j in np.argsort(-sim) if self.ids[j]!=similar and allowed(self.ids[j])][:60 if similar else 200]
                scores={i:float(sim[self.positions[i]]) for i in ids}
                terms=[w for w in jieba.cut(q) if len(w)>1]
            elif q:
                scores,terms=lookup(db,q,False)
                ids=[k for k in scores if k in self.meta and allowed(k)]
                ids.sort(key=lambda k:(scores[k],self.stamps[k]),reverse=True)
            elif 'saved' in args:
                ids=[int(k) for k in args['saved'].split(',') if k.isdigit() and int(k) in self.meta and allowed(int(k))]
            else:
                ids=[k for k in self.recent if allowed(k)]
                # Diversify the top stories by topic and publisher.
                pool=ids[:120]
                pool.sort(key=lambda k:(bool(self.meta[k]['image']),self.heat(k,now)),reverse=True)
                chosen=[];cats=Counter();sources=Counter()
                while pool and len(chosen)<12:
                    def priority(k):
                        d=self.meta[k]
                        return (50 if d['image'] else 0)+min(self.heat(k,now),110)-cats[d['category']]*20-sources[d['source']]*9-(len(d['title'])>40)*14
                    k=max(pool,key=priority)
                    chosen.append(k);pool.remove(k)
                    cats[self.meta[k]['category']]+=1;sources[self.meta[k]['source']]+=1
                ids=chosen+[i for i in ids if i not in chosen]
            related=self.recommend(ids[:40],set(terms+[q]))
            if sort=='time':ids.sort(key=self.stamps.get,reverse=True)
            if sort=='heat':ids.sort(key=lambda k:self.heat(k,now),reverse=True)
            total=len(ids);items=[]
            for k in ids[(page-1)*limit:page*limit]:
                d=self.meta[k]
                body=db.execute('SELECT body FROM docs WHERE id=?',(k,)).fetchone()[0]
                items.append(dict(d,snippet=excerpt(body,terms),heat=self.heat(k,now),
                    cosine=round(scores[k],3) if semantic else None,rank_score=scores.get(k)))
        return dict(items=items,total=total,page=page,terms=terms,related=related,seed=seed,ms=round((time.perf_counter()-start)*1000,1))

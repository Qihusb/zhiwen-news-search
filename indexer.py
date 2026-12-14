"""SQLite and BGE indexing. All times use the local China time zone."""
import gzip,json,re,sqlite3,logging,time,warnings
from pathlib import Path
from functools import lru_cache
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
with warnings.catch_warnings():
    warnings.simplefilter('ignore')
    import jieba
jieba.setLogLevel(logging.ERROR)
DB=Path('data/news.db')
def connect():
    db=sqlite3.connect(DB,timeout=20)
    db.row_factory=sqlite3.Row
    db.execute('pragma cache_size=-64000')
    return db

def init(db):
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS docs(
    id INTEGER PRIMARY KEY, url TEXT UNIQUE, title TEXT UNIQUE, body TEXT NOT NULL,
    source TEXT, published TEXT, category TEXT, origin TEXT, image TEXT, tags TEXT, vector BLOB, views INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS recent ON docs(published DESC);
    CREATE VIRTUAL TABLE IF NOT EXISTS idx USING fts5(title,body,content='',tokenize='unicode61');
    """)
@lru_cache(maxsize=1)
def model():
    tok=Tokenizer.from_file('models/tokenizer.json')
    tok.enable_truncation(max_length=96)
    tok.enable_padding()
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=8
    return tok,ort.InferenceSession('models/bge.onnx',opt,providers=['CPUExecutionProvider'])

def encode(strings):
    tok,sess=model()
    batch=tok.encode_batch(strings)
    inputs={key:np.array([getattr(item,attr) for item in batch],dtype=np.int64)
            for key,attr in [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')]}
    vec=sess.run(None,inputs)[0][:,0,:]
    return vec/np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-9)

def chars(text):
    return ' '.join(re.findall(r'[^\W_]',text.lower()))

def category(d):
    s=d['source']; u=d['url']; t=d['title']
    if 'society.people' in u or '/sh/' in u or '/jk/' in u or '/local/' in u:return '社会'
    if '/sports/' in u or '/ty/' in u or re.search('联赛|世界杯|网球|冠军|女排|乒乓|男篮|国足|奥运',t):return '体育'
    if re.search('地震|降雪|交通|教育|雨雪|低温|寒潮|救援|民生|社保|医保|急救|救灾|大雾|冰冻|震区|震中|天气|养老|毕业生|医院|预警|气象|灾区|公积金|开学|公交',t):return '社会'
    if '/gj/' in u or '/world/' in u or 'world.people' in u:return '国际'
    if '/cul/' in u or '/yl/' in u or d['source']=='3DM' or re.search('非遗|电影|电视剧|文旅|文化|演唱会|博物馆',t):return '文娱'
    if re.search('航天|航母|机器人|算力|芯片|人工智能|大模型|卫星|AI|量子|科技|技术|火箭',t,re.I):return '科技'
    if s in ['同花顺','财联社','第一财经'] or re.search('经济|市场|银行|金融|通胀|贸易|消费|外贸|股价|涨停|证券|基金|融资',t) or '/cj/' in u:return '财经'
    return '科技' if s in ('cnBeta','Solidot','InfoQ','199IT','爱范儿','AIbase') else '要闻'

STOP=set('发布 表示 一个 这些 如何 今年 今日 可能 这个 最新 可以 首次 将于 成为 已经 进行 推出 超过 最大 持续 最新消息 实现 公司 我们 提升 正式 自己 中国 记者 宣布 首个 全国 带来 支持 发现 全新 通过 发展 相关 成功 使用 现场 有望 亿元 美元 进入 其中 目前 最高 开始 计划 提供 价格 还有 对于 时间 回应 未来'.split())
def tags(title):
    return ' '.join(dict.fromkeys(w for w in jieba.cut(title) if 2<=len(w)<=16 and w not in STOP and re.search('[一-龥a-zA-Z]',w) and not re.fullmatch(r'\d+年',w)))

def insert(db,docs):
    added=0
    for i in range(0,len(docs),48):
        group=docs[i:i+48]
        vs=encode([d['title']+'。'+d['body'][:110] for d in group])
        for doc,v in zip(group,vs):
            title=doc['title']
            row=db.execute('INSERT OR IGNORE INTO docs(url,title,body,source,published,category,origin,image,tags,vector) VALUES(?,?,?,?,?,?,?,?,?,?)',
                (doc['url'],title,doc['body'],doc['source'],doc['published'],category(doc),doc['origin'],doc.get('image',''),tags(title),v.astype('float16').tobytes()))
            if row.rowcount:
                db.execute('INSERT INTO idx(rowid,title,body) VALUES(?,?,?)',(row.lastrowid,chars(title),chars(doc['body'])))
                added+=1
        if i%2400==0 and i:print(i,'indexed',flush=True)
    db.commit()
    return added

def build():
    start=time.time()
    db=connect()
    init(db)
    existing={r[0] for r in db.execute('SELECT url FROM docs')}
    src=Path('data/live.json')
    live=json.loads(src.read_text(encoding='utf8')) if src.exists() else []
    with gzip.open('data/archive.jsonl.gz','rt',encoding='utf8') as archive:
        docs=[]
        docs.extend(x for x in map(json.loads,archive) if x['url'] not in existing)
    docs.extend(x for x in live if x['url'] not in existing)
    print(len(docs),'documents to index')
    print(insert(db,docs),'added in',round(time.time()-start,1),'s')
    db.execute("INSERT INTO idx(idx) VALUES('optimize')")
    db.commit()
    db.close()
if __name__=='__main__':build()

"""Freeze a SQLite snapshot and produce an anonymized top-5 assessment pool."""
import csv, hashlib, json, random, sqlite3, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import indexer
import search
import numpy as np

DB = HERE / 'snapshot.db'
if DB.exists():
    raise SystemExit('snapshot.db already exists; preserve the existing snapshot. Use a fresh experiment directory for a new run.')
src = sqlite3.connect(f'file:{(ROOT / "data/news.db").as_posix()}?mode=ro', uri=True)
dst = sqlite3.connect(DB)
with dst:
    src.backup(dst)
src.close(); dst.close()
indexer.DB = DB
catalog = search.Catalog()
queries = json.loads((HERE / 'queries.json').read_text(encoding='utf-8'))
db = indexer.connect()
rankings = {}
rows = []
for item in queries:
    qid, q = item['id'], item['query']
    scores, _ = search.lookup(db, q, False)
    # Mirror production's score and publication-time tie break.
    lexical = sorted((i for i in scores if i in catalog.meta), key=lambda i:(scores[i],catalog.stamps[i]), reverse=True)[:50]
    vector = search.query_vector(q)
    similarity = catalog.vectors @ vector
    dense = [catalog.ids[j] for j in np.argsort(-similarity)[:50]]
    fused = {}
    for ranked in (lexical, dense):
        for pos, ident in enumerate(ranked, 1):
            fused[ident] = fused.get(ident, 0) + 1/(60+pos)
    hybrid = sorted(fused, key=lambda i:(-fused[i], i))[:50]
    rankings[qid] = {'bm25': lexical, 'dense': dense, 'hybrid': hybrid}
    pool = sorted(set(lexical[:5] + dense[:5] + hybrid[:5]))
    random.Random('assessment-'+qid).shuffle(pool)
    for ident in pool:
        doc = db.execute('SELECT title,body,source,published,url FROM docs WHERE id=?',(ident,)).fetchone()
        rows.append({'query_id':qid, 'query':q, 'criteria':item['criteria'], 'doc_id':ident,
                     'title':doc['title'], 'source':doc['source'], 'published':doc['published'],
                     'body':doc['body'], 'url':doc['url'], 'relevance':''})
    print(qid, len(pool), 'pooled documents', flush=True)
db.close()
(HERE/'rankings.json').write_text(json.dumps(rankings, ensure_ascii=False, indent=2),encoding='utf-8')
with (HERE/'judgments.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
h=hashlib.sha256()
with DB.open('rb') as f:
    for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
meta={'doc_count':len(catalog.ids),'snapshot_sha256':h.hexdigest(),'pool_depth':5,'fusion_depth':50,'rrf_k':60,'created_local':time.strftime('%Y-%m-%d %H:%M:%S')}
(HERE/'snapshot.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(meta,ensure_ascii=False),flush=True)

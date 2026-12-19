"""Read-only regression: verify snapshot hash, labels, and re-run each retrieval."""
import csv,hashlib,json,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import indexer,search
snapshot=HERE/'snapshot.db'
sha=hashlib.sha256()
with snapshot.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024),b''):sha.update(b)
meta=json.loads((HERE/'snapshot.json').read_text(encoding='utf-8'))
assert sha.hexdigest()==meta['snapshot_sha256'],'snapshot hash mismatch'
indexer.DB=snapshot
catalog=search.Catalog(); db=indexer.connect()
assert len(catalog.ids)==meta['doc_count']
queries=json.loads((HERE/'queries.json').read_text(encoding='utf-8'))
expected=json.loads((HERE/'rankings.json').read_text(encoding='utf-8'))
with (HERE/'judgments.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
labels={(r['query_id'],int(r['doc_id'])) for r in rows}
assert len(labels)==len(rows) and all(r['relevance'] in ('0','1') for r in rows)
for q in queries:
    qid=q['id']; scores,_=search.lookup(db,q['query'],False)
    bm=sorted((i for i in scores if i in catalog.meta),key=lambda i:(scores[i],catalog.stamps[i]),reverse=True)[:50]
    scores2=catalog.vectors@search.query_vector(q['query'])
    dense=[catalog.ids[j] for j in np.argsort(-scores2)[:50]]
    fused={}
    for ranking in (bm,dense):
        for pos,ident in enumerate(ranking,1):fused[ident]=fused.get(ident,0)+1/(60+pos)
    hybrid=sorted(fused,key=lambda i:(-fused[i],i))[:50]
    for method,actual in [('bm25',bm),('dense',dense),('hybrid',hybrid)]:
        assert actual==expected[qid][method],f'{qid} {method} ranking changed'
        assert all((qid,i) in labels for i in actual[:5])
    print(qid,'PASS')
db.close()
print('Snapshot, 24 rankings and label coverage: PASS')

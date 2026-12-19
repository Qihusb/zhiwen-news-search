"""Single-assessor relevance decisions; 0=not sufficiently relevant, 1=relevant."""
import csv
from pathlib import Path

HERE=Path(__file__).resolve().parent
# Each pooled title and text was examined by the AI assistant against queries.json.
# Only the explicit negative set is listed; remaining pooled records are positive.
negative={
 'q01':{33469},
 'q02':{23453,10020},
 'q03':{22613,26972,16911,20356},
 'q04':{2664,21269},
 'q05':{15058,16435},
 'q06':{26575,22762,31381,16652,4424},
 'q07':{22417,29120},
 'q08':set(),
}
path=HERE/'judgments.csv'
with path.open(encoding='utf-8-sig',newline='') as f:
    reader=csv.DictReader(f); fields=reader.fieldnames; rows=list(reader)
seen={q:set() for q in negative}
for r in rows:
    q=r['query_id']; doc=int(r['doc_id']); seen[q].add(doc)
    r['relevance']='0' if doc in negative[q] else '1'
for q in negative:
    assert negative[q] <= seen[q], (q,negative[q]-seen[q])
with path.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
print('Labeled',len(rows),'query-document pairs')

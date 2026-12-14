"""Import Chinese news from the public daily RSS archive. Keep publisher URLs and dates."""
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
import html, json, re, requests, time, gzip
from urllib.parse import urlsplit
from pathlib import Path
from datetime import timezone, timedelta

SITES={'www.cnbeta.com.tw':'cnBeta','www.solidot.org':'Solidot','news.10jqka.com.cn':'同花顺','www.3dmgame.com':'3DM','www.199it.com':'199IT','www.infoq.cn':'InfoQ','www.ifanr.com':'爱范儿','www.yicai.com':'第一财经','api3.cls.cn':'财联社','top.aibase.com':'AIbase'}
DS='feilongfl/ChineseNewsSummaryDaily'
ZONE=timezone(timedelta(hours=8))
def collect(name):
    for i in range(3):
        try:
            r=requests.get(f'https://huggingface.co/datasets/{DS}/resolve/main/{name}',timeout=40)
            r.raise_for_status()
            result=[]
            for line in r.content.splitlines():
                if not line.strip(): continue
                item=json.loads(line)
                url=item.get('link') or ''
                source=SITES.get(urlsplit(url).hostname)
                if not source or not url.startswith(('https://','http://')):continue
                try: date=parsedate_to_datetime(item['pubDate']).astimezone(ZONE).strftime('%Y-%m-%d %H:%M:%S')
                except (ValueError, TypeError, KeyError):continue
                title=html.unescape(item['title']).strip()
                body=re.sub(r'(?i)<(?:br|/p|/div)\b[^>]*>','\n', item.get('description') or '')
                body=html.unescape(re.sub(r'<[^>]+>','',body))
                body='\n'.join(re.sub(r'\s+',' ',p.strip()) for p in body.splitlines() if p.strip())
                if len(re.findall('[一-龥]',body))<125 or len(title)<6 or not re.search('[一-龥]',title):continue
                if not '2025-01'<=date[:7]<='2026-12':continue
                result.append(dict(url=url,source=source,title=title,body=body,published=date,origin='archive'))
            return result
        except Exception as e:
            print(name,str(e)[:90],flush=True);time.sleep(2**i)
    return []

if __name__=='__main__':
    files=sorted([x['rfilename'] for x in requests.get('https://huggingface.co/api/datasets/'+DS,timeout=30).json()['siblings'] if x['rfilename'].endswith('.jsonl') and x['rfilename']<'2026-08-01'],reverse=True)
    seen=set()
    Path('data').mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool,gzip.open('data/archive.jsonl.gz.part','wt',encoding='utf8') as out:
        for idx in range(0,len(files),10):
            for rows in pool.map(collect,files[idx:idx+10]):
                for d in rows:
                    if d['url'] in seen or d['title'] in seen or d['body'][:160] in seen:continue
                    seen.update((d['url'],d['title'],d['body'][:160]))
                    out.write(json.dumps(d,ensure_ascii=False)+'\n')
            print(files[idx],len(seen)//3,flush=True)
            if len(seen)>=32000*3:break
    if len(seen)<30000*3:
        raise RuntimeError('未获取到 3 万篇新闻，请检查网络后重试。')
    Path('data/archive.jsonl.gz.part').replace('data/archive.jsonl.gz')

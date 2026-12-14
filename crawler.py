"""Four allow-listed Chinese news sites. One worker per site with a request delay."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib, json, re, time
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import requests
from bs4 import BeautifulSoup
from PIL import Image,ImageOps

SITES={
 '人民网':(['http://society.people.com.cn/','http://finance.people.com.cn/','http://world.people.com.cn/'],r'/n1/\d{4}/\d{4}/c\d+-\d+.html','#rm_txt_zw, .rm_txt_con'),
 '中国新闻网':(['https://www.chinanews.com.cn/society/','https://www.chinanews.com.cn/scroll-news/news1.html','https://www.chinanews.com.cn/scroll-news/news2.html'],r'/\w+/\d{4}/\d\d-\d\d/\d+\.shtml','.left_zw'),
 '新华网':(['https://www.news.cn/','https://www.news.cn/sports/','https://www.news.cn/local/'],r'/.+/\d{8}/\w+/c\.html','#detailContent'),
 'cnBeta':(['https://www.cnbeta.com.tw/'],r'/articles/\w+/\d+\.htm','.cnbeta-article-body')
}
IMG=Path('static/images')
def fetch(session,url):
    res=session.get(url,timeout=(4,9),allow_redirects=False)
    if res.status_code!=200:raise ValueError(str(res.status_code))
    return BeautifulSoup(res.content,'lxml',from_encoding='utf-8')

def thumbnail(session,page,root):
    for el in root.select('img[src]'):
        addr=urljoin(page,el['src'])
        host=urlsplit(addr).hostname or ''
        if not (re.search(r'(^|\.)(people\.com\.cn|chinanews\.com(\.cn)?|news\.cn|xinhuanet\.com|cnbetacdn\.com)$',host)
                and urlsplit(addr).scheme in ('http','https')):continue
        if re.search('ad2008|/topics/|logo|icon|qrcode|/ad/|\\.gif',addr,re.I):continue
        try:
            with session.get(addr,stream=True,allow_redirects=False,timeout=6) as res:
                if res.status_code!=200:continue
                buf=res.raw.read(6000000)
            img=Image.open(BytesIO(buf))
            if min(img.size)<210 or img.width<img.height*0.85 or img.width*img.height>30_000_000:continue
            key=hashlib.sha1(buf).hexdigest()[:18]+'.jpg'
            if key in ('e73c6081dd5e4d46c3.jpg','c2c9f1d2a4b1558afd.jpg'):continue
            ImageOps.fit(img.convert('RGB'),(560,354)).save(IMG/key,quality=86)
            return key
        except Exception:continue
    return ''

def extract(session,source,url):
    soup=fetch(session,url)
    root=soup.select_one(SITES[source][2])
    if not root:return
    heads=[t.get_text(strip=True) for t in soup.select('h1') if t.get_text(strip=True)]
    title=heads[-1] if heads else soup.title.get_text(strip=True).split('-新华网')[0]
    title=re.sub(r'\s+',' ',title).strip()
    parts=[]
    for p in root.select('p'):
        val=re.sub(r'\s+',' ',p.get_text(strip=True)).strip()
        if val and not val.startswith(('责任编辑','编辑：','【编辑','点击进入','免责声明','分享至')) and val not in parts:parts.append(val)
    body='\n'.join(parts)
    dt=re.search(r'(20\d\d)[年-](\d\d?)[月-](\d\d?)日?\s*(\d\d?):(\d\d)(?::(\d\d))?',soup.get_text(' ',strip=True))
    if len(body)<85 or not dt or len(title)<4:return
    published=datetime(*(int(x or 0) for x in dt.groups()))
    if published>datetime.now()+timedelta(minutes=10) or published<datetime.now()-timedelta(days=35):return
    return dict(url=url,source=source,title=title,published=published.isoformat(' '),body=body,
                image=thumbnail(session,url,root),origin='live')

def crawl(known,limit=26):
    IMG.mkdir(parents=True,exist_ok=True)
    def site(name):
        pages,pattern,_=SITES[name]
        session=requests.Session()
        session.headers['User-Agent']='NewsReader/1.0 (educational news index)'
        batches=[];errors=[];articles=[]
        for page in pages:
            try:
                links={}
                for a in fetch(session,page).select('a[href]'):
                    url=urljoin(page,a['href']).split('?')[0].split('#')[0]
                    u=urlsplit(url)
                    if u.hostname==urlsplit(page).hostname and u.scheme in ('https','http') and re.fullmatch(pattern,u.path) and url not in known:
                        links[url]=1
                batches.append(list(links))
            except Exception as exc:errors.append(str(exc)[:105])
            time.sleep(.55)
        from itertools import zip_longest
        urls=dict.fromkeys(url for row in zip_longest(*batches) for url in row if url)
        if name=='cnBeta':urls=sorted(urls,reverse=True)
        for url in list(urls)[:limit*2]:
            try:
                doc=extract(session,name,url)
                if doc:articles.append(doc)
            except Exception as exc:errors.append(str(exc)[:105])
            if len(articles)>=limit:break
            time.sleep(.65)
        print(name,len(articles),'/',len(urls),errors[:2],flush=True)
        return articles,dict(site=name,found=len(urls),extracted=len(articles),errors=len(errors),reason=errors[:1])
    with ThreadPoolExecutor(4) as pool:
        results=list(pool.map(site,SITES))
    return [a for articles,_ in results for a in articles],[log for _,log in results]

if __name__=='__main__':
    data,stats=crawl(set(),55)
    Path('data/live.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    Path('data/last.json').write_text(json.dumps(dict(time=datetime.now().isoformat(' ','seconds'),sites=stats),ensure_ascii=False),encoding='utf8')

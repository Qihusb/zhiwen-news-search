'use strict'
const $=id=>document.getElementById(id)
const paths={
search:'M20.5 20.5 16 16 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
db:'M3 6a9 3.5 0 1 0 18 0 9 3.5 0 1 0-18 0 M3 6v12a9 3.5 0 0 0 18 0V6 M3 12a9 3.5 0 0 0 18 0',
stars:'M10 3Q11 11 19 12Q11 13 10 21Q9 13 1 12Q9 11 10 3ZM19 2v6m-3-3h6M19 16v5m-2.5-2.5h5',
text:'M4 8V5h16v3M12 5v14M8 19h8',
wild:'M12 3v18M4.2 7.5l15.6 9m0-9-15.6 9',
fire:'M12 22C2 22 1 13 7 7Q7 11 9 11Q13 8 11 1C22 8 25 19 15 22Q18 18 12 13Q12 16 10 17Q9 20 12 22Z',
save:'M5 4Q5 3 7 3H17Q19 3 19 5V21L12 16L5 21Z',
help:'M22 12a10 10 0 1 0-20 0 10 10 0 1 0 20 0M9 9a3 3 0 1 1 4 2.8q-1 .3-1 2.2M12 17h.01',
close:'M6 6L18 18M18 6L6 18',
similar:'M8 8h13v13H8ZM16 5V3H3V16H5',
refresh:'M20 10a8.2 8.2 0 0 0-14-4L3 9M3 4v5h5M4 14a8.2 8.2 0 0 0 14 4l3-3M21 20v-5h-5',
clock:'M22 12a10 10 0 1 0-20 0 10 10 0 1 0 20 0M12 6v6l4 2',
settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19',
arrow:'M4 12H20M14 6L20 12L14 18'
}
function icon(k,fill=false){return '<i><svg viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="'+(fill||k==='fire'?'currentColor':'none')+'"><path d="'+paths[k]+'"/></svg></i>'}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon))
const esc=s=>String(s??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]))
const num=x=>Number(x).toLocaleString('en-US')
const read=k=>JSON.parse(localStorage.getItem(k)||'[]')
const write=(k,v)=>localStorage.setItem(k,JSON.stringify(v))
let stats,mode='hybrid',view={},version=0,detail=0,toastTimer,selected=-1,jobTimer,dropTimer,askToken=0
let evidenceRefs=[]
const overviewCache=new Map()
const selectedModel=()=>localStorage.getItem('news_ai_model')==='local'?'local':'deepseek'
const modelLabel=()=>selectedModel()==='local'?'Qwen2.5-1.5B-Instruct（本地）':'DeepSeek Flash（API）'
const saved=()=>read('saved')
const modes={keyword:'输入关键词，搜索你关心的新闻',semantic:'用一句话描述你想了解的事，如 未来如何养老',hybrid:'输入关键词或问题，搜索相关新闻'}
const categories=['','要闻','社会','科技','财经','国际','体育','文娱']
async function api(url,body){
 const res=await fetch('/api/'+url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 if(res.status===404&&(url==='models'||url==='chat'))throw Error('当前后台版本较旧，请重新运行 start.cmd，并打开启动窗口显示的新地址。')
 let data;try{data=await res.json()}catch(e){throw Error('服务返回异常，请重新启动知闻后重试。')}
 if(!res.ok)throw Error(data.error||'请求失败，请重试')
 return data
}
function toast(s){
 $('toast').textContent=s;$('toast').hidden=false;clearTimeout(toastTimer)
 toastTimer=setTimeout(()=>$('toast').hidden=true,2100)
}
function go(x){
 const h='#'+new URLSearchParams(x)
 if(location.hash===h)render()
 else location.hash=h
}
function setMode(m){
 mode=m in modes?m:'hybrid'
 document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode))
 $('query').placeholder=modes[mode]
}
function run(q,chosen=mode){
 q=q.trim()
 if(!q){$('query').focus();return}
 overviewCache.clear()
 write('recent',[q,...read('recent').filter(t=>t!==q)].slice(0,9))
 $('suggestions').hidden=true
 go({q,mode:chosen,tab:'home'})
}
function historyBox(){
 const recent=read('recent')
 $('history').innerHTML=recent.length?'<div class="panelTitle">'+icon('clock')+'<strong>最近搜索</strong><button id="clear" style="margin-left:auto">清空</button></div><div class="chips">'+chips(recent)+'</div>':''
}
function chips(words){return words.map(w=>'<button data-term="'+esc(w)+'">'+esc(w)+'</button>').join('')}
function highlight(text,words){
 let safe=words.filter(Boolean).map(w=>w.replace(/[.*+?^$()|[\]\\]/g,'\\$&'))
 if(!safe.length)return esc(text)
 return text.split(new RegExp('('+safe.join('|')+')','ig')).map((s,i)=>i%2?'<mark>'+esc(s)+'</mark>':esc(s)).join('')
}
function timeLabel(t){
 const min=Math.floor((Date.now()-new Date(t.replace(' ','T')+'+08:00'))/60000)
 return min<1?'刚刚':min<60?min+'分钟前':min<1440?Math.floor(min/60)+'小时前':t.substring(0,10)
}
function bookmark(id){
 let on=saved().includes(id)
 return '<button class="mark '+(on?'active':'')+'" aria-label="'+(on?'取消收藏':'收藏')+'" title="'+(on?'取消收藏':'收藏')+'" data-save="'+id+'">'+icon('save',on)+'</button>'
}
function articleCard(d,terms){
 let picture=d.image?'<button class="picture" data-id="'+d.id+'" aria-label="阅读新闻"><img src="/static/images/'+esc(d.image)+'" alt="" loading="lazy"></button>':''
 let score=d.cosine!=null?'相似度 '+d.cosine.toFixed(3):view.sort==='heat'?'热度 '+d.heat:''
 return '<article class="news">'+picture+'<div class="story"><button class="headline" data-id="'+d.id+'">'+highlight(d.title,terms)+'</button><p>'+highlight(d.snippet,terms)+'</p><div class="meta"><span class="tag">'+esc(d.category)+'</span><span>'+esc(d.source)+'</span><time title="'+d.published+'">'+timeLabel(d.published)+'</time><span class="score">'+score+'</span><div class="actions"><button data-similar="'+d.id+'">'+icon('similar')+'相似新闻</button><button data-ask="'+d.id+'">'+icon('stars')+'问答</button>'+bookmark(d.id)+'</div></div></div></article>'
}
async function loadStats(){
 stats=await api('stats')
 $('trends').innerHTML='<span>'+icon('fire')+'热搜</span>'+chips(stats.trending)
 $('hot').innerHTML=stats.hot.map((d,i)=>'<button data-id="'+d.id+'" title="'+esc(d.title)+' · 热度 '+d.heat+'"><em>'+(i+1)+'</em><span>'+esc(d.title)+'</span></button>').join('')
 const t=stats.update.time||stats.last
 $('updated').textContent=t.slice(5,10)+' '+t.slice(11,16)+' 更新'
 $('openData').title='已收录 '+num(stats.count)+' 篇新闻'
 $('openData').setAttribute('aria-label','数据中心')
}
function filters(){
 function select(k,opts){
  return '<select aria-label="'+opts[0][1]+'" id="'+k+'">'+opts.map(([v,t])=>'<option value="'+esc(v)+'" '+(v===view[k]?'selected':'')+'>'+esc(t)+'</option>').join('')+'</select>'
 }
 $('filters').innerHTML='<div class="tools">'+['相关度','最新发布','热度'].map((s,i)=>{
  let k=['relevance','time','heat'][i]
  return '<button data-sort="'+k+'" class="'+((view.sort||'relevance')===k?'active':'')+'">'+s+'</button>'
 }).join('')+'<div class="selects">'+select('days',[['','全部时间'],['1','24 小时内'],['7','近一周'],['30','近一个月'],['180','近半年']])+select('source',[['','全部来源'],...Object.keys(stats.sources).map(x=>[x,x])])+'</div></div>'
 for(let k of ['days','source'])$(k).onchange=()=>go({...view,[k]:$(k).value,page:1})
}
function pages(r){
 const n=Math.ceil(r.total/10),p=r.page
 if(n<=1)return ''
 const button=(k,t)=>'<button class="'+(k===p?'active':'')+'" data-page="'+k+'">'+t+'</button>'
 let html=p>1?button(p-1,'上一页'):''
 let a=Math.max(1,Math.min(p-2,n-4))
 for(let j=a;j<=Math.min(n,a+4);j++)html+=button(j,j)
 if(a+4<n)html+='…'+button(n,n)
 return html+(p<n?button(p+1,'下一页'):'')
}
async function overview(items,token){
 const el=$('summary')
 el.hidden=false
 evidenceRefs=[]
 el.innerHTML='<div class="row"><h3>'+icon('stars')+' AI 综合回答</h3><small>'+esc(modelLabel())+'</small></div><p class="evidenceIntro">正在筛选前 100 条候选报道…</p><div class="answer">正在选择相关报道并整理回答，可能需要一些时间…</div>'
 try{
  const payload={question:view.q,model:selectedModel(),mode,source:view.source||'',days:view.days||'',cat:view.cat||''}
  const cacheKey=JSON.stringify(payload)
  if(!overviewCache.has(cacheKey))overviewCache.set(cacheKey,api('overview',payload).catch(e=>{overviewCache.delete(cacheKey);throw e}))
  let r=await overviewCache.get(cacheKey)
  if(token!==version)return
  evidenceRefs=[]
  el.querySelector('.evidenceIntro').textContent='从 '+r.candidate_count+' 条候选中筛选 '+r.source_count+' 篇报道，阅读'+(payload.model==='local'?'正文片段':'已保存正文')+'生成回答'
  if((r.claims||[]).length){
   const claims=r.claims.map(claim=>{
    const refs=claim.evidence.map(e=>{const i=evidenceRefs.push(e)-1;return '<button class="citation" data-evidence="'+i+'" aria-label="查看来源 '+(i+1)+'：'+esc(e.title)+'">'+(i+1)+'</button>'}).join('')
    const lead=claim.kind==='lead'
    return '<li'+(lead?' class="answerLead"':'')+'>'+(lead?'<span class="leadLabel">核心要点</span>':(claim.heading?'<strong class="claimHeading">'+esc(claim.heading)+'：</strong>':''))+esc(claim.text)+' '+refs+'</li>'
   }).join('')
   const sources=evidenceRefs.map((e,i)=>'<li><button class="sourceItem" data-evidence="'+i+'"><span class="sourceIndex">'+(i+1)+'</span><span><strong>'+esc(e.title)+'</strong><small>'+esc(e.source)+' · '+esc(e.published.slice(0,10))+'</small></span></button></li>').join('')
   el.querySelector('.answer').innerHTML='<p class="evidenceNotice">AI 根据报道整理，点击引用可定位原文。</p><ol class="evidenceClaims">'+claims+'</ol><details class="evidenceSources"><summary>查看引用来源 <span>'+evidenceRefs.length+'</span></summary><ol>'+sources+'</ol></details>'
  }else el.querySelector('.answer').textContent=r.answer
 }catch(e){if(token===version)el.querySelector('.answer').textContent=e.message}
}
async function render(){
 const token=++version
 $('modal').close();$('suggestions').hidden=true;$('summary').hidden=true
 view=Object.fromEntries(new URLSearchParams(location.hash.slice(1)))
 if(location.hash==='#chat'){
  view={tab:'chat'};$('hero').hidden=true;document.querySelector('main.grid').hidden=true;$('chatWorkspace').hidden=false
  $('homeNav').classList.remove('active');$('savedNav').classList.remove('active');$('chatNav').classList.add('active')
  $('jumpHot').hidden=true;renderChat();return
 }
 $('chatWorkspace').hidden=true;document.querySelector('main.grid').hidden=false;$('chatNav').classList.remove('active');$('jumpHot').hidden=false
 if(location.hash==='#ai')view={tab:'home'}
 if(location.hash==='#saved')view={tab:'saved'}
 const fav=view.tab==='saved',searching=view.q||view.similar,ai=!!view.q&&!fav&&$('aiEnabled').checked
 for(let tab of ['home','saved'])$(tab+'Nav').classList.toggle('active',tab===(fav?'saved':'home'))
 $('ranking').hidden=ai
 $('hero').hidden=fav
 setMode(view.mode||'hybrid')
 $('query').value=view.q||''
 $('related').hidden=true;$('list').innerHTML='<div class="empty">正在检索…</div>'
 $('filters').innerHTML=$('pagination').innerHTML=$('tabs').innerHTML=''
 historyBox()
 const opts={...view,mode}
 if(fav)opts.saved=saved().join(',')
 try{
  if(!stats||!searching&&!fav)await loadStats()
  const r=await api('search?'+new URLSearchParams(opts))
  if(token!==version)return
  if(searching){
   $('tabs').innerHTML='<h2>'+(r.seed?'相似新闻':'搜索结果')+'</h2><small>'+((mode==='semantic'||mode==='hybrid'||r.seed)?'候选结果 ':'共 ')+num(r.total)+' 条 · '+r.ms+' ms</small>'
   filters()
   if(r.seed)$('filters').insertAdjacentHTML('afterbegin','<p class="muted" style="margin-top:12px">相似于《'+esc(r.seed)+'》</p>')
   if(r.related.length){$('related').hidden=false;$('related').innerHTML='<div class="panelTitle"><strong>相关搜索</strong></div><div class="chips">'+chips(r.related)+'</div>'}
   if(ai&&r.items.length)overview(r.items,token)
   else if(ai){$('summary').hidden=false;$('summary').innerHTML='<div class="row"><h3>'+icon('stars')+' AI 综合回答</h3></div><p class="evidenceNotice">没有找到相关报道，无法生成回答。</p>'}
  }else if(fav)$('tabs').innerHTML='<h2>我的收藏</h2><small>'+r.total+' 篇 · 保存在当前浏览器</small>'
  else $('tabs').innerHTML=categories.map(cat=>'<button class="'+(cat===(view.cat||'')?'active':'')+'" data-cat="'+cat+'">'+(cat||'推荐')+'</button>').join('')+'<button class="refresh" id="nextBatch">'+icon('refresh')+'换一批</button>'
  $('list').innerHTML=r.items.map(d=>articleCard(d,r.terms)).join('')||'<div class="empty">'+(fav?'暂无收藏，点击新闻旁的书签即可收藏':'未找到匹配的新闻，试试换个关键词或放宽筛选条件')+'</div>'
  $('pagination').innerHTML=pages(r)
  if(+view.page>1||view.cat)$('listing').scrollIntoView({block:'start'})
  else window.scrollTo(0,0)
 }catch(e){$('list').innerHTML='<div class="empty">'+esc(e.message)+'</div>'}
}

function show(html){
 $('inside').innerHTML=html
 if(!$('modal').open)$('modal').showModal()
 $('modal').scrollTop=0
}
async function openArticle(id,focus,quote=''){
 askToken++
 detail=id
 let d=await api('article/'+id)
 if(detail!==id)return
 show('<article class="articleDetail"><div class="articleKicker">知闻 <span>/</span> 新闻阅读</div><h2>'+esc(d.title)+'</h2><div class="meta articleMeta"><span class="articleSource">'+esc(d.source)+'</span><time>'+esc(d.published)+'</time><a href="'+esc(d.url)+'" target="_blank" rel="noopener noreferrer">查看原文 ↗</a><div class="actions"><button data-similar="'+id+'">'+icon('similar')+'相似新闻</button>'+bookmark(id)+'</div></div>'+
 (d.image?'<div class="articleImage"><img class="detailImg" src="/static/images/'+esc(d.image)+'" alt="报道配图"></div>':'')+'<div class="body">'+(quote&&d.body.includes(quote)?esc(d.body.slice(0,d.body.indexOf(quote)))+'<mark id="evidenceTarget">'+esc(quote)+'</mark>'+esc(d.body.slice(d.body.indexOf(quote)+quote.length)):esc(d.body))+'</div><div class="chips">'+chips(d.tags.split(' ').filter(Boolean))+'</div>'+
 '<section class="qa"><div class="row"><h3>'+icon('stars')+' 读新闻，问 AI</h3><small>'+esc(modelLabel())+' · 仅依据本篇</small></div><div class="answer" id="answer"><button class="hint" data-question="这篇新闻讲了什么？用两三句话概括。">概括全文</button> <button class="hint" data-question="报道中有哪些关键数字？这些数字分别表示什么？">提取关键数字</button></div><form id="askForm"><input id="question" placeholder="针对本篇新闻提问…" maxlength="220" required autocomplete="off"><button id="askButton" class="red">提问 '+icon('arrow')+'</button></form></section></article>')
 $('askForm').onsubmit=e=>{e.preventDefault();ask($('question').value)}
 if(focus)$('question').focus()
 if(quote&&$('evidenceTarget'))$('evidenceTarget').scrollIntoView({block:'center'})
}
async function ask(q){
 if(!q.trim())return
 const token=++askToken
 $('question').value=q;$('askButton').disabled=true
 $('answer').textContent='正在阅读新闻，请稍候…'
 try{
  const r=await api('ask',{ids:[detail],question:q,model:selectedModel()})
  if(token===askToken)$('answer').textContent=r.answer
 }catch(e){if(token===askToken)$('answer').textContent=e.message}
 finally{if(token===askToken)$('askButton').disabled=false}
}
async function dataCenter(){
 detail=0;clearTimeout(jobTimer)
 await loadStats()
 const u=stats.update
 show('<h2>数据中心</h2><div class="numbers"><div><b>'+num(stats.count)+'</b>新闻总量</div><div><b>'+Object.keys(stats.sources).length+'</b>新闻来源</div><div><b>'+num(Object.values(stats.live).reduce((a,b)=>a+b,0))+'</b>直接采集</div></div>'+
 '<div class="row"><h3>自动采集</h3><button class="red" id="sync" '+(u.running?'disabled':'')+'>'+icon('refresh')+(u.running?'更新中…':'立即更新')+'</button></div><p class="muted">服务运行时每 6 小时更新，最近采集于 '+esc(u.time||'尚未更新')+'。最新报道发表于 '+esc(stats.last)+'。</p>'+
 '<p>'+(u.error?esc(u.error):u.running?'正在逐站采集，完成后将自动刷新。':u.added!=null?'上轮去重后新增 '+u.added+' 篇。':'')+'</p>'+
 '<table><tr><th>定向站点</th><th>上轮抽取</th><th>异常</th><th>累计入库</th></tr>'+(u.sites||[]).map(x=>'<tr><td>'+esc(x.site)+'</td><td>'+x.extracted+'</td><td>'+x.errors+'</td><td>'+num(stats.live[x.site]||0)+'</td></tr>').join('')+'</table>'+
 '<h3>归档语料</h3><p class="muted">来自 ChineseNewsSummaryDaily，按原始发布时间索引。部分 RSS 内容为节选，可通过详情页访问原文。</p><div class="chips" style="margin-top:12px">'+Object.entries(stats.sources).filter(([k,n])=>n>(stats.live[k]||0)).map(([k,n])=>'<span class="hint">'+esc(k)+' '+num(n-(stats.live[k]||0))+'</span>').join('')+'</div>')
 if(u.running)jobTimer=setTimeout(()=>{if($('modal').open&&!detail)dataCenter()},3000)
}
$('close').onclick=()=>$('modal').close()
$('modal').onclose=()=>{detail=0;askToken++;clearTimeout(jobTimer)}
$('modal').onclick=e=>{if(e.target===$('modal'))$('modal').close()}
$('openData').onclick=dataCenter
$('openSettings').onclick=async()=>{
 detail=0
 try{
  const r=await api('models')
  show('<h2>模型设置</h2><label class="modelSetting">默认模型<select id="modelChoice"><option value="deepseek">DeepSeek Flash（API）</option><option value="local">Qwen2.5-1.5B-Instruct（本地）</option></select></label>'+(!r.deepseek_configured?'<p class="muted">API 尚未配置，请联系系统管理员。</p>':'')+'<p class="muted">使用 API 模型时，问题及相关报道将发送至模型服务。</p><button id="saveModel" class="red">保存设置</button>')
  $('modelChoice').value=selectedModel()
  $('saveModel').onclick=()=>{localStorage.setItem('news_ai_model',$('modelChoice').value);$('chatModelName').textContent=modelLabel();$('modal').close();toast('默认模型已保存')}
 }catch(e){toast(e.message)}
}
$('heatInfo').onclick=()=>$('heatExplain').hidden=!$('heatExplain').hidden
$('form').onsubmit=e=>{
 e.preventDefault()
 const b=$('suggestions').querySelector('.focus')
 run(b&&!$('suggestions').hidden?b.dataset.suggest:$('query').value)
}
$('query').oninput=()=>{
 clearTimeout(dropTimer)
 let q=$('query').value.trim()
 $('suggestions').hidden=true;selected=-1
 if(!q)return
 dropTimer=setTimeout(async()=>{
  const titles=await api('suggest?q='+encodeURIComponent(q))
  if(q!==$('query').value.trim()||document.activeElement!==$('query'))return
  $('suggestions').innerHTML=titles.map(s=>'<button type="button" data-suggest="'+esc(s)+'">'+icon('search')+esc(s)+'</button>').join('')
  $('suggestions').hidden=!titles.length
 },140)
}
$('query').onkeydown=e=>{
 if(e.key==='Escape')$('suggestions').hidden=true
 if(!['ArrowDown','ArrowUp'].includes(e.key)||$('suggestions').hidden)return
 e.preventDefault()
 let items=[...$('suggestions').children]
 selected=(selected+(e.key==='ArrowDown'?1:-1)+items.length)%items.length
 items.forEach((b,i)=>b.classList.toggle('focus',i===selected))
}
document.addEventListener('click',async e=>{
 let b=e.target.closest('button')
 if(!e.target.closest('#form'))$('suggestions').hidden=true
 if(!b)return
 const a=b.dataset
 if(a.mode){setMode(a.mode);$('query').focus();if(view.q&&$('query').value.trim())run($('query').value);return}
 if(a.suggest)return run(a.suggest)
 if(a.term){$('modal').close();return run(a.term,mode)}
 if(a.id||a.ask)return openArticle(+(a.id||a.ask),!!a.ask)
 if(a.question)return ask(a.question)
 if(a.evidence!=null){const ref=evidenceRefs[+a.evidence];if(ref)return openArticle(ref.doc_id,false,ref.quote)}
 if(a.similar){$('modal').close();return go({similar:a.similar})}
 if(a.save){
  let id=+a.save,yes=saved().includes(id)
  write('saved',yes?saved().filter(k=>k!==id):[id,...saved()].slice(0,350))
  document.querySelectorAll('[data-save="'+id+'"]').forEach(el=>el.outerHTML=bookmark(id))
  if(view.tab==='saved'&&yes)render()
  if(!$('modal').open)toast(yes?'已取消收藏':'已加入我的收藏')
  return
 }
 if('cat' in a)return go({cat:a.cat,tab:view.tab||'home'})
 if(a.sort)return go({...view,sort:a.sort,page:1})
 if(a.page)return go({...view,page:a.page})
 if(b.id==='nextBatch')return go({...view,page:(+view.page||1)%5+1})
 if(b.id==='clear'){write('recent',[]);historyBox()}
 if(b.id==='sync'){b.disabled=true;await api('update',{});await dataCenter()}
 if(b.id==='jumpHot')document.querySelector('.ranking').scrollIntoView({behavior:'smooth'})
 if(b.id==='goTop')window.scrollTo({top:0,behavior:'smooth'})
})
window.addEventListener('scroll',()=>$('goTop').hidden=window.scrollY<390,{passive:true})
setInterval(()=>{if(!document.hidden&&!$('modal').open)loadStats().catch(()=>{})},300000)
window.addEventListener('hashchange',render)
$('aiEnabled').checked=localStorage.getItem('news_ai_enabled')!=='off'
$('aiEnabled').onchange=()=>{localStorage.setItem('news_ai_enabled',$('aiEnabled').checked?'on':'off');if(view.q)render()}
render()

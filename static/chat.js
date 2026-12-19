'use strict'
;(function(){
 const $=id=>document.getElementById(id)
 const key='zhiwen_chat_sessions_v1',activeKey='zhiwen_chat_active_v1'
 let sessions=[];try{const parsed=JSON.parse(localStorage.getItem(key)||'[]');if(Array.isArray(parsed))sessions=parsed}catch(e){sessions=[]}
 let active=localStorage.getItem(activeKey)||'',pending=new Set(),previewVersion=0
 const progress=new Map(),controllers=new Map()
 const current=()=>sessions.find(s=>s.id===active)
 function persist(){try{localStorage.setItem(key,JSON.stringify(sessions));localStorage.setItem(activeKey,active)}catch(e){toast('浏览器存储空间不足，本次对话可能无法保存') }}
 function create(){const s={id:crypto.randomUUID(),title:'新对话',messages:[]};sessions.unshift(s);active=s.id;persist();return s}
 function drawSessions(){
  $('chatSessionList').innerHTML=[...sessions].sort((a,b)=>(!!b.pinned)-(!!a.pinned)).map(s=>'<div class="sessionRow '+(s.id===active?'isCurrent':'')+'"><button class="sessionItem" data-chat-session="'+esc(s.id)+'"><span>'+(s.pinned?'📌 ':'')+esc(s.title)+'</span></button><details class="sessionMenu"><summary aria-label="会话操作" title="会话操作">⋯</summary><div class="sessionMenuItems"><button data-chat-action="pin" data-session-id="'+esc(s.id)+'">'+(s.pinned?'取消置顶':'置顶')+'</button><button data-chat-action="rename" data-session-id="'+esc(s.id)+'">重命名</button><button class="sessionDelete" data-chat-action="delete" data-session-id="'+esc(s.id)+'">删除</button></div></details></div>').join('')
 }
 function refsFor(message){return (message.claims||[]).flatMap(c=>c.evidence||[])}
 function duration(seconds){return Number(seconds||0).toFixed(1)+' 秒'}
 function progressView(p,running=false,open=false){
  if(!p)return ''
  const rows=(p.stages||[]).map(e=>{let extra='';if(Array.isArray(e.keywords))extra+=' · 关键词：'+(e.keywords.length?e.keywords.map(esc).join('、'):'未提取');if(e.fallback)extra+=' · 使用原问题';if(e.count!=null)extra+=' · '+e.count+' 篇';if(e.selection==='retrieval')extra+=' · 按检索排序';return '<li><span class="progressDot '+(e.state==='running'?'isRunning':'')+'"></span><span>'+esc(e.stage)+extra+'</span><time>'+(e.state==='done'?duration(e.seconds):e.state==='error'?'未完成':'进行中')+'</time></li>'}).join('')
  return '<details class="chatProgress" '+(running?'data-progress-live ':'')+(open?'open':'')+'><summary><span>'+(running?'正在'+esc(p.current||'准备请求'):'检索与生成过程')+'</span><span>'+(running?'<time id="chatElapsed">'+duration((Date.now()-p.started)/1000)+'</time>':'用时 '+duration(p.total_seconds))+'</span></summary><ul>'+rows+'</ul>'+(p.query?'<div class="progressQuery">检索问题：'+esc(p.query)+'</div>':'')+'</details>'
 }
 function drawMessages(){
  const s=current();if(!s)return
  $('chatTitle').textContent=s.title==='新对话'?'知闻 AI':s.title
  $('chatModelName').textContent=modelLabel()
  if(!s.messages.length){$('chatMessages').innerHTML='<div class="chatWelcome"><img class="chatWelcomeMark" src="/static/zhiwen-ai-avatar.png" alt=""><p class="chatEyebrow">READ DEEPER, KNOW MORE</p><h1>新闻背后，<br>还有更多值得了解。</h1><p>从一个问题开始。知闻 AI 会检索相关新闻，整理要点，并为回答附上可核查的来源。</p><div class="chatPrompts"><button data-chat-prompt="新能源汽车电池有哪些回收政策？">新能源汽车电池回收政策 ↗</button><button data-chat-prompt="人工智能如何应用于学校教学？">AI 如何改变学校教学 ↗</button></div></div>';return}
  $('chatMessages').innerHTML=s.messages.map((m,mi)=>{
   if(m.role==='user')return '<div class="chatUser"><div>'+esc(m.text)+'</div></div>'
   const refs=refsFor(m);let n=0
   let analysisLabel=false
   const claims=(m.claims||[]).map(c=>{const buttons=(c.evidence||[]).map(e=>'<button class="chatCitation" data-chat-message="'+mi+'" data-chat-ref="'+(n++)+'" aria-label="查看来源：'+esc(e.title)+'">'+n+'</button>').join('');const isAnalysis=c.kind==='analysis'||c.kind==='summary';const label=isAnalysis&&!analysisLabel?'<span class="chatAnalysisLabel">AI 分析与观点</span>':'';if(isAnalysis)analysisLabel=true;return '<p class="chatParagraph'+(isAnalysis?' chatAnalysis':'')+'">'+label+esc(c.text)+' '+buttons+'</p>'}).join('')
   const labels=(m.analysis?.keywords||[]).map(w=>'<span>'+esc(w)+'</span>').join('')
   return '<article class="chatReply">'+progressView(m.progress)+'<div class="chatReplyHead"><img class="chatAvatar" src="/static/zhiwen-ai-avatar.png" alt=""><strong>知闻 AI</strong><small>'+esc(m.model||'')+'</small></div>'+(m.analysis?'<div class="chatQuery">混合检索：'+esc(m.analysis.query)+(m.analysis.fallback?'（使用原问题）':'')+'</div>':'')+(labels?'<div class="chatKeywords">'+labels+'</div>':'')+(claims?'<div class="chatNarrative">'+claims+'</div>':'<p class="chatReplyText">'+esc(m.answer||m.error||'暂时没有回答')+'</p>')+(refs.length?'<p class="chatReferenceHint">点击文中编号，在右侧查看原文依据。</p>':'')+'</article>'
  }).join('')+(pending.has(s.id)?progressView(progress.get(s.id),true,$('chatMessages').querySelector?.('details[data-progress-live][open]')!=null||!$('chatMessages').querySelector?.('details[data-progress-live]')):'')
  $('chatMessages').scrollTop=$('chatMessages').scrollHeight
 }
 function latestReply(){const s=current();return s&&[...s.messages].reverse().find(m=>m.role==='assistant')}
 function setPanel(open){
  $('chatNews').hidden=!open;$('chatWorkspace').classList.toggle('hasNews',open)
  $('openChatNews').hidden=open||pending.has(active)||!(latestReply()?.articles||[]).length
 }
 function drawSources(){
  previewVersion++;$('backToSources').hidden=true
  if(pending.has(active)){$('chatNewsBody').innerHTML='<p class="chatNewsIntro">正在检索相关新闻…</p>';return}
  const reply=latestReply(),articles=reply?.articles||[]
  if(!articles.length){$('chatNewsBody').innerHTML='<div class="chatNewsEmpty"><span>⌕</span><p>提出问题后，相关报道会出现在这里。</p></div>';return}
  $('chatNewsBody').innerHTML='<p class="chatNewsIntro">'+(reply.selection==='retrieval'?'按检索相关度选取':'根据问题筛选')+'的 '+articles.length+' 篇报道</p>'+articles.map((d,i)=>'<button class="chatNewsItem" data-chat-article="'+d.id+'"><span class="chatNewsIndex">'+String(i+1).padStart(2,'0')+'</span><span><strong>'+esc(d.title)+'</strong><small>'+esc(d.source)+' · '+esc(d.published.slice(0,10))+'</small><em>'+esc(d.snippet)+'</em></span></button>').join('')
 }
 async function preview(id,quote=''){
  setPanel(true)
  const token=++previewVersion;$('backToSources').hidden=false
  $('chatNewsBody').innerHTML='<p class="chatNewsIntro">正在打开报道…</p>'
  try{
   const d=await api('article/'+id);if(token!==previewVersion||location.hash!=='#chat')return
   const at=quote?d.body.indexOf(quote):-1
   const body=at<0?esc(d.body):esc(d.body.slice(0,at))+'<mark id="chatEvidenceTarget">'+esc(quote)+'</mark>'+esc(d.body.slice(at+quote.length))
   $('chatNewsBody').innerHTML='<article class="chatPreview"><div class="chatPreviewKicker">新闻阅读 <span> / </span> '+esc(d.source)+'</div><h3>'+esc(d.title)+'</h3><p class="chatPreviewMeta">'+esc(d.source)+' <span>·</span> '+esc(d.published)+'</p><a class="chatOriginal" href="'+esc(d.url)+'" target="_blank" rel="noopener noreferrer">访问新闻原站 ↗</a><div class="chatPreviewDivider"></div>'+(quote&&at<0?'<p class="chatPreviewMeta">原文已变化，未找到对应片段。</p>':'')+'<div class="chatPreviewBody">'+body+'</div></article>'
   if(at>=0)$('chatEvidenceTarget').scrollIntoView({block:'center'})
  }catch(e){if(token===previewVersion)$('chatNewsBody').innerHTML='<p class="chatNewsIntro">'+esc(e.message)+'</p>'}
 }
 window.renderChat=function(){if(!current())create();drawSessions();drawMessages();drawSources();setPanel(!!latestReply()?.articles?.length&&!pending.has(active))}
 $('newChat').onclick=()=>{create();renderChat();$('chatInput').focus()}
 $('backToSources').onclick=drawSources
 $('closeChatNews').onclick=()=>setPanel(false)
 $('openChatNews').onclick=()=>{drawSources();setPanel(true)}
 const resize=$('resizeChatNews')
 function resizePanel(x){const box=$('chatWorkspace').getBoundingClientRect();const max=Math.max(260,Math.min(620,box.width-430));$('chatWorkspace').style.setProperty('--chat-news-width',Math.max(260,Math.min(max,box.right-x))+'px')}
 resize.onpointerdown=e=>{if(window.matchMedia('(max-width:760px)').matches)return;resize.setPointerCapture(e.pointerId);resizePanel(e.clientX)}
 resize.onpointermove=e=>{if(resize.hasPointerCapture(e.pointerId))resizePanel(e.clientX)}
 resize.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();const box=$('chatNews').getBoundingClientRect();resizePanel(box.left+(e.key==='ArrowLeft'?-20:20))}}
 $('chatSessionList').onclick=e=>{
  const action=e.target.closest('[data-chat-action]')
  if(action){const s=sessions.find(x=>x.id===action.dataset.sessionId);if(!s)return
   if(action.dataset.chatAction==='pin')s.pinned=!s.pinned
   if(action.dataset.chatAction==='rename'){const name=window.prompt('修改会话名称',s.title);if(name===null)return;if(!name.trim()){toast('会话名称不能为空');return}s.title=name.trim().slice(0,40)}
   if(action.dataset.chatAction==='delete'){if(!window.confirm('删除这个会话？删除后无法恢复。'))return;controllers.get(s.id)?.abort();sessions=sessions.filter(x=>x.id!==s.id);if(active===s.id)active=sessions[0]?.id||''}
   persist();renderChat();return
  }
  const b=e.target.closest('[data-chat-session]');if(!b)return;active=b.dataset.chatSession;persist();renderChat()
 }
 $('chatMessages').onclick=e=>{
  const prompt=e.target.closest('[data-chat-prompt]');if(prompt){$('chatInput').value=prompt.dataset.chatPrompt;$('chatInput').focus();return}
  const b=e.target.closest('[data-chat-ref]');if(!b)return;const message=current()?.messages[+b.dataset.chatMessage];const ref=message&&refsFor(message)[+b.dataset.chatRef];if(ref)preview(ref.doc_id,ref.quote)
 }
 $('chatNewsBody').onclick=e=>{const b=e.target.closest('[data-chat-article]');if(b)preview(+b.dataset.chatArticle)}
 async function streamChat(payload,onEvent,signal){
  const res=await fetch('/api/chat/stream',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal})
  if(res.status===404)throw Error('当前后台版本较旧，请重新运行 start.cmd 并打开新地址。')
  if(!res.ok){let data;try{data=await res.json()}catch(e){}throw Error(data?.error||'请求失败，请重试。')}
  if(!res.body)throw Error('浏览器不支持显示实时进度。')
  const reader=res.body.getReader(),decoder=new TextDecoder();let buffer='',result=null
  function consume(block){for(const line of block.split('\n')){if(!line.startsWith('data: '))continue;const event=JSON.parse(line.slice(6));onEvent(event);if(event.type==='error')throw Error(event.error);if(event.type==='result')result=event.data}}
  while(true){const part=await reader.read();buffer+=decoder.decode(part.value||new Uint8Array(),{stream:!part.done}).replace(/\r\n/g,'\n');let end;while((end=buffer.indexOf('\n\n'))>=0){consume(buffer.slice(0,end));buffer=buffer.slice(end+2)}if(part.done)break}
  if(!result)throw Error('连接中断，未收到完整回答，请重试。')
  return result
 }
 $('chatForm').onsubmit=async e=>{
  e.preventDefault();const question=$('chatInput').value.trim(),s=current();if(!question||!s||pending.has(s.id))return
  const history=s.messages.filter(m=>m.role==='user').slice(-3).map(m=>m.text)
  s.messages.push({role:'user',text:question});if(s.title==='新对话')s.title=question.slice(0,24)
  const p={started:Date.now(),stages:[],current:'准备请求'},controller=new AbortController();progress.set(s.id,p);controllers.set(s.id,controller)
  $('chatInput').value='';pending.add(s.id);persist();drawSessions();drawMessages();drawSources();setPanel(false)
  const timer=setInterval(()=>{if(active===s.id&&location.hash==='#chat'){const el=$('chatElapsed');if(el)el.textContent=duration((Date.now()-p.started)/1000)}},250)
  try{
   const r=await streamChat({question,history,model:selectedModel()},event=>{
    if(event.type==='progress'){const i=p.stages.findIndex(x=>x.stage===event.stage);if(i<0)p.stages.push(event);else p.stages[i]=event;p.current=event.stage;if(event.query)p.query=event.query}
    if(event.total_seconds!=null)p.total_seconds=event.total_seconds
    if(active===s.id&&location.hash==='#chat')drawMessages()
   },controller.signal)
   s.messages.push({role:'assistant',answer:r.answer,claims:r.claims||[],articles:r.articles||[],analysis:r.analysis,selection:r.selection,model:r.model||modelLabel(),progress:p})
  }catch(error){if(error.name!=='AbortError'){p.total_seconds??=(Date.now()-p.started)/1000;const last=p.stages[p.stages.length-1];if(last?.state==='running')last.state='error';s.messages.push({role:'assistant',error:error.message,claims:[],progress:p})}}
  finally{clearInterval(timer);pending.delete(s.id);progress.delete(s.id);controllers.delete(s.id);persist();if(active===s.id&&location.hash==='#chat'){drawSessions();drawMessages();drawSources();setPanel(!!latestReply()?.articles?.length)}}
 }
 $('chatInput').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('chatForm').requestSubmit()}}
})()

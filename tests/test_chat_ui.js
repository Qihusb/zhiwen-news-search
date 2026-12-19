'use strict'
// Exercise the chat panel state and citation handler without making network calls.
const assert=require('assert')
const elements={}
function el(id){return elements[id] ||= {hidden:false,innerHTML:'',textContent:'',value:'',style:{setProperty(){}},classList:{toggle(){}},focus(){},scrollIntoView(){},getBoundingClientRect(){return {left:800,right:1200,width:1200}}}}
global.document={getElementById:el}
global.window=global
global.location={hash:'#chat'}
const storage={}
global.localStorage={getItem(k){return storage[k]||null},setItem(k,v){storage[k]=v}}
let counter=0;global.crypto={randomUUID(){return 'session-'+(++counter)}}
global.esc=s=>String(s??'')
global.modelLabel=()=> 'DeepSeek Flash'
global.selectedModel=()=> 'deepseek'
global.toast=()=>{}
global.prompt=()=> '新名称'
global.confirm=()=>true
let requested=[]
global.api=async (url)=>{requested.push(url);return {title:'报道',source:'来源',published:'2026-01-01',url:'https://example.com',body:'前文原文证据后文'}}
global.fetch=async()=>{const data={answer:'',claims:[{kind:'analysis',text:'一项分析',evidence:[{doc_id:3,title:'报道',quote:'原文证据'}]}],articles:[{id:3,title:'报道',source:'来源',published:'2026-01-01',snippet:'摘要'}]};const events=[{type:'progress',stage:'分析问题',state:'done',seconds:.2,keywords:['电池'],query:'电池政策'},{type:'result',data,total_seconds:1.5}];const text=events.map(x=>'data: '+JSON.stringify(x)+'\n\n').join('');return {ok:true,body:new ReadableStream({start(c){c.enqueue(new TextEncoder().encode(text));c.close()}})}}
require('../static/chat.js')
async function run(){
 renderChat();assert.equal(el('chatNews').hidden,true)
 el('chatInput').value='问题';await el('chatForm').onsubmit({preventDefault(){}})
 assert.equal(el('chatNews').hidden,false)
 assert(el('chatMessages').innerHTML.includes('AI 分析'))
 assert(el('chatMessages').innerHTML.includes('class="chatNarrative"'))
 assert(!el('chatMessages').innerHTML.includes('<ol class="chatClaims">'))
 assert(el('chatMessages').innerHTML.includes('/static/zhiwen-ai-avatar.png'))
 assert(el('chatMessages').innerHTML.includes('关键词：电池'))
 assert(el('chatMessages').innerHTML.includes('用时 1.5 秒'))
 el('closeChatNews').onclick();assert.equal(el('chatNews').hidden,true);assert.equal(el('openChatNews').hidden,false)
 el('openChatNews').onclick();assert.equal(el('chatNews').hidden,false)
 el('closeChatNews').onclick()
 el('chatMessages').onclick({target:{closest(selector){return selector==='[data-chat-ref]'?{dataset:{chatMessage:'1',chatRef:'0'}}:null}}})
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(el('chatNews').hidden,false);assert(requested.includes('article/3'))
 assert(el('chatNewsBody').innerHTML.includes('<mark id="chatEvidenceTarget">原文证据</mark>'))
 const act=name=>el('chatSessionList').onclick({target:{closest(sel){return sel==='[data-chat-action]'?{dataset:{sessionId:'session-1',chatAction:name}}:null}}})
 act('rename');assert(el('chatSessionList').innerHTML.includes('新名称'))
 act('pin');assert(el('chatSessionList').innerHTML.includes('取消置顶'))
 act('delete');assert(!el('chatSessionList').innerHTML.includes('新名称'))
 console.log('Chat panel and citation tests passed')
}
run().catch(error=>{console.error(error);process.exitCode=1})

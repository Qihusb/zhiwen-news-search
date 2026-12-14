// Reproducible layered ridges. The drawing adapts to the full width of the banner.
(() => {
 let seed=719,rand=()=>((seed=seed*16807%2147483647)/2147483647)
 let defs='<linearGradient id="sun" x2="0" y2="1"><stop stop-color="#ff8070"/><stop offset="1" stop-color="#ffc0a4"/></linearGradient>'
 let s='<circle cx="1254" cy="87" r="43" fill="url(#sun)"/>'
 const levels=[
 [142,118,104,122,115,143,148,143,165,191,205,198,182,180,184,175,160,175,161,137,120,117,99,82,100],
 [84,96,131,154,143,173,168,187,190,220,224,217,234,220,221,206,187,182,192,157,130,148,137,110,122],
 [150,121,153,181,193,201,189,202,226,238,234,243,258,255,251,234,222,206,181,188,175,147,158,148,124],
 [144,172,170,202,197,221,224,238,232,247,261,267,274,285,278,258,241,236,220,216,199,179,184,153,154],
 [175,183,210,223,228,232,251,257,270,275,288,290,300,290,290,278,261,253,247,226,228,218,202,200,168],
 [193,219,226,238,250,253,277,300,300,300,300,300,300,300,300,300,280,278,260,239,243,226,219,210,197]]
 let colors=['#ffd8c5','#ffc2ab','#ffab94','#fa927e','#ef735f','#db5148']
 for(let [l,ys] of levels.entries()){
  defs+='<linearGradient id="r'+l+'" x2="0.05" y2="1"><stop stop-color="'+colors[l]+'"/><stop offset=".92" stop-color="#fff2e8" stop-opacity=".56"/></linearGradient>'
  let points=[]
  function ridge(x,y,end,h,n){
   if(!n){points.push([x,y]);return}
   let v=(h+y)/2+(rand()-.5)*n*2.7
   ridge(x,y,(x+end)/2,v,n-1);ridge((x+end)/2,v,end,h,n-1)
  }
  for(let i=0;i<24;i++)ridge(i*60,ys[i],i*60+60,ys[i+1],5)
  s+='<path fill="url(#r'+l+')" d="M0 300 L'+points.map(p=>p[0]+','+p[1].toFixed(1)).join(' ')+' L1440 '+ys[24]+'V300Z"/>'
  if(l>1)for(let [x,y] of points){
   if(rand()>.22||y>255)continue
   let size=(1+rand()*rand()*6)*(l-1)*.53
   s+='<path fill="'+colors[l]+'" opacity=".74" transform="translate('+x+' '+(y+2).toFixed(1)+') scale('+(size/10).toFixed(2)+')" d="M0 -10L-2 -6H-1L-3 -3H-2L-4 0H4L2 -3H3L1 -6H2Z"/>'
  }
 }
 for(let i=0;i<32;i++){
  let x=(i%2?0:1100)+rand()*320,y=105+rand()*137
  s+='<ellipse fill="#fff9f3" opacity=".35" cx="'+x+'" cy="'+y+'" rx="'+(rand()*110+15)+'" ry="'+(rand()*1.3+.5)+'"/>'
 }
 for(let [x,y,k] of [[1100,82,.85],[1132,66,1],[1154,52,.6],[1175,64,.42],[231,80,.53],[251,91,.65]]){
 s+='<path transform="translate('+x+' '+y+') scale('+k+')" d="M-9 -4 Q-3 -4 0 0 Q3 -6 11 -7" fill="none" stroke="#a85c4c" stroke-linecap="round" stroke-width="1.7"/>'
 }
 document.getElementById('landscape').innerHTML='<svg viewBox="0 0 1440 260" preserveAspectRatio="none" aria-hidden="true"><defs>'+defs+'</defs>'+s+'</svg>'
})()

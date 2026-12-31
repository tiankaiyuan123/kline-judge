(() => {
 const p=CanvasRenderingContext2D.prototype, buffers=new Map();
 function memory(c){
   if(!buffers.has(c))buffers.set(c,{text:[],bars:[],lines:[],path:[]});
   return buffers.get(c)
 }
 function point(c,x,y) {
   const m=c.getTransform();return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]
 }
 function tap(key,fn) {
   const old=p[key];p[key]=function(...args){
     const val=old.apply(this,args);
     try {fn(this,memory(this),...args)}catch(e){}
     return val
   };
 }
 function rect(c,s,x,y,w,h,clear) {
   const a=point(c,x,y),b=point(c,x+w,y+h);
   if (Math.abs(b[0]-a[0])>=.93*c.canvas.width&&Math.abs(b[1]-a[1])>=.93*c.canvas.height){
     s.text=[];s.bars=[];s.lines=[];return
   }
   if(!clear&&s.bars.length<6000&&Math.abs(b[0]-a[0])<=80&&Math.abs(b[1]-a[1])>=2)
     s.bars.push([...a,...b,String(c.fillStyle)])
 }
 tap('clearRect',(c,s,x,y,w,h)=>rect(c,s,x,y,w,h,true));
 tap('fillRect',(c,s,x,y,w,h)=>rect(c,s,x,y,w,h,false));
 tap('fillText',(c,s,t,x,y)=>{
  t=String(t);if(!t.trim()||t.length>80||s.text.length>2500||c.globalAlpha<.15)return;
  const m=c.measureText(t);
  const a=point(c,x-m.actualBoundingBoxLeft,y-m.actualBoundingBoxAscent);
  const b=point(c,x+m.actualBoundingBoxRight,y+m.actualBoundingBoxDescent);
  s.text.push([...a,...b,t])
 });
 tap('beginPath',(c,s)=>s.path=[]);
 tap('moveTo',(c,s,x,y)=>s.prev=point(c,x,y));
 tap('lineTo',(c,s,x,y)=>{
    const dest=point(c,x,y);
    if(s.prev&&s.path.length<2000)s.path.push([...s.prev,...dest]); s.prev=dest
 });
 tap('stroke',(c,s)=>{
    if(s.lines.length<5000)s.lines.push(...s.path.map(r=>[...r,String(c.strokeStyle)]))
 });
 window.__probe=()=>{
   const result=[];
   for(const [ctx,s] of buffers){
     const el=ctx.canvas,b=el.getBoundingClientRect();
     if(!el.isConnected||b.width<30||b.height<8||b.bottom<0||b.top>900||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
     const conv=r=>[Math.round(r[0]*b.width/el.width+b.x),Math.round(r[1]*b.height/el.height+b.y),Math.round(r[2]*b.width/el.width+b.x),Math.round(r[3]*b.height/el.height+b.y),r[4]];
     const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);
     result.push({bounds,text:s.text.map(conv),bars:s.bars.map(conv),lines:s.lines.map(conv)})
   }
   const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
   let n,i=0;
   while((n=walk.nextNode())&&i++<6000){
     const t=n.nodeValue.trim(),el=n.parentElement;
     if(!t||t.length>74||!/[\d高低点量]/.test(t)||/SCRIPT|STYLE|NOSCRIPT/.test(el.tagName)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
     const r=document.createRange();r.selectNodeContents(n);
     const b=r.getBoundingClientRect();
     if(!b.width||b.height<4||b.height>32||b.top>900||b.bottom<0)continue;
     let x1=-10000,y1=-10000,x2=10000,y2=10000;
     for(let a=el;a&&a!==document.body;a=a.parentElement){
       const st=getComputedStyle(a);
       if(st.overflowX==='hidden'||st.overflowX==='clip'){
         const v=a.getBoundingClientRect();x1=Math.max(x1,v.left); x2=Math.min(x2,v.right);
       }
       if(st.overflowY==='hidden'||st.overflowY==='clip'){
         const v=a.getBoundingClientRect();y1=Math.max(y1,v.top); y2=Math.min(y2,v.bottom);
       }
     }
     result.push({bounds:[x1,y1,x2,y2].map(Math.round),text:[[...([b.left,b.top,b.right,b.bottom].map(Math.round)),t]],dom:true})
   }
   return result
 }
})();

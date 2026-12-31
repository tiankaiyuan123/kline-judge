"""Collect text drawn by canvas, SVG, and visible DOM. Never treat the trace as a verdict."""
SCRIPT=r"""(() => {
 const seen=[], canvases=new WeakMap();
 let id=0;
 const proto=CanvasRenderingContext2D.prototype,fill=proto.fillText;
 function record(ctx,txt,x,y) {
   const el=ctx.canvas, tr=ctx.getTransform(),pt=tr.transformPoint(new DOMPoint(x,y));
   if (!canvases.has(el))canvases.set(el,++id);
   const size=ctx.measureText(txt);
   let left=pt.x-size.actualBoundingBoxLeft*tr.a,right=pt.x+size.actualBoundingBoxRight*tr.a;
   if (txt.length>120||!txt.trim()||!Number.isFinite(left+right))return;
   if(seen.length>6000)seen.splice(0,2000);
   seen.push({el,t:txt,id:canvases.get(el),x:pt.x,y:pt.y,left,right});
 }
 proto.fillText=function(...a){const v=fill.apply(this,a);try{record(this,String(a[0]),a[1],a[2]);}catch{}return v};
 window.__visibleText=()=>{
   const rows=new Map();
   for(const {el,t,id,x,y,left,right} of seen.splice(0)){
     const b=el.getBoundingClientRect(),w=b.width/el.width;
     if(!w||!el.isConnected||b.height<5||b.bottom<0||b.top>innerHeight)continue;
     const key=[id,t,(x*w).toFixed(0),(y*b.height/el.height).toFixed(0)].join("|");
     rows.set(key,{t:t.trim(),k:"canvas",x:Math.round(b.left+x*w),y:Math.round(b.top+y*b.height/el.height),
          spill:Math.round(Math.max(-left,right-el.width)*w)});
   }
   const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
   let n,i=0;
   while((n=walk.nextNode())&&i++<6000){
     const t=n.nodeValue.trim(),e=n.parentElement;
     if(!t||t.length>110||!e||!/[0-9]/.test(t)||/SCRIPT|STYLE|NOSCRIPT/.test(e.tagName))continue;
     const r=document.createRange();r.selectNodeContents(n);
     const b=r.getBoundingClientRect();
     if(!b.width||!b.height||b.top>=innerHeight||b.bottom<=0||b.right<=0||b.left>=innerWidth)continue;
     if(!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
     let clip=-1,hide=false;
     for(let a=e;a&&a!==document.body;a=a.parentElement) {
       const css=getComputedStyle(a);
       if(['hidden','clip','auto','scroll'].includes(css.overflowX)){
         const p=a.getBoundingClientRect(),delta=Math.max(p.left-b.left,b.right-p.right);
         if(delta>=b.width-1){hide=true;break}
         if(['hidden','clip'].includes(css.overflowX))clip=Math.max(clip,delta);
       }
     }
     if(!hide)rows.set("d"+i,{t,k:"dom",x:Math.round(b.left),y:Math.round(b.top),spill:Math.round(clip)});
   }
   return [...rows.values()].slice(-1000)
 }
})();"""

def frames(view):
    return view.evaluate("typeof __visibleText==='function'?__visibleText():[]")


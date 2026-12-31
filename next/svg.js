(() => {
 const base=window.__probe;
 window.__probe=()=>{
 const result=base();
 for(const svg of document.querySelectorAll('svg')){
   const b=svg.getBoundingClientRect();
   if(b.width<150||b.height<70||b.top>900||b.bottom<0)continue;
   const boxes=[],lines=[];
   for (const e of svg.querySelectorAll('rect,line')){
     const p=e.getBoundingClientRect();
     if(!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
     const r=[p.left,p.top,p.right,p.bottom].map(Math.round);
     const st=getComputedStyle(e);
     if(p.width<=55&&p.height>=1&&e.localName=='rect')boxes.push([...r,st.fill]);
     if(p.width<1&&p.height>=3&&e.localName=='line')lines.push([...r,st.stroke])
   }
   result.push({bounds:[b.left,b.top,b.right,b.bottom].map(Math.round),bars:boxes,lines,text:[],svg:true})
 }
 return result
 }
})();

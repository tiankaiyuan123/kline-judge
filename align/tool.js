()=>{
const out=[];
for (const el of document.querySelectorAll('body *')) {
 if (out.length>40)break;
 if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;
 const c=getComputedStyle(el);
 if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
 const b=el.getBoundingClientRect();
 if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;
 const txt=el.innerText?.trim().replace(/\s+/g,' ').slice(0,160);
 if(!txt||!/[0-9]/.test(txt))continue;
 const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);
 let clip=[0,0,1280,900];
 for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){
   const css=getComputedStyle(a), box=a.getBoundingClientRect();
   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}
   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}
 }
 out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);
}
return out
}

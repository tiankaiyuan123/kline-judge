() => {
 const out=[];
 for(const svg of document.querySelectorAll('svg')) {
   const rect=svg.getBoundingClientRect();
   if(rect.width<180||rect.height<70||rect.top>=900||rect.bottom<0||!svg.checkVisibility())continue;
   const css=getComputedStyle(svg);
   let left=0,right=innerWidth;
   for(let p=svg;p&&p!==document.body;p=p.parentElement) {
     if(!/hidden|clip/.test(getComputedStyle(p).overflowX))continue;
     const b=p.getBoundingClientRect();
     left=Math.max(left,b.left);right=Math.min(right,b.right);
   }
   const labels=[];
   for (const e of svg.querySelectorAll('text')) {
     const t=e.textContent.trim();
     if(!t||t.length>24||!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
     const b=e.getBoundingClientRect();
     if(b.width<=0||b.height<=0||b.top>=900||b.bottom<0)continue;
     labels.push([b.left,b.top,b.right,b.bottom,t]);
   }
   out.push({bounds:[left,rect.top,right,rect.bottom],text:labels.slice(0,700),source:'svg'});
 }
 return out;
}

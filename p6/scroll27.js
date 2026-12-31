el => {
  const b=el.getBoundingClientRect();
  let left=0,right=innerWidth,port=null;
  for(let p=el.parentElement;p&&p!==document.body;p=p.parentElement){
    const style=getComputedStyle(p), box=p.getBoundingClientRect();
    if(!/^(hidden|clip|auto|scroll)$/.test(style.overflowX))continue;
    left=Math.max(left,box.left+p.clientLeft);
    right=Math.min(right,box.left+p.clientLeft+p.clientWidth);
    if(!port&&/^(auto|scroll)$/.test(style.overflowX)&&p.scrollWidth-p.clientWidth>3)
      port={x:p.scrollLeft,limit:p.scrollWidth-p.clientWidth,mode:style.overflowX};
  }
  if(!port)return null;
  return {left,right,port,plot:[b.left,b.top,b.right,b.bottom],width:innerWidth};
}

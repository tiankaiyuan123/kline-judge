() => {
  const nodes=[...document.querySelectorAll('canvas,svg')].slice(0,90);
  const all=nodes.map((p,index)=>{
    const b=p.getBoundingClientRect();
    if(!p.checkVisibility({opacityProperty:true,visibilityProperty:true})||b.width<240||b.height<110)return null;
    const direct=[p.id,p.getAttribute('aria-label'),p.getAttribute('title'),p.getAttribute('class')].join(' ');
    const section=p.closest('figure,section,article,[role=region]');
    const heading=section?.querySelector('figcaption,h1,h2,h3,h4')?.textContent||'';
    const k=/k[\s_-]*(?:线|chart|line)|蜡烛|candlestick|candle-chart/i;
    const other=/估值区间|收益率曲线|分红记录|市盈率分布|饼图|资产配置/;
    return {index,kind:p.localName,marked:k.test(direct),heading:k.test(heading),
      other:other.test(direct),area:Math.round(b.width*b.height),
      screen:Math.round(Math.max(0,Math.min(innerWidth,b.right)-Math.max(0,b.left))*Math.max(0,Math.min(innerHeight,b.bottom)-Math.max(0,b.top)))};
  }).filter(Boolean);
  const matching=all.filter(v=>v.marked&&!v.other);
  const sections=all.filter(v=>v.heading&&!v.other);
  const candidates=matching.length?matching:sections.length?sections:all.filter(v=>!v.other);
  const chosen=candidates.sort((a,b)=>b.area-a.area)[0];
  return {surfaces:all,chosen:chosen?.index};
}

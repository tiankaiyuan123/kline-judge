() => {
  const result = [];
  for (const el of document.querySelectorAll('[_echarts_instance_]')) {
    const plot = window.echarts?.getInstanceByDom?.(el);
    if (!plot || !el.checkVisibility()) continue;
    const rect = el.getBoundingClientRect();
    const region = [rect.x,rect.y,rect.right,rect.bottom].map(Math.round);
    const box = obj => {
      const r = obj.getBoundingRect().clone();
      if (obj.transform) r.applyTransform(obj.transform);
      return [rect.x+r.x,rect.y+r.y,rect.x+r.x+r.width,rect.y+r.y+r.height].map(Math.round);
    };
    const drawn = plot.getZr().storage.getDisplayList().filter(o=>!o.ignore&&!o.invisible&&o.style?.opacity!==0);
    const labels = drawn.filter(o=>o.type==='tspan').map(o=>{
      let g = o, role='';
      for(let i=0;i<9&&g;i++,g=g.parent||g.__hostTarget) {
        if (g.__ecComponentInfo) {role=g.__ecComponentInfo.mainType;break;}
      }
      return [box(o),String(o.style.text).slice(0,70),role];
    });
    const graphics = new Set(drawn);
    const series=[];
    plot.getModel().eachSeries(m=>{
      if (!['bar','candlestick'].includes(m.subType)) return;
      const d=m.getData(), shapes=[];
      for (let i=0;i<Math.min(d.count(),5000);i++) {
        const o=d.getItemGraphicEl(i);
        if(!graphics.has(o))continue;
        const r=box(o);
        if(r[0]<region[2]&&r[1]<region[3]&&r[2]>region[0]&&r[3]>region[1])shapes.push(r);
      }
      series.push({type:m.subType,shapes});
    });
    if(series.length)result.push({region,labels:labels.slice(0,500),series});
  }
  return result;
}

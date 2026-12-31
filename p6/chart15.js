() => {
  const charts=[];
  for(const el of document.querySelectorAll('[_echarts_instance_]')){
    const chart=window.echarts?.getInstanceByDom?.(el);
    if(!chart||!el.checkVisibility()) continue;
    const option=chart.getOption(), series=[];
    chart.getModel().eachSeries(model=>{
      const d=model.getData(), kind=model.subType;
      const s={kind,name:String(model.name).slice(0,80),n:d.count(), rendered:0};
      if(kind==='candlestick'){
        s.dims=d.dimensions;s.bars=[];s.invalid=[];s.errors=[];
        for(let i=0;i<Math.min(d.count(),5000);i++){
          const vals=['open','close','lowest','highest'].map(key=>d.get(key,i));
          if(!vals.every(Number.isFinite))continue;
          const [o,c,l,h]=vals;
          if(l>Math.min(o,c)||h<Math.max(o,c))s.invalid.push([i,...vals]);
          const layout=d.getItemLayout(i);
          const el=d.getItemGraphicEl(i);
          if(el&&!el.ignore&&!el.invisible)s.rendered++;
          const date=option.xAxis?.[model.get('xAxisIndex')||0]?.data?.[d.getRawIndex(i)];
          s.bars.push([typeof date==='string'?date:i,...vals]);
          if(layout?.ends?.length>=6 && model.coordinateSystem?.dataToPoint){
            const points=layout.ends.map(x=>x[1]).filter(Number.isFinite);
            const expected=vals.map(v=>model.coordinateSystem.dataToPoint([d.get(d.mapDimension('x'),i),v])[1]);
            if(points.length>=6 && expected.every(Number.isFinite) &&
              Math.max(Math.abs(Math.max(...points)-Math.max(...expected)),Math.abs(Math.min(...points)-Math.min(...expected)))>3)
              s.errors.push([i,vals,points,expected]);
          }
        }
      }
      series.push(s);
    });
    charts.push({series,zoom:(option.dataZoom||[]).map(z=>[z.start,z.end]),axis:(option.yAxis||[]).map(y=>[y.show,y.axisLine?.show,y.splitLine?.show])});
  }
  return charts
}

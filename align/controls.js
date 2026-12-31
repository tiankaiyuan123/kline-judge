({x,y,width,height})=>{
 const collect = [];
 for(const svg of document.querySelectorAll('svg')){
   const s=svg.getBoundingClientRect();
   if(s.width<195||s.height<70||s.top>900||s.bottom<0)continue;
   for(const e of svg.querySelectorAll('rect,path')){
     const r=e.getBoundingClientRect(),style=getComputedStyle(e);
     if(style.fill==='none'||style.fillOpacity<0.4||style.opacity<.5||!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue
     if(r.width>=35&&r.width<=400&&r.height>=10&&r.height<=120)collect.push([r.left,r.top,r.right,r.bottom].map(Math.round))
   }
 }
 let slider=null, ech=false, spans=[],zoom=null
 if(window.echarts&&echarts.getInstanceByDom){
 for(const el of document.querySelectorAll('[_echarts_instance_]')){
  const b=el.getBoundingClientRect();if(Math.abs(b.top-y)>12||Math.abs(b.width-width)>20)continue;
  const chart=echarts.getInstanceByDom(el);if(!chart)continue;
  ech=true;
  const model=chart.getModel()
  model.eachComponent('dataZoom',z=>{
   if(z.subType!=='slider'||z.get('show')===false)return;
   const view=chart.getViewOfComponentModel(z), grp=view._sliderGroup||view._displayables?.sliderGroup
   if(!grp||!grp.transform||!view._size||!view._handleEnds)return;
   const [a,c,d,e,f,g]=grp.transform,[w,h]=view._size;
   if(!a||!w)return;
   const ends=view._handleEnds.map(v=>Math.round(b.left+f+a*v+d*h*.5))
   slider=[...ends,Math.round(b.top+g+e*h*.5),Math.round(b.left+f),Math.round(b.left+f+a*w)];
   zoom=[z.get('start'),z.get('end')]
  })
  for (const v of chart.getZr().storage.getDisplayList()){
    if(v.ignore||v.invisible||v.type!=='tspan')continue
    const r=v.getBoundingRect().clone();if(v.transform)r.applyTransform(v.transform);
    if(r.y<b.height*.79)continue
    spans.push([Math.round(r.x),Math.round(r.y),Math.round(r.x+r.width),Math.round(r.y+r.height),String(v.style.text).slice(0,40)])
  }
 }
 }
 return {collect:collect.slice(0,60),slider,spans:spans.slice(-50),ech,zoom}
}

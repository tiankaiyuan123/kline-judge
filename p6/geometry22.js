() => {
 const out=[];
 if (!window.echarts?.getInstanceByDom) return out;
 for(const node of document.querySelectorAll('[_echarts_instance_]')){
   const chart=echarts.getInstanceByDom(node), rect=node.getBoundingClientRect();
   if(!chart || rect.height<60 || rect.width<180)continue;
   const objects=chart.getZr().storage.getDisplayList();
   const props=objects.filter(o=>!o.invisible&&!o.ignore).map(o=>{
      const r=o.getBoundingRect().clone();
      if(o.transform)r.applyTransform(o.transform);
      let label=String(o.style?.text??'');
      let group=o.parent,role='';
      for(let i=0;group && i<9;i++,group=group.parent){
        const info=group.__ecComponentInfo;
        if(info){role=info.mainType;break;}
      }
      return {type:o.type,role,spot:[rect.x+r.x,rect.y+r.y,rect.x+r.x+r.width,rect.y+r.y+r.height].map(Math.round),
        label:label.slice(0,50),event:!!o.onclick, cursor:o.cursor}
   }).filter(o=>o.label || o.event || o.role=='toolbox');
   out.push({rect:[rect.x,rect.y,rect.width,rect.height],props:props.slice(0,900)});
 }
 return out
}

(() => {
 const proto=CanvasRenderingContext2D.prototype, data=new Map();
 const toPoint=(c,x,y)=>{const m=c.getTransform(); return [m.a*x+m.c*y+m.e,m.b*x+m.d*y+m.f]};
 const bounds=points=>[Math.min(...points.map(v=>v[0])),Math.min(...points.map(v=>v[1])),Math.max(...points.map(v=>v[0])),Math.max(...points.map(v=>v[1]))];
 const box=(c,x,y,w,h)=>bounds([toPoint(c,x,y),toPoint(c,x+w,y+h)]);
 function hook(name,observe){
   const f=proto[name];
   if(!f)return;
   proto[name]=function(...args){
     const result=f.apply(this,args);
     try {
       if (!data.has(this))data.set(this,{path:[],frames:[],seen:[],n:0});
       const s=data.get(this); s.n++;
       observe(this,s,...args);
     }catch(_){}
     return result
   }
 }
 function rect(s,v){
   if(v[2]-v[0]<22||v[3]-v[1]<8||v[3]-v[1]>180)return;
   s.frames.push([s.n,v]); if(s.frames.length>18)s.frames.shift()
 }
 hook('clearRect',(c,s,x,y,w,h)=>{
   const r=box(c,x,y,w,h);
   if(r[2]-r[0]>.9*c.canvas.width&&r[3]-r[1]>.9*c.canvas.height){s.seen=[];s.frames=[]}
 });
 hook('beginPath',(c,s)=>{s.path=[];s.round=0});
 for(const key of ['moveTo','lineTo'])hook(key,(c,s,x,y)=>{if(s.path.length<20)s.path.push(toPoint(c,x,y))});
 hook('arcTo',(c,s,x,y)=>{if(s.path.length<20){s.path.push(toPoint(c,x,y));s.round++}});
 for(const key of ['rect','roundRect'])hook(key,(c,s,x,y,w,h)=>{
   s.path=[toPoint(c,x,y),toPoint(c,x+w,y),toPoint(c,x+w,y+h),toPoint(c,x,y+h)];s.round=4
 });
 for(const key of ['fill','stroke'])hook(key,(c,s,custom)=>{
   if(!custom&&s.round>=4&&s.path.length>=4)rect(s,bounds(s.path))
 });
 hook('fillRect',(c,s,x,y,w,h)=>rect(s,box(c,x,y,w,h)));
 hook('fillText',(c,s,txt,x,y,maxWidth)=>{
   const t=String(txt);
   if(!/最高|最低|区间[高低]|^[▲▼△▽ ]*[高低][:： ]|除息|成交量/.test(t))return;
   const m=c.measureText(t);
   if((maxWidth && maxWidth<m.width)||c.getTransform().b||c.getTransform().c)return;
   const glyph=box(c,x-m.actualBoundingBoxLeft,y-m.actualBoundingBoxAscent,
         m.actualBoundingBoxRight+m.actualBoundingBoxLeft,m.actualBoundingBoxAscent+m.actualBoundingBoxDescent);
   const unit=Math.abs(c.getTransform().a)||1;
   const pair=s.frames.slice().reverse().find(([i,b])=>s.n-i<=10 &&
       Math.abs((b[2]+b[0])-(glyph[0]+glyph[2]))<=18*unit &&
       (b[2]-b[0])>=glyph[2]-glyph[0]-2*unit && (b[2]-b[0])<=glyph[2]-glyph[0]+32*unit &&
       Math.abs((b[1]+b[3])-(glyph[1]+glyph[3]))<=18*unit);
   if(s.seen.length<100)s.seen.push({kind:/高/.test(t)?'high':/低/.test(t)?'low':/除息/.test(t)?'event':'volume',glyph,frame:pair?.[1]||null,baseline:c.textBaseline});
 });
 window.__labelInk=()=>{
   const labels=[];
   for(const [c,s] of data){
      const r=c.canvas.getBoundingClientRect();if(!r.width||!r.height)continue;
      const view=b=>b.map((z,i)=>Math.round(10*(i%2?r.y+z*r.height/c.canvas.height:r.x+z*r.width/c.canvas.width))/10);
      for(const v of s.seen){
        const glyph=view(v.glyph),frame=v.frame?view(v.frame):null;
        if(glyph[2]<0||glyph[0]>innerWidth||glyph[3]<0||glyph[1]>innerHeight)continue;
        const bottom=frame?Math.round((glyph[3]-frame[3])*10)/10:null;
        const top=frame?Math.round((frame[1]-glyph[1])*10)/10:null;
        labels.push({kind:v.kind,glyph,frame,top,bottom,baseline:v.baseline})
      }
   }
   return labels
 }
})();

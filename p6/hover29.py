"""A mandatory, independently evidenced hover clause for stage 4 of the K-line judge."""
from common import D,read,digest
from kline26 import save_once
from probe28 import package
from target26 import capture
import re,json
from copy import deepcopy

BASE=D/'edge_hover29'
HOVER=re.compile(r'悬[浮停]|指着(?:哪|某|一|那|每)|悬在|hover|mouse\s*over|(?:鼠标|指针|光标)(?:悬浮|悬停|放|停|移|指|划|滑|经过|靠近)|(?:移|放|指|划|滑)(?:上去|上来|过去|过来|过|到哪|到某|在某)|停在[每某那一]|移入|浮窗|浮层|tooltip|提示框',re.I)
WINDOW=re.compile(r'浮窗|浮层|提示框|悬浮(?:窗|框|卡|面板)|tooltip|弹[出窗]',re.I)
CLICK=re.compile('点击|点一下|点某|点按|单击|点开|轻点|双击')
NEG=re.compile(r'(?:别提供|别加|禁用|无需|无须|不用|不要|不必|不要求|不需要|不想要|禁止|不要有|无需提供|不做|不支持)(?:做|用|加|有|提供|设置|任何|鼠标|显示|实现|支持|再|专门|单独|图表|额外|的)*$')
def requirements(query):
    demand=[];window=False
    for s in re.split('[，。；、,;！？\n]',re.sub(r'[ \t]+','',query)):
        for m in HOVER.finditer(s):
            prefix=s[:m.start()]
            if re.search(r'(?:without|no|disable)(?:mouse)?$',prefix,re.I) or NEG.search(prefix) or re.match(r'(?:功能)?(?:不用|不需要|无需|不必|可以不做)',s[m.end():]):continue
            if WINDOW.fullmatch(m[0]) and CLICK.search(prefix) and not re.search('悬停|悬浮|hover',prefix,re.I):continue
            if m[0] in ('划过','滑过','移过','移上去','放上去','指上去','过去','移过去','划过去') and not re.search(r'日|天|鼠标|指针|光标|K|蜡烛|量|价|涨|跌|显示|看|高低|开收|浮|提示',s,re.I):continue
            demand.append(m[0])
            window |= any(not NEG.search(s[:w.start()]) and not CLICK.search(s[m.start():w.start()]) for w in WINDOW.finditer(s))
    return dict(required=bool(demand),window=window,terms=sorted(set(demand)))

# Measure the text itself against the viewport and the axis-specific clipping ancestors.
JS=r"""([x,y])=>{
 const boxes=[], visible=e=>e.checkVisibility({opacityProperty:true,visibilityProperty:true});
 const data=/日期|收盘|开盘|最低|最高|成交|涨跌|均价|开[：:\s]|收[：:\s]|OHLC|Open|Close|\d{2}[-\/.]\d{2}[-\/.]\d{2}/i;
 const round=n=>Math.round(n*10)/10;
 const loss=(b,l,t,r,d)=>[Math.max(0,l-b.left),Math.max(0,t-b.top),Math.max(0,b.right-r),Math.max(0,b.bottom-d)].map(round);
 const rect=b=>[b.left,b.top,b.right,b.bottom].map(round);
 for(const el of document.querySelectorAll('body *')){
  const cs=getComputedStyle(el);
  if(!['absolute','fixed'].includes(cs.position)&&!el.matches('[role=tooltip],svg g,svg text'))continue;
  if(!visible(el))continue;
  const b=el.getBoundingClientRect();
  if(b.width<22||b.height<10||b.width>700||b.height>440)continue;
  const text=(el.innerText||el.textContent||'').trim().replace(/\s+/g,' ');
  if(!text||text.length>540||!data.test(text)||!/\d/.test(text))continue;
  let l=0,t=0,r=innerWidth,d=innerHeight;
  for(let a=el.parentElement;a&&a!==document.documentElement;a=a.parentElement){
   const g=getComputedStyle(a),u=a.getBoundingClientRect();
   if(g.overflowX!=='visible'){l=Math.max(l,u.left+a.clientLeft);r=Math.min(r,u.left+a.clientLeft+a.clientWidth)}
   if(g.overflowY!=='visible'){t=Math.max(t,u.top+a.clientTop);d=Math.min(d,u.top+a.clientTop+a.clientHeight)}
  }
  const range=document.createRange();range.selectNodeContents(el);
  const z=range.getBoundingClientRect(),line=z.width>0&&z.height>0?z:b;
  boxes.push({box:rect(b),viewport:loss(b,0,0,innerWidth,innerHeight),clip:loss(b,l,t,r,d),
      textClip:loss(line,l,t,r,d),hash:text.split('').reduce((n,c)=>(Math.imul(n,31)+c.charCodeAt(0))|0,0),
      numeric:(text.match(/\d+[.]\d+/g)||[]).length});
  if(boxes.length>60)break;
 }
 return {size:[innerWidth,innerHeight],boxes};
}"""
def capture_hover(page,f,plot,snap,desc):
    desc['hover29']={}
    desc['retargeted']=[]
    for w,h in [(1280,900),(1100,720)]:
        page.set_viewport_size(dict(width=w,height=h))
        page.mouse.move(1,1)
        page.wait_for_timeout(550)
        plot.evaluate('e=>e.scrollIntoView({block:"center",inline:"center"})')
        page.wait_for_timeout(350)
        box=plot.bounding_box()
        if not box or box['x']+box['width']<=0 or box['x']>=w or box['width']>4*w or box['height']>4*h or box['y']+box['height']<=0 or box['y']>=h:
            choices=f.evaluate("""()=>Array.from(document.querySelectorAll('canvas,svg')).slice(0,90).map((e,i)=>{
                const b=e.getBoundingClientRect(); return [i, b.width>=240&&b.height>=90&&b.width<innerWidth*4&&b.height<innerHeight*4&&b.right>0&&b.left<innerWidth&&e.checkVisibility({opacityProperty:true,visibilityProperty:true})?Math.min(innerWidth,b.width)*Math.min(2*innerHeight,b.height):0]
            }).filter(t=>t[1]>0).sort((a,b)=>b[1]-a[1])""")
            if not choices:continue
            desc['retargeted'].append([w,choices[0][0]])
            plot=f.locator('canvas,svg').nth(choices[0][0])
            plot.evaluate('e=>e.scrollIntoView({block:"center",inline:"center"})')
            page.wait_for_timeout(320)
            box=plot.bounding_box()
            if not box:continue
        def point(k,x,y):
            name=f'w{w}_{k}'
            page.mouse.move(x,y,steps=3)
            page.wait_for_timeout(350)
            snap(name)
            o=f.evaluate(JS,[x,y])
            o['hit']=plot.evaluate("""(e,p)=>{
                const at=document.elementFromPoint(...p);
                if(!at)return false;
                if(e===at||e.contains(at))return true;
                // An event-transparent crosshair canvas may span the price and volume charts.
                const under=at.closest('canvas,svg');
                if(under && getComputedStyle(e).pointerEvents==='none'){
                  const u=under.getBoundingClientRect(),z=e.getBoundingClientRect();
                  if(u.width>z.width*.65&&u.height>40&&u.left>=z.left-30&&u.right<=z.right+30&&u.top>=z.top-30&&u.bottom<=z.bottom+30)return true;
                }
                const parent=e.parentElement, b=e.getBoundingClientRect(), r=at.getBoundingClientRect();
                return parent!==document.body && parent.contains(at) && b.left<=p[0]&&b.right>=p[0]&&b.top<=p[1]&&b.bottom>=p[1] &&
                  Math.abs(b.x-r.x)<60&&Math.abs(b.y-r.y)<55&&Math.abs(b.width-r.width)<95&&Math.abs(b.height-r.height)<110
            }""",[x,y])
            o['point']=[x,y]
            desc['hover29'][name]=o
        point('idle',1,1)
        for k,u,v in [('left',.19,.42),('right',.78,.42),('topL',.10,.07),('topR',.90,.07),('bottomL',.10,.93),('bottomR',.90,.93)]:
            if k in ('topL','bottomL'):
                plot.evaluate("""(el,top)=>{const r=el.getBoundingClientRect();
                   window.scrollBy({left:0,top:top?r.top-8:r.bottom-innerHeight+8,behavior:'instant'})}""",k=='topL')
                page.wait_for_timeout(280)
                box=plot.bounding_box()
                if not box:break
            x=round(box['x']+u*box['width']);y=round(box['y']+v*box['height'])
            if 0<x<w and 0<y<h:point(k,x,y)
        page.mouse.move(1,1)
def summarize(d):
    result=[]
    for k,o in d.items():
        if k.endswith('_idle'):continue
        idle=d[k.split('_')[0]+'_idle']['boxes']
        fresh=[b for b in o['boxes'] if not any(b['hash']==t['hash'] and abs(b['box'][0]-t['box'][0])<1 and abs((b['box'][3]-b['box'][1])-(t['box'][3]-t['box'][1]))<1 for t in idle)]
        result.append(dict(name=k,hit=o['hit'],dynamic=len(fresh),bounds=[dict(box=b['box'],window=b['viewport'],clip=b['clip'],text=b['textClip']) for b in fresh if max(b['clip']+b['textClip'])>0][:4]))
    return result
def collect(a,base=BASE):
    root=base/a
    ws,name=package(a)
    q=read(D/'originals'/a/'index.json')['query']
    req=requirements(q)
    sha=digest((ws/name).read_bytes())
    dest=root/'audit-v3.json'
    if not (root/'receipt.json').exists():capture(ws,name,root,local_probe=capture_hover)
    raw=read(root/'receipt.json')
    retry=not any(s['hit'] for s in raw['hover29'].values())
    if retry:
        root=root/'retarget'
        if not (root/'receipt.json').exists():capture(ws,name,root,local_probe=capture_hover)
        raw=read(root/'receipt.json')
    frames={k:digest((root/(k+'.jpg')).read_bytes()) for k in raw['hover29']}
    cases=summarize(raw['hover29'])
    result=dict(retarget=retry,html=sha,request=req,samples=cases,images=frames,errors=len(raw['errors']),blocked=len(raw['blocked']))
    save_once(dest,result)
    return result


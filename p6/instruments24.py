"""Switch local stock selectors in an isolated browser and retain visibly different charts."""
from common import *
import subprocess
ROOT=D/'instrument24'
def scan(page,f,center,snap,desc,out):
    controls=f.locator('button,[role="tab"],[role="button"],select,[data-sym],[data-symbol],[data-ticker],[data-stock]')
    # No raw names are used for choosing an individual instrument.
    targets=controls.evaluate_all(r"""els=>els.map((el,i)=>{
       if(!el.checkVisibility()||el.disabled||el.closest('form,a,[download]'))return null;
       const parent=el.parentElement;
       const tag=el.tagName;
       const txt=(el.innerText||'').trim();
       const context=[el.id,el.className,parent.id,parent.className,el.getAttribute('aria-label')].join(' ');
       const stock=/stock|symbol|ticker|security|company|asset|instrument|个股|证券|标的/i.test(context);
       const data=el.matches('[data-sym],[data-symbol],[data-ticker],[data-stock]');
       const code=/\b[0368]\d{5}\b/.test(txt);
       if(!(stock||data||code))return null;
       if(tag==='SELECT')return {i,options:[...el.options].map((v,j)=>!v.disabled&&v.value?j:-1).filter(j=>j>=0).slice(0,8)};
       if(!txt||txt.length>26||/刷新|登录|重置|分享|下载|导出|确认|提交|删除|保存|交易|链接|更多|还原|缩放|全屏|月$|年$|周$|日$|天$|^\d+[MDYW]$/i.test(txt))return null;
       if(!data&&!code&&parent.querySelectorAll('button,[role="tab"],[role="button"]').length<2)return null;
       return {i,options:[null]};
    }).filter(Boolean).slice(0,8)""")
    def chart_state(s):
        b=s['rect']
        return [v for v in s['geometry'] if not v.get('dom') and abs(v['bounds'][1]-b['y'])<8]
    seen=[chart_state(desc['states']['base'])]
    actions=desc['actions']
    for t in targets:
        for choice in t['options']:
            if len(actions)>=8:return
            key='instrument'+str(len(actions))
            entry={'control':t['i'],'choice':choice,'frame':key}
            actions.append(entry)
            try:
                el=controls.nth(t['i'])
                if choice is None:el.click(timeout=1250)
                else:el.select_option(index=choice,timeout=1250)
                page.mouse.move(1,1);page.wait_for_timeout(650)
                center();snap(key)
                obj=chart_state(desc['states'][key])
                entry['changed']=bool(obj and obj not in seen)
                if obj:seen.append(obj)
            except Exception as exc:entry['error']=type(exc).__name__
def one(a):
    if (ROOT/a/'receipt.json').is_file():return
    subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=60,check=True)
def review(a):
    root=ROOT/a
    if not (root/'receipt.json').exists():return [],{}
    rec=read(root/'receipt.json')
    from packet21 import issues
    from verify_geometry22 import detect
    details={}
    for act in rec['actions']:
        if not act.get('changed'):continue
        k=act['frame'];s=rec['states'][k]
        details[k]=dict(hints=issues(s),confirmed=detect({'base':s}))
        for t in details[k]['confirmed'].values():t['frame']=k
    order=sorted(details,key=lambda k:not (details[k]['confirmed'] or 'tickOverlap' in details[k]['hints']))
    return [(k,root/(k+'.jpg')) for k in order],details
def packet(a):
    frames,info=review(a)
    if not frames:return [],''
    return frames[:6],' instrument 为同一网页切换不同证券的图，逐张检查。不同证券价格不可互相比对，轴上价签和刻度需分开核验。线索 '+json.dumps({k:info[k] for k,_ in frames[:6]},ensure_ascii=False)[:1650]
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('id')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),ROOT/a,'instruments',.5,.5)
    else:
        for group in sys.argv[1:]:
            ids=read(D/'goal16'/(group+'.json'))
            with ThreadPoolExecutor(6) as pool:list(pool.map(one,ids))
            vals=[(i,len(review(a)[0])) for i,a in enumerate(ids) if read(ROOT/a/'receipt.json')['actions']]
            print(group,vals,flush=True)

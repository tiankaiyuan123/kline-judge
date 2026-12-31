"""One bounded agent loop for the highest-priority follow-up. Never run generated code."""
from pathlib import Path
import json,time
from common import read,digest
from kline26 import G,packet,save_once
from explore34 import validate as validate_tool, explore
from experts16 import validate
from draft31 import build

REQUEST = """
这次可自主补取一次证据。保持八项判据和当前专项的 items 结构，action 仍填 none。
判断前主动找反例。指针没命中不能认定交互失效，区间改变后要检查读数是否仍对应光标。
若原图已足够，输出 probe:null。只有一个具体疑点会改变本专项判定，且现有图不足以确认或排除时，输出
"probe":{"op":"hover","pane":"price","x":0.25,"y":0.45}，并用 question 简述要证实或推翻的现象。
op 可选 hover、drag、zoom。pane 可选 price、volume。x/y 是目标图内横纵比例，范围 0.02 至 0.98。
hover 比较左右读数，drag 观察横拖松手后的数据，zoom 检查偏移缩放。不要重复已有完整证据。"""
STOP = """
这是最后一次复判。只允许引用实际附图，不再申请操作。pointA 为原位置，pointB 是操作后，pointOut 为移出。
实测参数及命中信息如下。changedPixels 仅表示画面变化，十字线移动不证明数值更新。integrated=true 时量区位置是估计值，
未响应不足以单独判错。仅在图中确认真实缺陷才扣分。与前判不一致时，必须引用新图给出可定位的依据。"""

def checked(value,role,imgs,*,last=False,prior=None):
    names={k for k,_ in imgs}
    validate(value,role,names)
    if any(t['frame'] not in names for t in value['items']):raise ValueError('frame not supplied')
    if value.get('probe') is not None:
        if last:raise ValueError('agent round limit')
        validate_tool(value['probe'])
        if not isinstance(value.get('question'),str) or not value['question'].strip():
            raise ValueError('missing tool purpose')
    if prior is not None:
        labels={t['id']:t['label'] for t in prior['items']}
        for t in value['items']:
            if t['label']!=labels[t['id']] and t['frame'] not in ('pointA','pointB','pointOut'):
                raise ValueError('changed score without fresh evidence')

def pack(imgs,prior,extra):
    pinned={t['frame'] for t in prior['items']}|{'base'}
    ordered=sorted(imgs,key=lambda pair:pair[0] not in pinned)
    keep=ordered[:12-len(extra)]
    if not {t['frame'] for t in prior['items']}<={n for n,_ in keep}:
        raise ValueError('lost cited evidence')
    return keep+extra

def step(client,slots,run,a,role,prompt,imgs,audit):
    """Only the case worker occupies this function. Network waits hold no browser permits."""
    root=G/run
    first='inspect-'+role+'-'+a
    last='follow-'+role+'-'+a
    value=client.call(run,first,prompt.replace('本次为最后复核','本次为专项复核')+REQUEST,imgs,
                      lambda z:checked(z,role,imgs))
    checked(value,role,imgs)
    trace=dict(request=packet(root,first)['request'],probe=value.get('probe'),extraCalls=0)
    audit['adaptive']=trace
    if trace['probe']:
        spec=trace['probe']
        with slots:
            start=time.monotonic()
            pics,obs=explore(a,spec,root/'explore'/a/role)
            trace.update(seconds=round(time.monotonic()-start,3),steps=obs['steps'])
        if pics:
            combined=pack(imgs,value,pics)
            prior=[(t['id'],t['label'],t['frame']) for t in value['items']]
            context=dict(tool=spec,hit=obs['steps'][obs['selected']],question=value['question'][:150],
                         prior=prior,frames=[k for k,_ in combined])
            msg=prompt+STOP+json.dumps(context,ensure_ascii=False)
            def check(z):checked(z,role,combined,last=True,prior=value)
            result=client.call(run,last,msg,combined,check)
            check(result)
            trace.update(extraCalls=1,decision='rechecked',initialFrames=audit['sentFrames'])
            audit['sentFrames']=context['frames']
            audit['attempts'].append(dict(op=spec['op'],frames=[k for k,_ in pics]))
        else:
            # Do not turn a failed mandatory evidence request into a pass.
            raise ValueError('adaptive tool did not obtain reliable evidence')
    else:
        trace['decision']='sufficient'
        save_once(root/(last+'.json'),read(root/(first+'.json')))
    save_once(root/('actions-'+role+'-'+a+'.json'),audit)

def prepare_step(run,a,role,action):
    prior=read(G/run/(role+'-'+a+'.json'))['value']
    return build(run,a,role,action,prior)

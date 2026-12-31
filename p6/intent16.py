"""Retain only chart requirement vocabulary, dates and windows in requests."""
import re,json
from inputs15 import page
from neon16 import D,G,read
WORDS=r'年报|财报|同比|营业收入|营收|净利润|年化|不需要|不用|不必|无需|不要|除了|只要|要求|必须|最好|同时|重点|支持|最近|近|年初至今|今年以来|日线|蜡烛图|K线|分时|成交量|成交额|量柱|量能|鼠标|悬停|悬浮|提示框|浮窗|弹窗|点选|点击|十字线|缩放|放大|缩小|滚轮|双指|拖动|拖选|平移|滑动|滑块|时间范围|切换|重置|交互|动态|最高价|最低价|最高点|最低点|最高|最低|极值|标记|标注|标出|均线|前复权|后复权|不复权|复权|开高低收|开盘|收盘|振幅|涨跌幅|日期|价格|网页|手机|移动端|折线|回撤|基准线|红涨绿跌|绿涨红跌|MA\s*\d{1,3}|MACD|RSI|20\d\d[-年/]\d{1,2}[-月/]\d{1,2}|[一二三四五六七八九十半0-9]{1,4}个?(?:交易日|个月|月|年|日|天|周)|[。，；、？]'
def tokens(a):
    q,_=page(a)
    return ' '.join(re.findall(WORDS,q,re.I))[:460]
def spec(c,run,ids):
    prompt='''仅解析金融图表验收要求。输入是每题按顺序保留的要求词，缺失部分不推测。分别区分日期区间、显示组件、交互和标记，注意否定及分析请求不一定要求画在图上。只输出 JSON {"requirements":[{"index":0,"must":["K线"],"window":"未指定","optional":[]}] }。每题一项，index 与输入一致，标签简短，只列原文明确要求，严禁补入习惯性要求。''' +json.dumps(dict(enumerate(map(tokens,ids))),ensure_ascii=False)
    def validate(v):
        r=v['requirements']
        if sorted(t['index'] for t in r)!=list(range(len(ids))) or not all(isinstance(t['must'],list) and isinstance(t['optional'],list) and isinstance(t['window'],str) for t in r):raise ValueError('requirements')
    key='spec-'+__import__('hashlib').sha256('|'.join(ids).encode()).hexdigest()[:12]
    r=c.call(run,key,prompt,validate=validate)
    for t in r['requirements']:
        path=G/run/('intent-'+ids[t['index']]+'.json')
        val={k:t[k] for k in ['must','optional','window']}
        if path.exists() and read(path)!=val:raise ValueError('conflicting intent')
        path.write_text(json.dumps(val,ensure_ascii=False))

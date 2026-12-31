"""V34.1. Apply the same readable-content rule to autonomous and mandatory hover checks."""
import re
from pipeline34 import judge as judge34

READABILITY = """
浮窗越出图卡或浏览器边缘时，必须逐字确认是否损失内容。仅圆角、边框、阴影或留白被截，日期和行情仍读得全，不扣分。
若本次把交互项 id=4 判为 0，必须在该条 item 增加 impact，取值 text（文字或数字确实缺失）、
wrong（日期或读数错误）、control（操作失效）或 obscured（关键信息被遮住读不清）。
在 reason 中具体写明丢失或受影响的字段，或哪项操作怎样失效。不得因为装饰越界改判。
只判断本次给出的图片。没有检查的其他位置不推断。"""

COSMETIC=re.compile('边框|圆角|阴影|留白|外框')
SUBSTANTIVE=re.compile('读不|看不|缺字|挡住|不完整|不可读|截去|缺失|少了|遮挡|丢失|无法|未更新|不变|不符|无反应|无响应|错位|残留|半截|半个|半行|仅露|[价量数字段行文].{0,4}(?:被截|裁掉|截断|被裁)')

def verify(value):
    for item in value['items']:
        if item['id']!=4 or item['label']:continue
        if item.get('impact') not in ('text','wrong','control','obscured'):
            raise ValueError('interaction failure requires observable impact')
        reason=item['reason']
        if COSMETIC.search(reason) and not SUBSTANTIVE.search(reason):
            raise ValueError('cosmetic clipping is insufficient evidence')

class Readability:
    def __init__(self,core):
        self.core=core
    def call(self,run,task,prompt,images=(),validate=None):
        if not (task.startswith('follow-interaction-') and {'pointA','pointB','pointOut'}<={k for k,_ in images}):
            return self.core.call(run,task,prompt,images,validate)
        def check(z):
            if validate:validate(z)
            verify(z)
        result=self.core.call(run,task,prompt+READABILITY,images,check)
        check(result)
        return result

def judge(client,pool,slots,run,row,ts):
    ts['adaptive_version']='34.1'
    return judge34(Readability(client),pool,slots,run,row,ts)

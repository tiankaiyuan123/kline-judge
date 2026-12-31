"""Rank same-width hover triplets without changing evidence limits or issuing requests."""
from PIL import Image, ImageChops


def activity(paths):
    images = []
    for path in paths:
        with Image.open(path) as image:
            images.append(image.convert('L').resize((200,130)))
    def score(frame):
        delta = ImageChops.difference(images[0],frame)
        center = delta.crop((18,12,182,110))
        total = sum(delta.histogram()[24:])
        edge = total-sum(center.histogram()[24:])
        return edge/max(300,total)
    return sum(score(img) for img in images[1:])


def widths(audit, root):
    if audit.get('errors') or audit.get('blocked'):
        return ()
    scores = {}
    for width in (1280,1100):
        prefix = f'w{width}_'
        hits = [s for s in audit['samples'] if s['name'] in (prefix+'left',prefix+'right') and s['hit']]
        paths = [root/(prefix+k+'.jpg') for k in ('idle','left','right')]
        if len(hits)!=2 or not all(p.is_file() for p in paths):
            continue
        clipped = sum(bool(s.get('bounds')) for s in hits)
        scores[width] = (clipped,activity(paths))
    if len(scores)==2 and scores[1280][0]==scores[1100][0] and scores[1100][1]-scores[1280][1]<.10:
        return [1280,1100]
    return sorted(scores,key=scores.get,reverse=True)


def hint(result):
    evidence = []
    if result['rows']=='candidate':
        from probe40 import split
        examples = [s for s in result['samples'] if split(s['days'])]
        evidence.extend(f"实体横坐标 {s['box'][0]}–{s['box'][2]}，左中右重复读数 " +
                        '/'.join(s['days']) for s in examples[:2])
    if 'rubrics' in result and not result['errors']:
        for finding in result['rubrics']['findings']:
            evidence.append(finding['why'][:200])
    for field in (() if 'rubrics' in result else ('period','range')):
        if result[field]=='candidate':
            steps = result['steps'][field]
            evidence.append('→'.join(s['label'] for s in steps)+' 选中状态往返变化，主图像素完全相同，'
                            f"可见日期跨度 {steps[0]['span']} 天")
    if not evidence:
        return ''
    return ('\n离线交互复查线索，坐标为 1280×900 初始视口。须核对日期归属、历史范围及实际影响，'
            '仅凭线索不得扣分。'+'。'.join(evidence))

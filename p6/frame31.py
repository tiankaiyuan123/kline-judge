"""Constrain the hover references to the provided images. Never synthesize a citation."""
def references(prompt,task,images):
    names=[k for k,_ in images]
    clause='优先同时引用 priceLeft 和 priceRight 等同一区域左右悬停图。'
    if not task.startswith('interaction-') or clause not in prompt:return prompt
    if {'priceLeft','priceRight'}<=set(names):return prompt
    return prompt.replace(clause,'本次未附齐左右悬停对照图。只允许从下列真实图片名中引用，frames 至少选两张不同图片，不能杜撰未附图名。若无从判断，填 uncertain 并说明缺哪些对照，由独立复测检查。图片名 '+', '.join(names)+'。')

from __future__ import annotations
from collections import defaultdict
import re
from common import legacy_words

alias_re=re.compile(r'^\$([^$]+)\$$')
by_lang=defaultdict(dict); errors=[]; aliases=0
for lang, _, _, key, value in legacy_words(errors):
    by_lang[lang][key] = value
for lang,mapping in by_lang.items():
    graph={}
    for key,value in mapping.items():
        m=alias_re.match(value)
        if m:
            aliases+=1; target=m.group(1); graph[key]=target
            if target.startswith('CBIO_') and target not in mapping:
                errors.append(f'{lang}: CBIO别名目标缺失 {key} -> {target}')
    state={}; trail=[]
    def visit(k):
        state[k]=1; trail.append(k)
        t=graph.get(k)
        if t in graph:
            if state.get(t)==1:
                i=trail.index(t); errors.append(f'{lang}: 别名循环: {" -> ".join(trail[i:]+[t])}')
            elif state.get(t,0)==0: visit(t)
        trail.pop(); state[k]=2
    for k in graph:
        if state.get(k,0)==0: visit(k)
for e in errors: print('ERROR',e)
print(f'aliases: aliases={aliases} errors={len(errors)}')
raise SystemExit(1 if errors else 0)

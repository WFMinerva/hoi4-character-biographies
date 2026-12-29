"""Verify the actual archive against the project parser, original scripts and game definitions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from rc04 import (ROOT,OUT,MAIN,ZIP,RESTORE,SOURCE,LANG,BASE,rows,read,sha,require,
                  unpack,index,dump,body,decode,route,rebuild)
import receipt_pack as project
import receipt_fonts


def verify(ref):
    dest = OUT/'rc04'
    actual = rebuild()
    for n,b in actual.items():
        require((dest/n).read_bytes()==b, 'not reproducible '+n)
    files = unpack(actual[ZIP])
    routes = index(rows(dest/'keys.jsonl'))
    active = {k:r['emitted_target'] for k,r in routes.items() if r['active']}
    original = (ROOT/'releases'/ZIP).read_bytes()
    require(sha(original)=='9b199e4f79dee381be9f03eeeea6e502324d074b0a9cc4f65ce33eedb25bdacb','stable')
    stable = unpack(original)
    # Reconstruct directly from the stable package instead of replaying the RC03 delta.
    seq = stable[MAIN].splitlines(keepends=True)
    removed = [(16,21),(88,93),(2879,2893),(2894,2908)]
    skip = {i for a,b in removed for i in range(a,b+1)}
    require(b''.join(s for i,s in enumerate(seq,1) if i not in skip)==files[MAIN], 'stable script delta')
    counts = Counter()
    writes = Counter()
    for path in (project.MAIN,project.SEVEN):
        raw = files['china_bio_v2.0/'+path]
        parsed = project.parse_script(project.check_text(path,raw),{'set_leader_description','desc'})
        for a in parsed.assignments:
            k = a.value.strip('"')
            require(k in active,'script '+k)
            writes[k]+=1
            counts[a.ancestors[1]+'/'+a.field]+=1
    require(writes==Counter({k:v['script_writes'] for k,v in routes.items()}) and
            writes['CBIO_KAL_im_badmayev_desc']==1 and writes.total()==1742,'script coverage')
    books = project.extract({k.removeprefix('china_bio_v2.0/'):v for k,v in files.items() if k.endswith('.yml')})
    game = {}
    for k,t in RESTORE.items():
        if not t:
            continue
        name = k.removesuffix('_desc')
        path = 'common/characters/'+k[:3]+'.txt'
        text = read(ref/path)
        part = re.search(r'(?m)^\s*'+name+r'\s*=\s*\{',text)
        require(part and active[k]==t and not active[t], k)
        block = text[part.end():].split('\n\t}',1)[0]
        role = r'country_leader\s*=\s*\{\s*ideology\s*=\s*leninism' if k[:3]=='KAL' else r'idea_token\s*=\s*'+name+r'\b'
        require(re.search(role,block), 'game role '+name)
        game[k] = dict(path=path,sha=sha((ref/path).read_bytes()),line=text.count('\n',0,part.start())+1,
                       entry=t,assignment=writes[t],kind='leader' if k[:3]=='KAL' else 'advisor')
        for key in (k,t):
            member = [n for n,v in stable.items() if n.endswith('.yml') and
                      re.search(rb'(?m)^\s*'+key.encode()+rb':',v)]
            require(len(member)==1 and (key+':').encode() in files[member[0]],'original file '+key)
    project.check_origins(ref,routes,index(rows(project.SRC/'names.jsonl')))
    cov,metadata=receipt_fonts.fonts(ref)
    fonts=[]
    for l in LANG:
        book=books[l]
        require(book.keys() & routes.keys()==active.keys(),'key set')
        for k in active:
            raw=book[k]
            end=route(k,active)[-1]
            require(sha(raw)==routes[k][l+'_value_sha'] and
                    sha(body(decode(book[end]),l))==routes[k][l+'_sha'], 'text '+k)
            if active[k]:
                require(raw.split('$')[-2]==active[k],'target')
            else:
                require('$' not in raw,'placeholder')
        for k,v in book.items():
            require(not (set(project.PLACEHOLDER.findall(v)) & (routes.keys()-active.keys())), 'off '+k)
        chars=Counter(ch for s in book.values() for ch in s if ord(ch)>127)
        for (lang,label),points in cov.items():
            if lang!=l:
                continue
            missing=sorted(ch for ch in chars if ord(ch) not in points)
            require(not missing, l+' '+label+' '+str(missing))
            fonts.append(dict(language=l,font=label,keys=len(book),non_ascii=len(chars),missing=missing))
    return dict(sha256=sha(actual[ZIP]),test_only=True,game_verified=False,release_approved=False,
                verified_zh=len(active),verified_en=len(active),script=counts,assignments=writes.total(),
                direct_keys=len(writes),stable_sha=sha(original),stable_line_ranges_removed=removed,
                restored=game,fonts=fonts,indexes=metadata,source=sha((SOURCE/'source.json').read_bytes()))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('vanilla',type=Path)
    cli.add_argument('--apply',action='store_true')
    args=cli.parse_args()
    report=verify(args.vanilla)
    if args.apply:
        with (OUT/'offline.json').open('xb') as out:
            out.write(dump(report))
    print(report['sha256'],report['script'],report['fonts'])

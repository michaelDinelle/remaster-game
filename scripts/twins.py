"""struct names that several .cpp files define for themselves, outside of an unnamed namespace: the linker takes them for one"""
import re,sys,pathlib,collections
for root in sys.argv[1:]:
    seen=collections.defaultdict(dict)
    for f in pathlib.Path(root).rglob('*.cpp'):
        t=f.read_text(errors='replace'); depth=0; anon=[]
        for l in t.split('\n'):
            s=re.sub(r'"(\\.|[^"\\])*"|\'(\\.|[^\'\\])*\'|//.*','',l)
            if re.match(r'\s*namespace\s*\{',s): anon.append(depth)
            m=re.match(r'(?:template\s*<[^>]*>\s*)?(?:static\s+)?struct\s+(\w+)\b(?!\s*;)[^;=(]*\{',s)
            if m and depth==(len(anon)) and not anon: seen[m[1]][f.name]=1
            depth+=s.count('{')-s.count('}')
            while anon and depth<=anon[-1]: anon.pop()
    print(root.split('/')[3],{k:list(v) for k,v in seen.items() if len(v)>1})

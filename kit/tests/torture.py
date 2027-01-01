"""Does a translated program do what a real x86 does? The same file is built twice: for 32-bit Windows, which is then translated, and for an Intel Mac,
which Rosetta runs. Every instruction gets numbers that hurt, and both answers must be the same to the last bit.
Usage: torture.py WORK [PYTHON]   WORK is a folder for what is built; needs zig and, for PYTHON, capstone and pefile"""

import pathlib, re, struct, subprocess, sys

here, work = pathlib.Path(__file__).resolve().parent, pathlib.Path(sys.argv[1])
python = sys.argv[2] if len(sys.argv) > 2 else sys.executable
work.mkdir(parents=True, exist_ok=True)
INTS = '{0,1,2,3,0x7f,0x80,0xff,0x100,0x7fff,0x8000,0xffff,0x10000,0x7fffffff,0x80000000u,0xffffffffu,0x12345678,0xdeadbeefu,0x55aa55aa,31,32,33}'
C, O, P, S, Z = 1, 2048, 4, 128, 64
ALL = C | O | P | S | Z
tests = []  # the body of a loop over a and b. F: the flags worth comparing


def two(name, sizes='lwb', flags=ALL, ro=False, carry=''):
    for s in sizes:
        r = {'l': 'k', 'w': 'w', 'b': 'b'}[s]
        q = 'q' if s == 'b' else 'r'
        for kind in ('r', 'm'):
            out = f'"+{q}"(x)' if kind == 'r' else '"+m"(x)'
            d = f'%{r}0' if kind == 'r' else '%0'
            tests.append(f'u32 x=a; FL v=0; asm volatile("{carry}{name}{s} %{r}2,{d}\\n\\t" GETF :{out},[v]"=&r"(v):"{q}"(b):"cc","memory"); OUT(x); OUT((u32)v&{flags});')


for n in ('add', 'sub', 'cmp'):
    two(n)
for n in ('and', 'or', 'xor', 'test'):
    two(n)
for n in ('adc', 'sbb'):
    two(n, carry='stc\\n\\t')
    two(n, carry='clc\\n\\t')
for n in ('bt', 'bts', 'btr', 'btc'):
    for s, k in (('l', 'k'), ('w', 'w')):
        tests.append(f'u32 x=a; FL v=0; asm volatile("{n}{s} %{k}2,%{k}0\\n\\t" GETF :"+r"(x),[v]"=&r"(v):"r"(b):"cc","memory"); OUT(x); OUT((u32)v&1);')
        tests.append(f'u32 x[8]={{a,b,a^b,~a,a+b,7,9,1}}; FL v=0; asm volatile("{n}{s} %{k}2,%0\\n\\t" GETF :"+m"(x[4]),[v]"=&r"(v):"r"((u32)((s32)(b<<26)>>26)):"cc","memory"); for(int k=0;k<8;k++)OUT(x[k]); OUT((u32)v&1);')
        tests.append(f'u32 x=a; FL v=0; asm volatile("{n}{s} $13,%0\\n\\t" GETF :"+m"(x),[v]"=&r"(v)::"cc","memory"); OUT(x); OUT((u32)v&1);')
for n in ('neg', 'not', 'inc', 'dec'):
    for s, k in (('l', 'k'), ('w', 'w'), ('b', 'b')):
        f = {'not': 0, 'inc': ALL & ~C, 'dec': ALL & ~C}.get(n, ALL)
        tests.append(f'u32 x=a; FL v=0; asm volatile("{n}{s} %{k}0\\n\\t" GETF :"+q"(x),[v]"=&r"(v)::"cc"); OUT(x); OUT((u32)v&{f});')
for n in ('shl', 'shr', 'sar', 'rol', 'ror', 'rcl', 'rcr'):
    for s, k, w in (('l', 'k', 32), ('w', 'w', 16), ('b', 'b', 8)):
        turn = n[0] == 'r'
        good = f'(b&31)<{w}' if not turn else '1'
        f = f'((b&31)==1?{O | C if turn else ALL}:(b&31)==0?0:{C if turn else C | S | Z | P})'
        tests.append(f'if(!({good}))continue; u32 x=a; FL v=0; asm volatile("stc\\n\\t{n}{s} %%cl,%{k}0\\n\\t" GETF :"+q"(x),[v]"=&r"(v):"c"(b):"cc"); OUT(x); OUT((u32)v&{f});')
        tests.append(f'u32 x=a; FL v=0; asm volatile("clc\\n\\t{n}{s} $1,%0\\n\\t" GETF :"+m"(x),[v]"=&r"(v)::"cc"); OUT(x); OUT((u32)v&{O | C if turn else ALL});')
for n in ('shld', 'shrd'):
    for s, k, w in (('l', 'k', 32), ('w', 'w', 16)):
        tests.append(f'if((c&31)>={w}||!(c&31))continue; u32 x=a; FL v=0; asm volatile("{n}{s} %%cl,%{k}2,%{k}0\\n\\t" GETF :"+r"(x),[v]"=&r"(v):"r"(b),"c"(c):"cc"); OUT(x); OUT((u32)v&{C | S | Z | P});')
for cc in 'o no b ae e ne be a s ns p np l ge le g'.split():
    tests.append(f'u32 x=a,y=b; u8 z; asm volatile("cmpl %2,%0\\n\\tcmov{cc}l %2,%0\\n\\tset{cc} %1" :"+r"(x),"=q"(z):"r"(y):"cc"); OUT(x); OUT(z);')
    tests.append(f'u32 x=a; u8 z=0; asm volatile("testb %b1,%b0\\n\\tj{cc} 1f\\n\\tincl %0\\n1:\\tset{cc} %1" :"+q"(x),"+q"(z)::"cc"); OUT(x); OUT(z);')
for cc in ('b', 'z', 's', 'p', 'o'):  # a function that answers with a flag, directly and through another
    tests.append(f'u32 x=a; u8 y,z; asm volatile("call 1f\\n\\tset{cc} %1\\n\\tcall 3f\\n\\tset{cc} %2\\n\\tjmp 2f\\n3:\\taddl $3,%0\\n\\tcall 1f\\n\\tret\\n1:\\tcmpl %3,%0\\n\\tret\\n2:" :"+r"(x),"=&q"(y),"=&q"(z):"r"(b):"cc","memory"); OUT(x); OUT(y); OUT(z);')
for s, k in (('l', 'k'), ('w', 'w'), ('b', 'b')):
    for start in ('a', 'c'):
        tests.append(f'u32 m=a,x={start}; FL v=0; asm volatile("lock; cmpxchg{s} %{k}3,%0\\n\\t" GETF :"+m"(m),"+a"(x),[v]"=&r"(v):"q"(b):"cc"); OUT(m); OUT(x); OUT((u32)v&{ALL if start == "a" else Z});')  # Rosetta subtracts the wrong way round
    tests.append(f'u32 m=a,x=b; FL v=0; asm volatile("lock; xadd{s} %{k}1,%0\\n\\t" GETF :"+m"(m),"+q"(x),[v]"=&r"(v)::"cc"); OUT(m); OUT(x); OUT((u32)v&{ALL});')
    tests.append(f'u32 m=a,x=b; asm volatile("xchg{s} %{k}1,%0" :"+m"(m),"+q"(x)); OUT(m); OUT(x);')
tests.append('u64 m=(u64)b<<32|a; u32 d=c&1?b:c,x=a; u8 z; asm volatile("cmpxchg8b %0\\n\\tsete %3" :"+m"(m),"+d"(d),"+a"(x),"=m"(z):"b"(7),"c"(9):"cc"); OUT((u32)m); OUT((u32)(m>>32)); OUT(d); OUT(x); OUT(z);')
for s, k in (('l', 'k'), ('w', 'w'), ('b', 'b')):
    for n in ('mul', 'imul'):
        tests.append(f'u32 x=a,d=c; FL v=0; asm volatile("{n}{s} %{k}3\\n\\t" GETF :"+a"(x),"+d"(d),[v]"=&r"(v):"q"(b):"cc"); OUT(x); OUT(d); OUT((u32)v&{C | O});')
    if s != 'b':
        tests.append(f'u32 x=a; FL v=0; asm volatile("imul{s} %{k}2,%{k}0\\n\\t" GETF :"+r"(x),[v]"=&r"(v):"r"(b):"cc"); OUT(x); OUT((u32)v&{C | O});')
        tests.append(f'u32 x=a; FL v=0; asm volatile("imul{s} $-77,%{k}2,%{k}0\\n\\t" GETF :"+r"(x),[v]"=&r"(v):"r"(b):"cc"); OUT(x); OUT((u32)v&{C | O});')
        tests.append(f'if(!(b&{"0xffff" if s == "w" else "~0u"}))continue; u32 x=a,y=0; asm volatile("bsf{s} %{k}1,%{k}0" :"+r"(x):"r"(b):"cc"); asm volatile("bsr{s} %{k}1,%{k}0" :"+r"(y):"r"(b):"cc"); OUT(x); OUT(y);')
tests += [
    'if(!b||c%b!=c)continue; u32 x=a,d=c; asm volatile("divl %2" :"+a"(x),"+d"(d):"r"(b):"cc"); OUT(x); OUT(d);',
    'if(!b||(a==0x80000000u&&b==~0u))continue; u32 x=a,d=(s32)a>>31; asm volatile("idivl %2" :"+a"(x),"+d"(d):"r"(b):"cc"); OUT(x); OUT(d);',
    'if(!(b&0xffff))continue; u32 x=a,d=0; asm volatile("divw %w2" :"+a"(x),"+d"(d):"r"(b):"cc"); OUT(x); OUT(d);',
    'if(!(b&0xff)||(a>>8&0xff)>=(b&0xff))continue; u32 x=a; asm volatile("divb %b1" :"+a"(x):"q"(b):"cc"); OUT(x);',
    'u32 x=a; asm volatile("bswapl %0" :"+r"(x)); OUT(x); asm volatile("cbtw" :"+a"(x)); OUT(x); asm volatile("cwtl" :"+a"(x)); OUT(x); u32 d=c; asm volatile("cwtd" :"+d"(d):"a"(x)); OUT(d); asm volatile("cltd" :"=d"(d):"a"(x)); OUT(d);',
    'u32 x; asm volatile("movsbl %b1,%0" :"=r"(x):"q"(a)); OUT(x); asm volatile("movzwl %w1,%0" :"=r"(x):"r"(a)); OUT(x); asm volatile("movswl %w1,%0" :"=r"(x):"r"(a)); OUT(x); x=b; asm volatile("movsbw %b1,%w0" :"+r"(x):"q"(a)); OUT(x);',
    'u32 x=a; asm volatile("sahf\\n\\tlahf" :"+a"(x)::"cc"); OUT(x&0xd5ff&~0x1000u);',
    'u32 x=a; u8 z; asm volatile("cmpl %2,%0\\n\\tpushf\\n\\taddl $5,%0\\n\\tpopf\\n\\tsetbe %1" :"+r"(x),"=q"(z):"r"(b):"cc"); OUT(x); OUT(z);',
]
for n, unit in (('movs', 1), ('stos', 1), ('movs', 4), ('stos', 4), ('movs', 2), ('stos', 2)):
    for back in ('', 'std'):
        tests.append(f'u8 x[96],y[96]; for(int k=0;k<96;k++)x[k]=k*7+a,y[k]=k^b; void*s=x+40,*d=y+44; FL n=c%9; asm volatile("{back}\\n\\trep; {n}{ {1: "b", 2: "w", 4: "l"}[unit]}\\n\\tcld" :"+S"(s),"+D"(d),"+c"(n):"a"(a):"cc","memory"); for(int k=0;k<96;k+=4)OUT(*(u32*)(y+k)); OUT((u32)((u8*)d-y)); OUT((u32)((u8*)s-x)); OUT((u32)n);')
for n, r in (('cmpsb', 'repe'), ('cmpsl', 'repe'), ('scasb', 'repne'), ('scasb', 'repe'), ('cmpsw', 'repne'), ('scasl', 'repne')):
    tests.append(f'u8 x[64],y[64]; for(int k=0;k<64;k++)x[k]=(a>>(k&31))&1,y[k]=(a>>(k&31))&1; x[b%40]^=1; void*s=x,*d=y; FL n=c%12; u8 z=2,w=2; asm volatile("{r}; {n}\\n\\tsete %3\\n\\tsetb %4" :"+S"(s),"+D"(d),"+c"(n),"=m"(z),"=m"(w):"a"(a&0x1010101):"cc","memory"); if(c%12){{OUT(z);OUT(w);}} OUT((u32)((u8*)d-y)); OUT((u32)((u8*)s-x)); OUT((u32)n);')

vec = []  # V x, y: 16 bytes each, and the integer a
WHOLE = '''paddb paddw paddd paddq psubb psubw psubd psubq paddsb paddsw paddusb paddusw psubsb psubsw psubusb psubusw pmullw pmulhw pmulhuw pmuludq pavgb pavgw
pminub pmaxub pminsw pmaxsw pcmpeqb pcmpeqw pcmpeqd pcmpgtb pcmpgtw pcmpgtd pand pandn por pxor punpcklbw punpcklwd punpckldq punpckhbw punpckhwd punpckhdq packsswb packssdw
packuswb pmaddwd psadbw psllw pslld psllq psrlw psrld psrlq psraw psrad'''.split()
for n in WHOLE:
    small = 'y.q[0]&=63; y.q[1]=0;' if re.match('ps[lr][la]', n) else ''
    vec.append(f'{small}asm volatile("{n} %1,%0" :"+x"(x.x):"x"(y.x)); VOUT(x);')
    vec.append(f'{small}asm volatile("movq %0,%%mm1\\n\\tmovq %1,%%mm2\\n\\t{n} %%mm2,%%mm1\\n\\tmovq %%mm1,%0\\n\\temms" :"+m"(x.q[0]):"m"(y.q[0]):"mm1","mm2"); VOUT(x);')
for n in 'punpcklqdq punpckhqdq unpcklps unpckhps unpcklpd unpckhpd andps andpd andnps andnpd orps orpd xorps xorpd movhlps movlhps movss movsd movaps movq movdqa'.split():
    vec.append(f'asm volatile("{n} %1,%0" :"+x"(x.x):"x"(y.x)); VOUT(x);')
for n in 'add sub mul div min max sqrt'.split():
    for t in ('ps', 'ss', 'pd', 'sd'):
        vec.append(f'asm volatile("{n}{t} %1,%0" :"+x"(x.x):"x"(y.x)); {"F" if t[1] == "s" else "D"}OUT(x);')
for n in 'eq lt le unord neq nlt nle ord'.split():
    for t in ('ps', 'ss', 'pd', 'sd'):
        vec.append(f'asm volatile("cmp{n}{t} %1,%0" :"+x"(x.x):"x"(y.x)); {"VOUT(x)" if t[0] == "p" else "OUT(x.d[0])"};')
for n in 'cvtdq2ps cvtps2dq cvttps2dq cvtdq2pd cvtpd2dq cvttpd2dq cvtps2pd cvtpd2ps'.split():
    vec.append(f'asm volatile("{n} %1,%0" :"+x"(x.x):"x"(y.x)); {"D" if n.endswith("pd") else "F" if n.endswith("ps") else "V"}OUT(x);')
for n in 'movddup movshdup movsldup addsubps addsubpd haddps haddpd hsubps hsubpd'.split():
    vec.append(f'asm volatile("{n} %1,%0" :"+x"(x.x):"x"(y.x)); {"V" if n[0] == "m" else "F" if n[-1] == "s" else "D"}OUT(x);')
for n in 'cvtss2sd cvtsd2ss'.split():
    vec.append(f'asm volatile("{n} %1,%0" :"+x"(x.x):"x"(y.x)); {"D" if n == "cvtss2sd" else "F"}OUT(x);')
for n in 'cvtss2si cvttss2si cvtsd2si cvttsd2si movmskps movmskpd pmovmskb'.split():
    vec.append(f'u32 v; asm volatile("{n} %1,%k0" :"=r"(v):"x"(y.x)); OUT(v);')
    if n[0] == 'c':
        vec.append(f'u32 v; asm volatile("{n} %1,%k0" :"=r"(v):"m"(y.x)); OUT(v);')
for n in ('cvtsi2ss', 'cvtsi2sd'):
    vec.append(f'asm volatile("{n}l %k1,%0" :"+x"(x.x):"r"(a)); {"F" if n[-1] == "s" else "D"}OUT(x);')
for n in 'comiss ucomiss comisd ucomisd'.split():
    vec.append(f'u8 p,q,r; asm volatile("{n} %4,%3\\n\\tseta %0\\n\\tsete %1\\n\\tsetp %2" :"=m"(p),"=m"(q),"=m"(r):"x"(x.x),"x"(y.x):"cc"); OUT(p|q<<1|r<<2);')
for n, t in (('pshufd', 'V'), ('pshuflw', 'V'), ('pshufhw', 'V'), ('shufps', 'V'), ('shufpd', 'V')):
    for k in (0, 0x1B, 0xB1, 0x4E, 0xE4, 0x93):
        vec.append(f'asm volatile("{n} ${k & 3 if n == "shufpd" else k},%1,%0" :"+x"(x.x):"x"(y.x)); VOUT(x);')
vec += [
    'asm volatile("pslldq $5,%0\\n\\tpsrldq $3,%1" :"+x"(x.x),"+x"(y.x)); VOUT(x); VOUT(y);',
    'asm volatile("psraw $3,%0\\n\\tpsllq $17,%1" :"+x"(x.x),"+x"(y.x)); VOUT(x); VOUT(y);',
    'asm volatile("pinsrw $5,%k1,%0" :"+x"(x.x):"r"(a)); VOUT(x); u32 v; asm volatile("pextrw $3,%1,%k0" :"=r"(v):"x"(y.x)); OUT(v);',
    'asm volatile("movlps %1,%0\\n\\tmovhps %2,%0" :"+x"(x.x):"m"(y.q[1]),"m"(y.q[0])); VOUT(x); asm volatile("movhps %1,%0" :"=m"(y.q[1]):"x"(x.x)); VOUT(y);',
    'asm volatile("movd %k1,%0" :"=x"(x.x):"r"(a)); VOUT(x); u32 v; asm volatile("movd %1,%k0" :"=r"(v):"x"(y.x)); OUT(v);',
    'asm volatile("movss %1,%0" :"=x"(x.x):"m"(y.d[1])); VOUT(x); asm volatile("movsd %1,%0" :"=x"(x.x):"m"(y.q[1])); VOUT(x);',
    'asm volatile("movq %1,%%mm1\\n\\tpshufw $0x2d,%%mm1,%%mm2\\n\\tmovq2dq %%mm2,%0\\n\\temms" :"=x"(x.x):"m"(y.q[0]):"mm1","mm2"); VOUT(x);',
    'u32 was,now=0x7f80; for(int k=0;k<4;k++){now=0x1f80|k<<13; asm volatile("stmxcsr %0\\n\\tldmxcsr %1" :"=m"(was):"m"(now)); u32 v; asm volatile("cvtsd2si %1,%k0" :"=r"(v):"x"(y.x)); OUT(v); asm volatile("ldmxcsr %0" ::"m"(was));}',
]

fpu = []  # double p, q
for n in ('fadd', 'fsub', 'fsubr', 'fmul', 'fdiv', 'fdivr'):
    fpu += [f'double r; asm volatile("fldl %1\\n\\t{n}l %2\\n\\tfstpl %0" :"=m"(r):"m"(p),"m"(q)); DO(r);',
            f'double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\t{n}p\\n\\tfstpl %0" :"=m"(r):"m"(p),"m"(q)); DO(r);',
            f'double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\t{n} %%st(1),%%st\\n\\tfstpl %0\\n\\tfstp %%st(0)" :"=m"(r):"m"(p),"m"(q)); DO(r);',
            f'double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\t{n} %%st,%%st(1)\\n\\tfstp %%st(0)\\n\\tfstpl %0" :"=m"(r):"m"(p),"m"(q)); DO(r);']
for n in ('fabs', 'fchs', 'fsqrt', 'frndint'):
    fpu.append(f'double r; asm volatile("fldl %1\\n\\t{n}\\n\\tfstpl %0" :"=m"(r):"m"(p)); DO(r);')
for n in ('fprem', 'fprem1'):
    fpu.append(f'if(!(fabs_(p)<1e9&&fabs_(q)>1e-3&&fabs_(q)<1e9))continue; double r; u16 w; asm volatile("fldl %3\\n\\tfldl %2\\n\\t{n}\\n\\tfnstsw %%ax\\n\\tfstpl %0\\n\\tfstp %%st(0)" :"=m"(r),"=a"(w):"m"(p),"m"(q)); DO(r); OUT(w&0x4700);')
fpu += [
    'u16 w; asm volatile("fldl %1\\n\\tfcompl %2\\n\\tfnstsw %%ax" :"=a"(w):"m"(p),"m"(q)); OUT(w&0x4500);',
    'u16 w; asm volatile("fldl %1\\n\\tftst\\n\\tfnstsw %%ax\\n\\tfstp %%st(0)" :"=a"(w):"m"(p)); OUT(w&0x4500);',
    'u16 w; asm volatile("fldl %1\\n\\tfxam\\n\\tfnstsw %%ax\\n\\tfstp %%st(0)" :"=a"(w):"m"(p)); if(p==p)OUT(w&0x4700); else OUT(w&0x4500);',
    'u8 x,y,z; asm volatile("fldl %4\\n\\tfldl %3\\n\\tfucomip %%st(1),%%st\\n\\tfstp %%st(0)\\n\\tseta %0\\n\\tsete %1\\n\\tsetp %2" :"=m"(x),"=m"(y),"=m"(z):"m"(p),"m"(q):"cc"); OUT(x|y<<1|z<<2);',
    'double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\tfcomi %%st(1),%%st\\n\\tfcmovb %%st(1),%%st\\n\\tfstpl %0\\n\\tfstp %%st(0)" :"=m"(r):"m"(p),"m"(q):"cc"); DO(r);',
    'double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\tfcomi %%st(1),%%st\\n\\tfcmovne %%st(1),%%st\\n\\tfstpl %0\\n\\tfstp %%st(0)" :"=m"(r):"m"(p),"m"(q):"cc"); DO(r);',
    'u32 x; u64 y; u16 z; asm volatile("fldl %1\\n\\tfistl %0\\n\\tfstp %%st(0)" :"=m"(x):"m"(p)); OUT(x); asm volatile("fldl %1\\n\\tfistpll %0" :"=m"(y):"m"(p)); OUT((u32)y); OUT((u32)(y>>32)); asm volatile("fldl %1\\n\\tfistps %0" :"=m"(z):"m"(p)); OUT(z);',
    'u32 x; u64 y; asm volatile("fldl %1\\n\\tfisttpl %0" :"=m"(x):"m"(p)); OUT(x); asm volatile("fldl %1\\n\\tfisttpll %0" :"=m"(y):"m"(p)); OUT((u32)y); OUT((u32)(y>>32));',
    'for(int k=0;k<4;k++){u16 was,now=0x27f|k<<10; u32 x; asm volatile("fnstcw %0\\n\\tfldcw %3\\n\\tfldl %2\\n\\tfistpl %1\\n\\tfldcw %0" :"=m"(was),"=m"(x):"m"(p),"m"(now)); OUT(x);}',
    'double r; u32 x=a; asm volatile("fildl %1\\n\\tfimull %1\\n\\tfiaddl %1\\n\\tfstpl %0" :"=m"(r):"m"(x)); DO(r);',
    'double r; u64 x=(u64)a<<20|b; if(x>>53)continue; asm volatile("fildll %1\\n\\tfstpl %0" :"=m"(r):"m"(x)); DO(r);',
    'float f=(float)p; double r; asm volatile("flds %1\\n\\tfadds %1\\n\\tfstps %1\\n\\tflds %1\\n\\tfstpl %0" :"=m"(r),"+m"(f)); DO(r);',
    'if(p!=p||p==0||fabs_(p)<1e-300)continue; u8 x[16]={0}; double r; asm volatile("fldl %2\\n\\tfstpt %0\\n\\tfldt %0\\n\\tfstpl %1" :"=m"(x),"=m"(r):"m"(p)); DO(r); OUT(*(u32*)x); OUT(*(u32*)(x+4)); OUT(*(u16*)(x+8));',
    'double r,s; asm volatile("fld1\\n\\tfldz\\n\\tfldpi\\n\\tfxch %%st(2)\\n\\tfaddp\\n\\tfstpl %0\\n\\tfstpl %1" :"=m"(r),"=m"(s)); DO(r); DO(s);',
    'if(p!=p||p==0||fabs_(p)>1e300||fabs_(p)<1e-300)continue; double r,s; asm volatile("fldl %2\\n\\tfxtract\\n\\tfstpl %0\\n\\tfstpl %1" :"=m"(r),"=m"(s):"m"(p)); DO(r); DO(s);',
    'if(!(fabs_(q)<1000)||p!=p)continue; double r; asm volatile("fldl %2\\n\\tfldl %1\\n\\tfscale\\n\\tfstpl %0\\n\\tfstp %%st(0)" :"=m"(r):"m"(p),"m"(q)); DO(r);',
]
for n, guard in (('fsin', 'fabs_(p)<1e6'), ('fcos', 'fabs_(p)<1e6')):
    fpu.append(f'if(!({guard}))continue; double r; asm volatile("fldl %1\\n\\t{n}\\n\\tfstpl %0" :"=m"(r):"m"(p)); NEAR(r);')
fpu += [
    'if(!(fabs_(p)<1e9&&fabs_(q)<1e9))continue; double r; asm volatile("fldl %1\\n\\tfldl %2\\n\\tfpatan\\n\\tfstpl %0" :"=m"(r):"m"(p),"m"(q)); NEAR(r);',
    'if(!(p>1e-9&&p<1e9&&fabs_(q)<1e9))continue; double r; asm volatile("fldl %2\\n\\tfldl %1\\n\\tfyl2x\\n\\tfstpl %0" :"=m"(r):"m"(p),"m"(q)); NEAR(r);',
    'if(!(fabs_(p)<1))continue; double r; asm volatile("fldl %1\\n\\tf2xm1\\n\\tfstpl %0" :"=m"(r):"m"(p)); NEAR(r);',
    'if(!(fabs_(p)<1e6))continue; double r,s; asm volatile("fldl %2\\n\\tfsincos\\n\\tfstpl %0\\n\\tfstpl %1" :"=m"(r),"=m"(s):"m"(p)); NEAR(r); NEAR(s);',
]

# ordinary programming, as a compiler makes it: "switch", functions by address, structures, 64-bit numbers, recursion
PROGRAM = '''
typedef struct{float x,y,z;int tag;}P; typedef struct Shape{float(*area)(const struct Shape*,float);P p[3];}Shape;
static float ar0(const Shape*s,float k){return (s->p[0].x*s->p[1].y-s->p[1].x*s->p[0].y)*k;}
static float ar1(const Shape*s,float k){return s->p[2].z/(k+1.5f);}
static float ar2(const Shape*s,float k){return s->p[0].tag>1?ar0(s,k)+ar1(s,k):k;}
static float(*const areas[])(const Shape*,float)={ar0,ar1,ar2};
static int cmp_up(const void*a,const void*b){int x=*(int*)a,y=*(int*)b;return x<y?-1:x>y;}
static int cmp_down(const void*a,const void*b){return -cmp_up(a,b);}
static void sort(int*v,int n,int(*cmp)(const void*,const void*)){if(n<2)return;int p=v[n/2],i=0,j=n-1;while(i<=j){while(cmp(&v[i],&p)<0)i++;while(cmp(&v[j],&p)>0)j--;if(i<=j){int t=v[i];v[i++]=v[j];v[j--]=t;}}sort(v,j+1,cmp);sort(v+i,n-i,cmp);}
__attribute__((noinline)) static int pick(int x,int y){switch(x){case 0:return y+7;case 1:return y*11;case 2:return y-5;case 3:return y^99;case 4:return ~y;case 5:return y<<3;case 6:return y/8;case 7:return y%10;case 20:return 1;case 21:return y*y;default:return -y;}}
__attribute__((noinline)) static const char*word(int x){static const char*w[]={"candle","lace","velvet","garlic"};return w[x&3];}
__attribute__((noinline)) static P turn(P a,double d){P r={(float)(a.x*d-a.y),(float)(a.y*d+a.x),(float)(a.z/d),a.tag+1};return r;}
__attribute__((noinline)) static u64 mix(u64 a,u64 b){a^=b>>7;a*=0x9E3779B97F4A7C15ull;a=a<<31|a>>33;return a+(s64)b*3-(b<a);}
static void program(u32 seed){
    int v[40]; u64 h=seed; Shape s; 
    for(int k=0;k<40;k++){h=mix(h,k+seed);v[k]=(int)(h>>20);}
    sort(v,40,seed&1?cmp_up:cmp_down); for(int k=0;k<40;k+=3)OUT(v[k]);
    for(int k=0;k<24;k++)OUT(pick(k,v[k]));
    for(int k=0;k<3;k++){s.p[k].x=(float)(v[k]%1000)/8;s.p[k].y=(float)(v[k+3]%1000)/16;s.p[k].z=(float)(v[k+6]%100);s.p[k].tag=v[k]&3;s.p[k]=turn(s.p[k],1.25+k);}
    for(int k=0;k<3;k++){s.area=areas[(v[k]>>2&0xff)%3];float f=s.area(&s,0.5f*k);OUT(*(u32*)&f);}
    u32 sum=0; for(const char*c=word(seed);*c;c++)sum=sum*31+*c; OUT(sum);
    double d=0; for(int k=1;k<40;k++)d+=(double)v[k]/k-(float)v[k-1]; OUT((u32)(s64)d); OUT((s32)(d/1e6)); OUT(d<0);
    OUT((u32)(h>>32)); OUT((u32)h);
}
'''
head = f'''typedef unsigned char u8; typedef unsigned short u16; typedef unsigned u32; typedef int s32; typedef unsigned long long u64; typedef long long s64;
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
typedef u32 FL;
#define GETF "pushfl\\n\\tpopl %[v]"
int __stdcall DllMain(void*a,u32 b,void*c){{return 1;}}
int _fltused;
#else
#define EXPORT
typedef u64 FL;
#define GETF "pushfq\\n\\tpopq %q[v]"
#endif
typedef float X __attribute__((vector_size(16))); typedef union{{X x;u8 b[16];u32 d[4];u64 q[2];float f[4];double g[2];}}V;
static u32*o; static u32 n,test;
#define OUT(v) do{{o[n++]=(u32)(v);}}while(0)
#define VOUT(v) do{{for(int k_=0;k_<4;k_++)OUT((v).d[k_]);}}while(0)
#define NUM(f,bits,v) ((f)!=(f)?(bits):(v))
#define FOUT(v) do{{for(int k_=0;k_<4;k_++)OUT(NUM((v).f[k_],0x7fc00000,(v).d[k_]));}}while(0)
#define DOUT(v) do{{for(int k_=0;k_<2;k_++){{OUT(NUM((v).g[k_],0,(u32)(v).q[k_]));OUT(NUM((v).g[k_],0x7ff80000,(u32)((v).q[k_]>>32)));}}}}while(0)
#define DO(r) do{{V v_;v_.g[0]=(r);OUT(NUM(r,0,v_.d[0]));OUT(NUM(r,0x7ff80000,v_.d[1]));}}while(0)
#define NEAR(r) do{{V v_;v_.f[0]=(float)(r);OUT(0xfee1beef);OUT(v_.d[0]);}}while(0)
static double fabs_(double x){{return x<0?-x:x;}}
void*memcpy(void*d,const void*s,__SIZE_TYPE__ n){{for(__SIZE_TYPE__ k=0;k<n;k++)((volatile u8*)d)[k]=((const u8*)s)[k];return d;}}
void*memset(void*d,int c,__SIZE_TYPE__ n){{for(__SIZE_TYPE__ k=0;k<n;k++)((volatile u8*)d)[k]=(u8)c;return d;}}
static const u32 I[]={INTS};
static const double D[]={{0.0,-0.0,1.0,-1.0,0.5,1.5,2.5,-2.5,3.75,1e-5,123456.789,-98765.4321,2147483647.0,2147483648.0,-2147483648.0,-2147483649.0,4294967296.5,1e18,-1e18,1e19,1e300,1e-310,0.1,-0.7,7.0,1e10000,-1e10000,1e10000-1e10000}};
enum{{NI=sizeof I/4,ND=sizeof D/8}};
'''
body = PROGRAM
for k, t in enumerate(tests):
    body += f'static void t{k}(void){{for(int i=0;i<NI;i++)for(int j=0;j<NI;j++){{u32 a=I[i],b=I[j],c=I[(i*7+j*3)%NI];(void)c;{t}}}}}\n'
for k, t in enumerate(vec):
    body += f'''static void v{k}(void){{for(int i=0;i<60;i++){{V x,y;u32 a=I[i%NI],s=i*2654435761u+{k};(void)a;
if(i%3==0)for(int k=0;k<4;k++){{s=s*1664525+1013904223;x.d[k]=s^I[(s>>8)%NI];s=s*1664525+1013904223;y.d[k]=i&1?s:I[(s>>9)%NI];}}
else if(i%3==1)for(int k=0;k<4;k++){{x.f[k]=(float)D[(i*5+k*3)%ND];y.f[k]=(float)D[(i+k*11)%ND];}}
else for(int k=0;k<2;k++){{x.g[k]=D[(i*5+k*3)%ND];y.g[k]=D[(i+k*11)%ND];}}
{t}}}}}\n'''
for k, t in enumerate(fpu):
    body += f'static void f{k}(void){{for(int i=0;i<ND;i++)for(int j=0;j<ND;j++){{double p=D[i],q=D[j];u32 a=I[i%NI],b=I[j%NI];(void)a;(void)b;{t}}}}}\n'
names = [f't{k}' for k in range(len(tests))] + [f'v{k}' for k in range(len(vec))] + [f'f{k}' for k in range(len(fpu))]
text = tests + vec + fpu + ['program'] * 50
body += 'static void(*const all[])(void)={' + ','.join(names) + '};\n'
body += f'''EXPORT u32 run(u32*out,u32 which){{o=out;n=0;if(which>={len(names)}){{program(which);return n;}}
u16 cw=0x27f;asm volatile("fninit\\n\\tfldcw %0"::"m"(cw));all[which]();asm volatile("fninit");return n;}}\n'''
(work / 'torture.c').write_text(head + body)
truth = '''#include <stdio.h>
#include <stdlib.h>
unsigned run(unsigned*,unsigned);int main(void){unsigned*o=malloc(1<<20);for(unsigned k=0;k<%d;k++){unsigned n=run(o,k);fwrite(&n,4,1,stdout);fwrite(o,4,n,stdout);}}''' % len(text)
(work / 'truth.c').write_text(truth)
(work / 'ours.cpp').write_text('''#include "rt.h"
int main(int, char **v) {
    project = v[1];
    start(v[1], nullptr);
    u32 o = gmalloc(1 << 20), run = export_addr(modules[0].name, "run");
    for (u32 k = 0; k < %d; k++) {
        u32 n = guest_call(run, {o, k});
        fwrite(&n, 4, 1, stdout);
        fwrite(&M8(o), 4, n, stdout);
    }
    quit(0);
}
''' % len(text))


def sh(*a, **k):
    r = subprocess.run([str(x) for x in a], capture_output=True, **k)
    if r.returncode:
        sys.exit(' '.join(map(str, a))[:300] + '\n' + (r.stderr + r.stdout[:4000]).decode(errors='replace')[:6000])
    return r.stdout


def compile_all(sources, to, translated):
    objects = [to.parent / (f.stem + '.o') for f in sources]
    jobs = [subprocess.Popen(['clang++', '-std=c++20', '-O2', '-w', '-fwrapv', '-fno-strict-aliasing', '-ffp-contract=off', '-I', str(translated), '-I', str(here.parent / 'runtime'), '-c', str(f), '-o', str(o)], stderr=subprocess.PIPE) for f, o in zip(sources, objects)]
    for j in jobs:
        err = j.communicate()[1]
        if j.returncode:
            sys.exit(err.decode()[:5000])
    sh('clang++', *objects, '-o', to)


def hide_addresses(file):  # as in a program that does not list where its addresses are
    d = bytearray(file.read_bytes())
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    struct.pack_into('<II', d, pe + 24 + 96 + 40, 0, 0)
    file.write_bytes(d)


def answers(data):
    r, at = [], 0
    while at < len(data):
        n = struct.unpack_from('<I', data, at)[0]
        r.append(struct.unpack_from(f'<{n}I', data, at + 4))
        at += 4 + 4 * n
    return r


def same(x, y):
    if len(x) != len(y):
        return False
    for k, (p, q) in enumerate(zip(x, y)):
        if p != q and not (k and x[k - 1] == 0xFEE1BEEF and abs(p - q) <= 1):  # sines and logarithms: the last bit of a float
            return False
    return True


sh('clang', '-arch', 'x86_64', '-w', '-O1', '-ffp-contract=off', '-msse3', '-mno-red-zone', work / 'truth.c', work / 'torture.c', '-o', work / 'truth')
right = answers(sh(work / 'truth'))
print(len(tests), 'tests of whole numbers,', len(vec), 'of MMX and SSE,', len(fpu), 'of the FPU, 50 runs of ordinary code;', sum(map(len, right)), 'answers')
failed = 0
for name, options, hide in (('O0', '-O0 -mcpu=pentium4+sse3', False), ('O2', '-O2 -mcpu=pentium4+sse3', False), ('no-relocations', '-O2 -mcpu=pentium4+sse3', True)):
    at = work / name
    at.mkdir(exist_ok=True)
    sh('zig', 'cc', '-target', 'x86-windows-gnu', *options.split(), '-w', '-ffp-contract=off', '-fno-sanitize=all', '-fno-stack-protector', '-nostdlib', '-shared', '-Wl,--entry=DllMain', work / 'torture.c', '-o', at / 'torture.dll')
    if hide:
        hide_addresses(at / 'torture.dll')
    (at / 'game.py').write_text("PROGRAMS = {'torture.dll': None}\n")
    print(f'{name}:', sh(python, here.parent / 'translate.py', at / 'game.py', at, at / 'out').decode().strip())
    sources = [*sorted((at / 'out').glob('*.cpp')), here.parent / 'runtime/base.cpp', work / 'ours.cpp']
    compile_all(sources, at / 'ours', at / 'out')
    r = subprocess.run([str(at / 'ours'), str(at)], capture_output=True)
    got = answers(r.stdout)
    bad = [k for k in range(len(right)) if k >= len(got) or not same(right[k], got[k])]
    for k in bad[:400]:
        if k < len(got):
            j = next((j for j, (p, q) in enumerate(zip(right[k], got[k])) if p != q), None)
            print('  wrong:', text[k][:170], f'| answer {j}: {right[k][j]:#x}, ours {got[k][j]:#x}' if j is not None else '| another number of answers')
    if r.returncode:
        print('  stopped:', r.stderr.decode(errors='replace')[:1500])
    print(f'{name}: {len(right) - len(bad)} of {len(right)} right')
    failed += len(bad)

# a whole program, from what look.py finds to what it prints
at = work / 'stranger'
(at / 'files').mkdir(parents=True, exist_ok=True)
source = (here / 'stranger.c').read_text()
(at / 'msvcrt.def').write_text('LIBRARY msvcrt.dll\nEXPORTS\n' + '\n'.join(re.findall(r'\bC\([^)]*\) (\w+)\(', source)) + '\n_iob DATA\n_pctype DATA\n_acmdln DATA\n')
sh('zig', 'dlltool', '-m', 'i386', '-d', at / 'msvcrt.def', '-l', at / 'msvcrt.lib')
sh('zig', 'cc', '-target', 'x86-windows-gnu', '-O2', '-w', '-fno-sanitize=all', '-fno-stack-protector', '-fno-builtin', '-nostdlib', '-Wl,--entry=start', here / 'stranger.c', '-lkernel32', '-ladvapi32', at / 'msvcrt.lib', '-o', at / 'files/Stranger.exe')
hide_addresses(at / 'files/Stranger.exe')
sh(sys.executable, here.parent / 'look.py', at / 'files', at / 'game.py')
print('stranger:', sh(python, here.parent / 'translate.py', at / 'game.py', at / 'files', at / 'out').decode().strip())
(at / 'main.cpp').write_text('#include "rt.h"\nint main(int, char **v) {\n    project = v[1];\n    start(v[1] + std::string("/files"), windows_basics);\n    guest_call(modules[0].entry, {});\n}\n')
compile_all([*sorted((at / 'out').glob('*.cpp')), *sorted((here.parent / 'runtime').glob('*.cpp')), at / 'main.cpp'], at / 'ours', at / 'out')
r = subprocess.run([str(at / 'ours'), str(at)], capture_output=True, timeout=60)
print('stranger:', r.stderr.decode(errors='replace').strip())
sys.exit(bool(failed or r.returncode))

"""Translates the programs of a game into C++, once, on the player's computer. Reads x86 programs for Windows so far;
"Widen the kit" in references/unknown.md says how to teach it others.
Usage: translate.py GAME.PY FOLDER OUT [--check]

GAME.PY says what to translate (kit/look.py writes a first one):
    PROGRAMS = {'Game.exe': None, 'Engine.dll': 0x10300000}  # files in FOLDER, and where each goes; None: where it fits
    PATCHES = {0x401234: 'eax=1;'}                           # C++ to run just before that instruction
    DATA_CODE = [(0x405000, 0x405800)]                       # code that lies among the data
Beside it may lie
    replaced.txt   "File.dll ?Name@Class@@... ours", "Game.exe 0x401234 ours" or "Game.exe =8b4424?? ours" (by its first bytes): our function runs
                   instead, and the game's own is still there as ours_game()
    found.txt      addresses the running program asked for that nobody had found; the runtime writes them, translate again
--check makes a program that reports every call after which registers are not as they must be.
What comes out derives from the game: never publish it. Needs capstone and pefile."""

import collections, gc, os, pathlib, re, runpy, struct, sys
import pefile
from capstone import Cs, CS_AC_WRITE, CS_ARCH_X86, CS_GRP_CALL, CS_GRP_JUMP, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_OP_REG, X86_REG_FS
from multiprocessing import get_context

config, folder, out = map(pathlib.Path, sys.argv[1:4])
CHECK = '--check' in sys.argv
game = runpy.run_path(str(config))
gc.disable()  # nothing here is thrown away before the end
NFILES = 64
relocs = set()  # places that hold an address
stripped = []  # programs that do not say where theirs are: (first, end)
imports, imp_idx = [], {}  # (address of the slot, "DLL!name") for what the runtime provides
link = {}  # address of the slot -> address in another translated program
names, exports, libs = {}, {}, {}  # address -> name; (FILE, name or number) -> address


def place():
    """Each program where it wants to be, or behind the others if it can move and that is free."""
    taken, where = [], {}
    found = {f.name.lower(): f for f in sorted(folder.rglob('*')) if f.is_file()}
    free = lambda a, n: all(a + n <= x or a >= y for x, y in taken)
    for name, base in game['PROGRAMS'].items():
        path = folder / name if (folder / name).exists() else found.get(pathlib.PurePath(name.replace('\\', '/')).name.lower())
        if not path:
            sys.exit(f'{name} is not in {folder}')
        pe = pefile.PE(str(path), fast_load=True)
        if pe.FILE_HEADER.Machine != 0x14C:
            sys.exit(f'{name} is for another processor ({pe.FILE_HEADER.Machine:#x}) than the x86 this reads so far. Teach it that one: "Widen the kit" in references/unknown.md')
        pe.parse_data_directories([0, 1])
        size, own = pe.OPTIONAL_HEADER.SizeOfImage + 0xFFFF & ~0xFFFF, pe.OPTIONAL_HEADER.ImageBase
        moves = bool(pe.OPTIONAL_HEADER.DATA_DIRECTORY[5].Size)
        if base is None:
            base = own if not where or not moves else max(y for _, y in taken)
        if not free(base, size) or (base != own and not moves):
            sys.exit(f'{name} cannot lie at {base:#x}')
        taken.append((base, base + size))
        where[name], libs[name] = base, pe
    return where, min(x for x, _ in taken), max(y for _, y in taken)


MODULES, B, END = place()
im = bytearray(END - B)
is_code = bytearray(END - B)


def code(a):
    return B <= a < END and is_code[a - B]


for lib, base in MODULES.items():
    pe = libs[lib]
    image = bytearray(pe.get_memory_mapped_image())
    delta = base - pe.OPTIONAL_HEADER.ImageBase
    d = pe.OPTIONAL_HEADER.DATA_DIRECTORY[5]
    at, end = d.VirtualAddress, d.VirtualAddress + d.Size
    if not d.Size:
        stripped.append((base, base + pe.OPTIONAL_HEADER.SizeOfImage))
    while at + 8 <= end:
        page, size = struct.unpack_from('<II', image, at)
        if size < 8:
            break
        for x in struct.unpack_from(f'<{(size - 8) // 2}H', image, at + 8):
            if x >> 12 == 3:
                a = page + (x & 0xFFF)
                relocs.add(base + a)
                struct.pack_into('<I', image, a, struct.unpack_from('<I', image, a)[0] + delta & 0xFFFFFFFF)
        at += size
    im[base - B : base - B + len(image)] = image
    for s in pe.sections:
        if s.Characteristics & 0x20000020:  # may run
            n = min(max(s.Misc_VirtualSize, s.SizeOfRawData), len(image) - s.VirtualAddress)
            is_code[base - B + s.VirtualAddress : base - B + s.VirtualAddress + n] = b'\1' * n
    key = pathlib.PurePath(lib.replace('\\', '/')).name.upper()
    for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if hasattr(pe, 'DIRECTORY_ENTRY_EXPORT') else ():
        exports[key, e.ordinal] = base + e.address
        if e.name:
            exports[key, e.name.decode()] = base + e.address
            names[base + e.address] = e.name.decode()
for lib, base in MODULES.items():
    pe = libs[lib]
    for d in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', ()):
        dll = d.dll.decode().upper()
        for x in d.imports:
            slot = x.address - pe.OPTIONAL_HEADER.ImageBase + base
            n = x.name.decode() if x.name else x.ordinal
            if (dll, n) in exports:
                link[slot] = exports[dll, n]
            else:
                imp_idx[slot] = len(imports)
                imports.append((slot, f'{dll}!{n}'))
for a, b in game.get('DATA_CODE', ()):
    is_code[a - B : b - B] = b'\1' * (b - a)
u32 = lambda a: struct.unpack_from('<I', im, a - B)[0]


def find(pattern):  # the place of these bytes, ?? for any. They must be there once
    found = [m.start() + B for m in re.finditer(b''.join(b'.' if x == '??' else re.escape(bytes.fromhex(x)) for x in re.findall('..', pattern)), im, re.S)]
    if len(found) != 1:
        sys.exit(f'{len(found)} places with {pattern}')
    return found[0]


def guessed(a):  # in a program that does not say where its addresses are, what looks like code may be something else
    return any(x <= a < y for x, y in stripped)


def holds(a):
    """Does an address lie at this place? Known, if the program says so. Otherwise any number that could be one."""
    return a in relocs or (guessed(a) and a + 4 <= END and B <= u32(a) < END)


md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True
PATCHES = game.get('PATCHES', {})
R32 = ['eax', 'ecx', 'edx', 'ebx', 'esp', 'ebp', 'esi', 'edi']
REG = {getattr(sys.modules['capstone.x86'], 'X86_REG_' + n.upper()): (n, 4, 0) for n in R32}
for n in R32:
    REG[getattr(sys.modules['capstone.x86'], 'X86_REG_' + n[1:].upper())] = (n, 2, 0)
for n, l, h in (('eax', 'AL', 'AH'), ('ecx', 'CL', 'CH'), ('edx', 'DL', 'DH'), ('ebx', 'BL', 'BH')):
    REG[getattr(sys.modules['capstone.x86'], 'X86_REG_' + l)] = (n, 1, 0)
    REG[getattr(sys.modules['capstone.x86'], 'X86_REG_' + h)] = (n, 1, 8)

cache = {}


class Ins:
    """One instruction, with what is asked for again and again at hand."""

    __slots__ = ('mnemonic', 'op_str', 'address', 'size', 'bytes', 'operands', 'imm_offset', 'imm_size', 'disp_offset', 'disp_size', 'goes')

    def __init__(self, i):
        for k in self.__slots__[1:-1]:
            setattr(self, k, getattr(i, k))
        m = i.mnemonic
        for prefix in ('lock ', 'notrack ', 'bnd ', 'data16 '):  # only one thread of the game runs at a time
            m = m.replace(prefix, '')
        self.mnemonic = 'ret' if m.endswith(' ret') else m
        self.goes = i.group(CS_GRP_JUMP) or i.group(CS_GRP_CALL)


def dis(a):
    if a not in cache:
        cache[a] = None
        if code(a):  # and those after it, which are nearly always wanted next
            for i in md.disasm(bytes(im[a - B : a - B + 48]), a):
                if i.address != a and (i.address in cache or not code(i.address)):
                    break
                cache[i.address] = Ins(i)
    return cache[a]


isjmp = lambda i: i.mnemonic == 'jmp'
iscc = lambda i: i.mnemonic[0] == 'j' and i.mnemonic != 'jmp' or i.mnemonic.startswith('loop')


def throws(i):  # a call that never comes back
    if i.mnemonic != 'call' or i.operands[0].type != X86_OP_IMM:
        return False
    j = dis(i.operands[0].imm & 0xFFFFFFFF)
    slot = j and j.mnemonic == 'jmp' and j.operands[0].type == X86_OP_MEM and j.operands[0].mem.disp
    return slot in imp_idx and imports[imp_idx[slot]][1].endswith('!_CxxThrowException')


def isend(i):
    return i.mnemonic in ('jmp', 'ret', 'int3', 'hlt') or throws(i)


def table_base(i):
    """Where the addresses of a "switch" lie: after the function, or among the data."""
    o = i.operands[0]
    if i.mnemonic == 'jmp' and o.type == X86_OP_MEM and o.mem.scale == 4 and o.mem.index and not o.mem.base:
        t = o.mem.disp & 0xFFFFFFFF
        if B <= t < END - 4 and holds(t) and code(u32(t)):
            return t


def table(t):
    r = []
    while t + 4 <= END and holds(t) and (not r or t not in tables) and len(r) < 4096:
        x = u32(t)
        if not code(x) or (t not in relocs and abs(x - r[0] if r else 0) > 0x20000):  # its cases lie together
            break
        r.append(x)
        t += 4
    return r


def beside(i):
    """Microsoft's memcpy enters some tables at their end, with a number below zero, and others lack their first entry, since 0 never comes."""
    o = i.operands[0]
    if i.mnemonic != 'jmp' or o.type != X86_OP_MEM or o.mem.scale != 4 or not o.mem.index or o.mem.base:
        return []
    t = o.mem.disp & 0xFFFFFFFF
    if not B <= t < END - 12 or not (code(u32(t)) and holds(t)):
        return table(t + 4) if B <= t < END - 12 and holds(t + 4) and code(u32(t + 4)) else []
    r, first, a = [], u32(t), t - 4
    while a >= B and holds(a) and code(u32(a)) and abs(u32(a) - first) < 0x1000 and len(r) < 32:
        r.append(u32(a))
        a -= 4
    return r


# --- discovery ---
# hard: somebody calls it, so a function begins there. soft: an address that lies somewhere, which may be a function, one case of a "switch", or just
# a number. A soft one gets a function of its own, and never cuts another in two.
tables, patched, soft = set(), set(), set()
hard = {base + libs[lib].OPTIONAL_HEADER.AddressOfEntryPoint for lib, base in MODULES.items() if libs[lib].OPTIONAL_HEADER.AddressOfEntryPoint}
hard |= {a for a in names if code(a)}
for lib in MODULES:  # called before the program itself, and when a thread begins
    d = libs[lib].OPTIONAL_HEADER.DATA_DIRECTORY[9]
    if d.Size:
        t = u32(MODULES[lib] + d.VirtualAddress + 12)
        while B <= t < END - 4 and code(u32(t)):
            hard.add(u32(t))
            t += 4
if (config.parent / 'found.txt').exists():
    soft |= {int(x, 16) for x in (config.parent / 'found.txt').read_text().split() if code(int(x, 16))}
ODD = {'in', 'out', 'insb', 'insd', 'outsb', 'outsd', 'hlt', 'arpl', 'les', 'lds', 'iretd', 'iret', 'bound', 'into', 'lcall', 'ljmp', 'retf', 'aaa', 'aas', 'daa', 'das', 'salc', 'ud2', 'int1'}


def plausible(a):
    """Could a function begin there? Asked only where a program does not say which numbers are addresses."""
    if a % 16 and im[a - B - 1] not in (0xC3, 0xCC, 0x90, 0) and im[a - B - 3] != 0xC2 and im[a - B - 5] != 0xE9:
        return False
    for _ in range(8):
        i = dis(a)
        if i is None or i.mnemonic in ODD or (i.mnemonic == 'add' and not any(i.bytes)):
            return False
        if isend(i):
            break
        a += i.size
    return True


def real(a):
    """Where a call ends up: the libraries were linked with a table of jumps in front of every function."""
    for _ in range(4):
        i = dis(a)
        if not i or i.mnemonic != 'jmp':
            break
        o = i.operands[0]
        if o.type == X86_OP_IMM and code(o.imm & 0xFFFFFFFF):
            a = o.imm & 0xFFFFFFFF
        elif o.type == X86_OP_MEM and not o.mem.base and not o.mem.index and code(link.get(o.mem.disp & 0xFFFFFFFF, 0)):
            a = link[o.mem.disp & 0xFFFFFFFF]
        else:
            break
    return a


def sets_jump(i):
    """A call of setjmp: one may come back to the place behind it later, so that is an entry, and the function waits for it."""
    if i.mnemonic != 'call':
        return False
    o = i.operands[0]
    if o.type == X86_OP_IMM:  # by way of a jump to the library
        i = dis(o.imm & 0xFFFFFFFF)
        if not i or i.mnemonic != 'jmp':
            return False
        o = i.operands[0]
    k = imp_idx.get(o.mem.disp & 0xFFFFFFFF) if o.type == X86_OP_MEM and not o.mem.base else None
    return k is not None and imports[k][1].split('!')[1] in ('_setjmp3', '_setjmp', 'setjmp')


seen = set()
WORKERS = os.cpu_count()


def owner(a):
    return (a >> 14) % WORKERS


def follow(work, sure):
    """All paths from there; returns where they lead that others look after. sure: these are functions, and so is what they call."""
    elsewhere = set()

    def later(a):
        (work.append if owner(a) == me else elsewhere.add)(a)

    while work:
        a = work.pop()
        while a not in seen:
            i = dis(a)
            if i is None:
                break
            seen.add(a)
            if sets_jump(i):
                soft.add(a + i.size)
            for x in beside(i) if isjmp(i) else ():
                soft.add(x)
                later(x)
            t = table_base(i) if isjmp(i) else None
            if t:
                tables.add(t)
                for x in table(t):
                    later(x)
            else:
                for off, sz in ((i.imm_offset, i.imm_size), (i.disp_offset, i.disp_size)):
                    if off and sz == 4 and holds(a + off) and code(u32(a + off)):
                        v = u32(a + off)
                        if off == i.disp_offset and i.mnemonic != 'lea':
                            if any(o.type == X86_OP_MEM and o.access & CS_AC_WRITE for o in i.operands):
                                patched.add(v)
                        elif a + off in relocs and v not in relocs or a + off not in relocs and not i.goes and plausible(v):
                            soft.add(v)
                            later(v)
            if i.goes and i.operands and i.operands[0].type == X86_OP_IMM:
                t = i.operands[0].imm & 0xFFFFFFFF
                later(t)
                if i.mnemonic == 'call' and code(t):
                    (hard if sure or not guessed(a) or plausible(t) else soft).add(t)
            if isend(i):
                break
            a += i.size
    return elsewhere


# --- flags ---
ALL = frozenset('czsop')
CC = {
    'o': ('o', 'of'),
    'no': ('o', '!of'),
    'b': ('c', 'cf'),
    'ae': ('c', '!cf'),
    'e': ('z', 'zf'),
    'ne': ('z', '!zf'),
    'be': ('cz', '(cf|zf)'),
    'a': ('cz', '!(cf|zf)'),
    's': ('s', 'sf'),
    'ns': ('s', '!sf'),
    'p': ('p', 'pf'),
    'np': ('p', '!pf'),
    'l': ('so', '(sf!=of)'),
    'ge': ('so', '(sf==of)'),
    'le': ('zso', '(zf|(sf!=of))'),
    'g': ('zso', '!(zf|(sf!=of))'),
}
ARITH = {'add', 'sub', 'cmp', 'and', 'or', 'xor', 'test', 'neg', 'imul', 'mul', 'adc', 'sbb'}


def flag_rw(i):
    m = i.mnemonic
    if iscc(i):
        if m in ('jecxz', 'jcxz', 'loop'):
            return frozenset(), frozenset()
        if m in ('loope', 'loopne'):
            return frozenset('z'), frozenset()
        return frozenset(CC[m[1:]][0]), frozenset()
    if m.startswith('set'):
        return frozenset(CC[m[3:]][0]), frozenset()
    if m.startswith('cmov'):
        return frozenset(CC[m[4:]][0]), frozenset()
    if m in ('adc', 'sbb'):
        return frozenset('c'), ALL
    if m in ARITH:
        return frozenset(), ALL
    if m in ('inc', 'dec'):
        return frozenset(), frozenset('zsop')
    if m in ('shl', 'sal', 'shr', 'sar', 'shld', 'shrd'):
        return frozenset(), ALL if i.operands[-1].type == X86_OP_IMM and i.operands[-1].imm & 31 else frozenset()
    if m in ('rol', 'ror', 'rcl', 'rcr'):
        return frozenset('c') if m[1] == 'c' else frozenset(), frozenset()
    if m.split()[-1] in ('scasb', 'scasw', 'scasd', 'cmpsb', 'cmpsw', 'cmpsd') and not wide(i):
        return frozenset(), ALL if 'rep' not in m else frozenset()
    if m == 'sahf':
        return frozenset(), frozenset('czsp')
    if m in ('lahf',):
        return frozenset('czsp'), frozenset()
    if m in ('pushfd',):
        return ALL, frozenset()
    if m in ('popfd',):
        return frozenset(), ALL
    if m in ('comiss', 'ucomiss', 'comisd', 'ucomisd', 'cmpxchg', 'xadd', 'aam', 'aad'):
        return frozenset(), ALL
    if m == 'cmpxchg8b':
        return frozenset(), frozenset('z')
    if m in ('fcomi', 'fcomip', 'fucomi', 'fucomip', 'fcompi', 'fucompi'):
        return frozenset(), frozenset('czp')
    if m.startswith('fcmov'):
        return frozenset('czp'), frozenset()
    if m == 'pushf' or m == 'pushfw':
        return ALL, frozenset()
    if m == 'popf' or m == 'popfw':
        return frozenset(), ALL
    if m in ('clc', 'stc', 'bt', 'bts', 'btr', 'btc'):
        return frozenset(), frozenset('c')
    if m in ('bsr', 'bsf'):
        return frozenset(), frozenset('z')
    if m == 'cmc':
        return frozenset('c'), frozenset('c')
    if m in ('call', 'ret'):
        return frozenset(), ALL
    return frozenset(), frozenset()


unknown = collections.Counter()


def ea(i, o):
    m = o.mem
    p = []
    if m.base:
        p.append(REG[m.base][0])
    if m.index:
        p.append(REG[m.index][0] + (f'*{m.scale}' if m.scale > 1 else ''))
    d = m.disp & 0xFFFFFFFF
    if i.disp_offset and i.disp_size == 4 and i.address + i.disp_offset in patched:
        p.append(f'M32({i.address + i.disp_offset:#x})')
    elif d or not p:
        p.append(f'{d:#x}u')
    if m.segment == X86_REG_FS:
        p.append('c->fsbase')
    return '+'.join(p)


def rd(i, o):
    if o.type == X86_OP_REG:
        n, s, h = REG[o.reg]
        return n if s == 4 else f'(u{s * 8})({n}>>{h})' if h else f'(u{s * 8}){n}'
    if o.type == X86_OP_IMM:
        s = i.imm_size
        if i.imm_offset and i.address + i.imm_offset in patched:
            return f'(u{o.size * 8})(s{s * 8})M{s * 8}({i.address + i.imm_offset:#x})'
        return f'{o.imm & ((1 << (o.size or 1) * 8) - 1):#x}u'  # capstone gives the 1 of "rcl [x], 1" no size
    return f'M{o.size * 8}({ea(i, o)})'


def wr(i, o, v):
    if o.type == X86_OP_REG:
        n, s, h = REG[o.reg]
        if s == 4:
            return f'{n}={v};'
        mask = ((1 << s * 8) - 1) << h
        return f'{n}=({n}&{~mask & 0xFFFFFFFF:#x}u)|((u32)(u{s * 8})({v})<<{h});'
    return f'M{o.size * 8}({ea(i, o)})={v};'


SPILL = ''.join(f'c->r[{k}]={n};' for k, n in enumerate(R32)) + 'c->top=t;'
LOAD = ''.join(f'{n}=c->r[{k}];' for k, n in enumerate(R32)) + 't=c->top;'
FLAGS_OUT = 'c->flags=cf|pf<<2|zf<<6|sf<<7|of<<11;'
FLAGS_IN = '{u32 v=c->flags;cf=v&1;pf=v>>2&1;zf=v>>6&1;sf=v>>7&1;of=v>>11&1;}'
if CHECK:
    LOAD = 'if(ebx!=c->r[3]||ebp!=c->r[5]||esi!=c->r[6]||edi!=c->r[7])clobbered(c,M32(esp),ebx,ebp,esi,edi);' + LOAD


def zsp(live, s):
    r = ''
    if 'z' in live:
        r += 'zf=r==0;'
    if 's' in live:
        r += f'sf=r>>{s * 8 - 1};'
    if 'p' in live:
        r += 'pf=parity(r);'
    return r


S = lambda k: f'c->st[(t+{k})&7]' if k else 'c->st[t]'
POP = 't=(t+1)&7;'
PUSH = lambda v: f'{{double x={v};t=(t-1)&7;c->st[t]=x;}}'


class Floats:
    """The old stack of floating-point numbers, as far as one run of instructions goes: in S0 to S7, counted from where its top was at
    the run's beginning. What is still on it at the end goes back to where everybody finds it."""

    def __init__(self):
        self.top, self.known, self.changed = 0, frozenset(), frozenset()

    def state(self, *new):
        if new:
            self.top, self.known, self.changed = new
        return self.top, self.known, self.changed

    def flush(self):
        o = ''.join(f'c->st[(t+{k})&7]=S{k};' for k in sorted(self.changed)) + (f't=(t+{self.top & 7})&7;' if self.top & 7 else '')
        self.__init__()
        return o

    WORD = re.compile(r't=\(t([+-])(\d)\)&7;|c->st\[t\]|c->st\[\(t\+(\d)\)&7\]|\bt<<11')

    def run(self, text):
        """TEXT, as x87() writes it, with those names."""
        if text is None:
            return None
        if re.search(r'\bt=0;|,t\);', text) or text in ('t=(t-1)&7;', POP):  # the whole stack is meant
            return self.flush() + text
        first, out, maybe = '', '', 'if(' in text
        for part in re.split(r'(?<=;)', text):
            top, reads, writes = self.top, [], []
            for w in self.WORD.finditer(part):  # a part moves the top or uses it, never both
                if w[0].startswith('c->st'):
                    k = (top + int(w[3] or 0)) & 7
                    (writes if re.match(r'=(?!=)', part[w.end():]) and not maybe else reads).append(k)
                    if maybe:
                        writes.append(k)
            for k in reads:
                if k not in self.known:
                    first += f'S{k}=c->st[(t+{k})&7];'
            self.known |= {*reads, *writes}
            self.changed |= {*writes}

            def name(w):
                if w[0] == 't<<11':
                    return f'((t+{self.top & 7})&7)<<11'
                if w[1]:
                    for _ in range(int(w[2])):
                        if w[1] == '+':  # whatever was on top is gone
                            self.known -= {self.top & 7}
                            self.changed -= {self.top & 7}
                            self.top += 1
                        else:
                            self.top -= 1
                    return ''
                return f'S{(top + int(w[3] or 0)) & 7}'

            out += self.WORD.sub(name, part)
        return first + out


floats = Floats()
LEAVES = re.compile(r'c->top|goto |return;|bad_insn')  # here others have to find everything in its place


def x87(i):
    b = bytes(i.bytes)
    k = 0
    while b[k] in (0x9B, 0x66, 0x2E, 0x3E, 0x26, 0x64, 0x65):
        k += 1
    op, mr = b[k], b[k + 1]
    reg = (mr >> 3) & 7
    n = mr & 7

    def ar(dst, a, x):  # a op x
        return [
            f'{dst}={a}+{x};',
            f'{dst}={a}*{x};',
            f'fcmp(c,{a},{x});',
            f'fcmp(c,{a},{x});{POP}',
            f'{dst}={a}-{x};',
            f'{dst}={x}-{a};',
            f'{dst}={a}/{x};',
            f'{dst}={x}/{a};',
        ][reg]

    if mr < 0xC0:
        e = ea(i, next(o for o in i.operands if o.type == X86_OP_MEM))
        if op == 0xD8:
            return ar(S(0), S(0), f'(double)F32({e})')
        if op == 0xDC:
            return ar(S(0), S(0), f'F64({e})')
        if op == 0xDA:
            return ar(S(0), S(0), f'(double)(s32)M32({e})')
        if op == 0xDE:
            return ar(S(0), S(0), f'(double)(s16)M16({e})')
        return {
            (0xD9, 0): PUSH(f'F32({e})'),
            (0xD9, 2): f'F32({e})=(float){S(0)};',
            (0xD9, 3): f'F32({e})=(float){S(0)};{POP}',
            (0xD9, 4): f'fldenv(c,{e},t);',
            (0xD9, 5): f'c->fcw=M16({e});',
            (0xD9, 6): f'fstenv(c,{e},t);',
            (0xD9, 7): f'M16({e})=c->fcw;',
            (0xDB, 0): PUSH(f'(s32)M32({e})'),
            (0xDB, 1): f'M32({e})=ftrunc32({S(0)});{POP}',
            (0xDB, 2): f'M32({e})=fist32(c,{S(0)});',
            (0xDB, 3): f'M32({e})=fist32(c,{S(0)});{POP}',
            (0xDB, 5): PUSH(f'load80({e})'),
            (0xDB, 7): f'store80({e},{S(0)});{POP}',
            (0xDD, 0): PUSH(f'F64({e})'),
            (0xDD, 1): f'M64({e})=ftrunc64({S(0)});{POP}',
            (0xDD, 2): f'F64({e})={S(0)};',
            (0xDD, 4): f'frstor(c,{e},t);',
            (0xDD, 6): f'fsave(c,{e},t);',
            (0xDD, 3): f'F64({e})={S(0)};{POP}',
            (0xDD, 7): f'M16({e})=c->fsw|t<<11;',
            (0xDF, 0): PUSH(f'(s16)M16({e})'),
            (0xDF, 1): f'M16({e})=ftrunc32({S(0)});{POP}',
            (0xDF, 2): f'M16({e})=fist16(c,{S(0)});',
            (0xDF, 3): f'M16({e})=fist16(c,{S(0)});{POP}',
            (0xDF, 5): PUSH(f'(double)(s64)M64({e})'),
            (0xDF, 7): f'M64({e})=fist64(c,{S(0)});{POP}',
        }.get((op, reg))
    if op == 0xD8:
        return ar(S(0), S(0), S(n))
    if op in (0xDC, 0xDE):
        if op == 0xDE and mr == 0xD9:
            return f'fcmp(c,{S(0)},{S(1)});t=(t+2)&7;'
        if reg in (2, 3):
            return None
        d = S(n)
        s0 = S(0)
        r = {0: f'{d}={d}+{s0};', 1: f'{d}={d}*{s0};', 4: f'{d}={s0}-{d};', 5: f'{d}={d}-{s0};', 6: f'{d}={s0}/{d};', 7: f'{d}={d}/{s0};'}[
            reg
        ]
        return r + (POP if op == 0xDE else '')
    if op == 0xDD:
        return {
            0: '',
            2: f'{S(n)}={S(0)};',
            3: f'{S(n)}={S(0)};{POP}',
            4: f'fcmp(c,{S(0)},{S(n)});',
            5: f'fcmp(c,{S(0)},{S(n)});{POP}',
        }.get(reg)
    if op in (0xDA, 0xDB) and mr < 0xE0:  # fcmov
        cond = ['cf', 'zf', '(cf|zf)', 'pf'][reg]
        return f'if({"!" if op == 0xDB else ""}{cond}){S(0)}={S(n)};'
    if op in (0xDB, 0xDF) and reg in (5, 6):
        return f'{{double a={S(0)},b={S(n)};cf=!(a>=b);zf=!(a<b||a>b);pf=a!=a||b!=b;{POP if op == 0xDF else ""}}}'
    if op == 0xDA and mr == 0xE9:
        return f'fcmp(c,{S(0)},{S(1)});t=(t+2)&7;'
    if op == 0xDB:
        return {0xE3: 'c->fcw=0x37f;c->fsw=0;t=0;', 0xE2: ''}.get(mr)
    if op == 0xDF and mr == 0xE0:
        return 'eax=(eax&0xffff0000u)|c->fsw|t<<11;'
    if op == 0xD9:
        if reg == 0:
            return PUSH(S(n))
        if reg == 1:
            return f'{{double x={S(0)};{S(0)}={S(n)};{S(n)}=x;}}' if n else ''
        s0, s1 = S(0), S(1)
        return {
            0xD0: '',
            0xE0: f'{s0}=-{s0};',
            0xE1: f'{s0}=fabs({s0});',
            0xE4: f'fcmp(c,{s0},0.0);',
            0xE5: f'fxam(c,{s0});',
            0xE8: PUSH('1.0'),
            0xE9: PUSH('3.321928094887362'),
            0xEA: PUSH('M_LOG2E'),
            0xEB: PUSH('M_PI'),
            0xEC: PUSH('0.30102999566398120'),
            0xED: PUSH('M_LN2'),
            0xEE: PUSH('0.0'),
            0xF0: f'{s0}=expm1({s0}*M_LN2);',
            0xF1: f'{s1}={s1}*log2({s0});{POP}',
            0xF2: f'{s0}=tan({s0});c->fsw=0;' + PUSH('1.0'),
            0xF3: f'{s1}=atan2({s1},{s0});{POP}',
            0xF4: f'{{int e=0;double a={s0};a=2*frexp(a,&e);{s0}=e-1;t=(t-1)&7;c->st[t]=a;}}',
            0xF9: f'{s1}={s1}*log2({s0}+1.0);{POP}',
            0xF6: 't=(t-1)&7;',
            0xF7: POP,
            0xF5: f'{s0}=fprem(c,{s0},{s1},true);',
            0xF8: f'{s0}=fprem(c,{s0},{s1},false);',
            0xFA: f'{s0}=sqrt({s0});',
            0xFB: f'{{double a={s0};{s0}=sin(a);t=(t-1)&7;c->st[t]=cos(a);c->fsw=0;}}',
            0xFC: f'{s0}=fround_cw(c,{s0});',
            0xFD: f'{s0}=scalbn({s0},(int){s1});',
            0xFE: f'{s0}=sin({s0});c->fsw=0;',
            0xFF: f'{s0}=cos({s0});c->fsw=0;',
        }.get(mr)


# --- MMX, SSE and SSE2 ---
# Vec has the same 16 bytes as bytes b, words w, doublewords d, quadwords q (sb, sw, sd, sq with a sign), floats f and doubles g.
X86 = sys.modules['capstone.x86']
WIDE = {getattr(X86, f'X86_REG_XMM{k}'): (f'c->x[{k}]', 16) for k in range(8)} | {getattr(X86, f'X86_REG_MM{k}'): (f'c->m[{k}]', 8) for k in range(8)}
SEGMENTS = {X86.X86_REG_CS: '0x1b', X86.X86_REG_DS: '0x23', X86.X86_REG_ES: '0x23', X86.X86_REG_SS: '0x23', X86.X86_REG_FS: '0x3b', X86.X86_REG_GS: '0'}
LANES = {'b': 1, 'sb': 1, 'w': 2, 'sw': 2, 'd': 4, 'sd': 4, 'q': 8, 'sq': 8, 'f': 4, 'g': 8}
EACH = {  # of a and b, lane by lane
    'paddb': ('b', 'a+b'), 'paddw': ('w', 'a+b'), 'paddd': ('d', 'a+b'), 'paddq': ('q', 'a+b'),
    'psubb': ('b', 'a-b'), 'psubw': ('w', 'a-b'), 'psubd': ('d', 'a-b'), 'psubq': ('q', 'a-b'),
    'paddsb': ('sb', 'clip<s8>(a+b)'), 'paddsw': ('sw', 'clip<s16>(a+b)'), 'paddusb': ('b', 'clip<u8>(a+b)'), 'paddusw': ('w', 'clip<u16>(a+b)'),
    'psubsb': ('sb', 'clip<s8>(a-b)'), 'psubsw': ('sw', 'clip<s16>(a-b)'), 'psubusb': ('b', 'clip<u8>(a-b)'), 'psubusw': ('w', 'clip<u16>(a-b)'),
    'pmullw': ('sw', 'a*b'), 'pmulhw': ('sw', 'a*b>>16'), 'pmulhuw': ('w', '(u32)a*b>>16'), 'pmuludq': ('q', '(u64)(u32)a*(u32)b'),
    'pavgb': ('b', 'a+b+1>>1'), 'pavgw': ('w', 'a+b+1>>1'),
    'pminub': ('b', 'a<b?a:b'), 'pmaxub': ('b', 'a>b?a:b'), 'pminsw': ('sw', 'a<b?a:b'), 'pmaxsw': ('sw', 'a>b?a:b'),
    'pcmpeqb': ('b', 'a==b?-1:0'), 'pcmpeqw': ('w', 'a==b?-1:0'), 'pcmpeqd': ('d', 'a==b?-1:0'),
    'pcmpgtb': ('sb', 'a>b?-1:0'), 'pcmpgtw': ('sw', 'a>b?-1:0'), 'pcmpgtd': ('sd', 'a>b?-1:0'),
    **dict.fromkeys(('pand', 'andps', 'andpd'), ('q', 'a&b')), **dict.fromkeys(('pandn', 'andnps', 'andnpd'), ('q', '~a&b')),
    **dict.fromkeys(('por', 'orps', 'orpd'), ('q', 'a|b')), **dict.fromkeys(('pxor', 'xorps', 'xorpd'), ('q', 'a^b')),
}
for name, x in {'add': 'a+b', 'sub': 'a-b', 'mul': 'a*b', 'div': 'a/b', 'min': 'a<b?a:b', 'max': 'a>b?a:b', 'sqrt': 'sqrt(b)'}.items():
    EACH |= {name + 'ps': ('f', x), name + 'pd': ('g', x), name + 'ss': ('f1', x), name + 'sd': ('g1', x)}
EACH |= {'rcpps': ('f', '1/b'), 'rcpss': ('f1', '1/b'), 'rsqrtps': ('f', '1/sqrtf(b)'), 'rsqrtss': ('f1', '1/sqrtf(b)')}
LOGIC = {'pand', 'andps', 'andpd', 'pandn', 'andnps', 'andnpd', 'por', 'orps', 'orpd', 'pxor', 'xorps', 'xorpd'}
AT_ONCE = {'a<b?a:b': 'least(a,b)', 'a>b?a:b': 'most(a,b)', 'sqrt(b)': '__builtin_elementwise_sqrt(b)', '1/b': '1.f/b', '1/sqrtf(b)': '1.f/__builtin_elementwise_sqrt(b)'}
COMPARE = {'eq': 'a==b', 'lt': 'a<b', 'le': 'a<=b', 'unord': '(a!=a||b!=b)', 'neq': 'a!=b', 'nlt': '!(a<b)', 'nle': '!(a<=b)', 'ord': '(a==a&&b==b)'}
COPY = {'movaps', 'movups', 'movapd', 'movupd', 'movdqa', 'movdqu', 'movntps', 'movntpd', 'movntdq', 'lddqu', 'movntq'}
CHANGE = {  # how many, from, to
    'cvtdq2ps': (4, 'sd', 'f', 'a'), 'cvtps2dq': (4, 'f', 'd', 'fist32(c,a)'), 'cvttps2dq': (4, 'f', 'd', 'ftrunc32(a)'),
    'cvtdq2pd': (2, 'sd', 'g', 'a'), 'cvtpd2dq': (2, 'g', 'd', 'fist32(c,a)'), 'cvttpd2dq': (2, 'g', 'd', 'ftrunc32(a)'),
    'cvtps2pd': (2, 'f', 'g', 'a'), 'cvtpd2ps': (2, 'g', 'f', '(float)a'), 'cvtpi2ps': (2, 'sd', 'f', 'a'), 'cvtpi2pd': (2, 'sd', 'g', 'a'),
    'cvtps2pi': (2, 'f', 'd', 'fist32(c,a)'), 'cvttps2pi': (2, 'f', 'd', 'ftrunc32(a)'), 'cvtpd2pi': (2, 'g', 'd', 'fist32(c,a)'), 'cvttpd2pi': (2, 'g', 'd', 'ftrunc32(a)'),
    'cvtss2sd': (1, 'f', 'g', 'a'), 'cvtsd2ss': (1, 'g', 'f', '(float)a'),
}
SSE3 = {  # a: what is there, s: the other
    'movddup': 'd.q[0]=d.q[1]=s.q[0];', 'movshdup': 'd.d[0]=d.d[1]=s.d[1];d.d[2]=d.d[3]=s.d[3];', 'movsldup': 'd.d[0]=d.d[1]=s.d[0];d.d[2]=d.d[3]=s.d[2];',
    'addsubps': 'd.f[0]=a.f[0]-s.f[0];d.f[1]=a.f[1]+s.f[1];d.f[2]=a.f[2]-s.f[2];d.f[3]=a.f[3]+s.f[3];', 'addsubpd': 'd.g[0]=a.g[0]-s.g[0];d.g[1]=a.g[1]+s.g[1];',
    'haddps': 'd.f[0]=a.f[0]+a.f[1];d.f[1]=a.f[2]+a.f[3];d.f[2]=s.f[0]+s.f[1];d.f[3]=s.f[2]+s.f[3];', 'haddpd': 'd.g[0]=a.g[0]+a.g[1];d.g[1]=s.g[0]+s.g[1];',
    'hsubps': 'd.f[0]=a.f[0]-a.f[1];d.f[1]=a.f[2]-a.f[3];d.f[2]=s.f[0]-s.f[1];d.f[3]=s.f[2]-s.f[3];', 'hsubpd': 'd.g[0]=a.g[0]-a.g[1];d.g[1]=s.g[0]-s.g[1];',
}
VECTORS = {'ldmxcsr', 'stmxcsr', 'movnti', 'cvtss2si', 'cvtsd2si', 'cvttss2si', 'cvttsd2si'}  # those without such a register. 3DNow! is left out: programs ask for it first


def wide(i):
    return any(o.type == X86_OP_REG and o.reg in WIDE for o in i.operands)


def vector(i):
    m, ops = i.mnemonic, i.operands
    if m == 'ldmxcsr':
        return f'c->mxcsr=M32({ea(i, ops[0])});'
    if m == 'stmxcsr':
        return f'M32({ea(i, ops[0])})=c->mxcsr;'
    if m == 'movnti':
        return wr(i, ops[0], rd(i, ops[1]))
    reg = lambda o: o.type == X86_OP_REG and o.reg in WIDE
    D, W = WIDE[ops[0].reg] if reg(ops[0]) else (None, 16)

    def get(o, n):  # into s; what is beyond is zero
        return f'Vec s={WIDE[o.reg][0]};' if reg(o) else f'Vec s={{}};memcpy(&s,&M8({ea(i, o)}),{n});'

    def put(o, v, n):
        return f'memcpy(&M8({ea(i, o)}),&{v},{n});'

    if m in EACH:
        lane, x = EACH[m]
        one = lane[-1] == '1'
        lane = lane.rstrip('1')
        n = 1 if one else W // LANES[lane]
        if not one and W == 16 and (lane == 'f' or m in LOGIC):
            return f'{{{get(ops[1], W)}auto a={D}.{"i" if m in LOGIC else "v"},b=s.{"i" if m in LOGIC else "v"};{D}.{"i" if m in LOGIC else "v"}={AT_ONCE.get(x, x)};}}'
        return f'{{{get(ops[1], LANES[lane] if one else W)}for(int k=0;k<{n};k++){{auto a={D}.{lane}[k],b=s.{lane}[k];{D}.{lane}[k]={x};}}}}'
    if m[:3] == 'cmp' and m[-2:] in ('ps', 'pd', 'ss', 'sd'):
        x = COMPARE.get(m[3:-2]) or (COMPARE[list(COMPARE)[ops[2].imm & 7]] if len(ops) == 3 else None)
        lane, to = ('f', 'd') if m[-1] == 's' else ('g', 'q')
        one = m[-2] == 's'
        if x and not one and lane == 'f' and 'a!=a' not in x and 'a==a' not in x:
            return f'{{{get(ops[1], 16)}auto a={D}.v,b=s.v;{D}.i={x.replace("!", "~") if x[0] == "!" else x};}}'
        return x and f'{{{get(ops[1], LANES[lane] if one else 16)}for(int k=0;k<{1 if one else 16 // LANES[lane]};k++){{auto a={D}.{lane}[k],b=s.{lane}[k];{D}.{to}[k]={x}?-1:0;}}}}'
    if m in COPY:
        return f'{{{get(ops[1], W)}{D}=s;}}' if D else put(ops[0], WIDE[ops[1].reg][0], WIDE[ops[1].reg][1])
    if m in ('movss', 'movsd', 'movd', 'movq'):
        n = {'movss': 4, 'movsd': 8, 'movd': 4, 'movq': 8}[m]
        if not D:
            s = WIDE[ops[1].reg][0]
            return wr(i, ops[0], f'{s}.d[0]') if ops[0].type == X86_OP_REG else put(ops[0], s, n)
        if ops[1].type == X86_OP_REG and not reg(ops[1]):
            return f'{{u32 v={rd(i, ops[1])};{D}={{}};{D}.d[0]=v;}}'
        if reg(ops[1]) and m in ('movss', 'movsd'):  # from one register to another the rest stays
            return f'{{{get(ops[1], n)}{D}.{"d" if n == 4 else "q"}[0]=s.{"d" if n == 4 else "q"}[0];}}'
        return f'{{{get(ops[1], n)}{D}={{}};memcpy(&{D},&s,{n});}}'
    if m in ('movdq2q', 'movq2dq'):
        return f'{{{get(ops[1], 8)}{D}={{}};{D}.q[0]=s.q[0];}}'
    if m in ('movlps', 'movlpd', 'movhps', 'movhpd', 'movhlps', 'movlhps'):
        half = int(m[3] == 'h' and m != 'movhlps' or m == 'movlhps')
        if not D:
            return f'M64({ea(i, ops[0])})={WIDE[ops[1].reg][0]}.q[{half}];'
        return f'{{{get(ops[1], 8)}{D}.q[{half}]=s.q[{int(m == "movhlps")}];}}'
    if m in ('comiss', 'ucomiss', 'comisd', 'ucomisd'):
        lane = 'f' if m[-1] == 's' else 'g'
        return f'{{{get(ops[1], LANES[lane])}auto a={D}.{lane}[0],b=s.{lane}[0];cf=!(a>=b);zf=!(a<b||a>b);pf=a!=a||b!=b;sf=of=0;}}'
    if m in ('cvtsi2ss', 'cvtsi2sd'):
        return f'{D}.{"f" if m[-1] == "s" else "g"}[0]=(s32){rd(i, ops[1])};'
    if m in ('cvtss2si', 'cvtsd2si', 'cvttss2si', 'cvttsd2si'):
        lane = 'f' if 'ss2' in m else 'g'
        return f'{{{get(ops[1], LANES[lane])}{wr(i, ops[0], ("ftrunc32(" if m[3] == "t" else "fist32m(c,") + f"s.{lane}[0])")}}}'
    if m in SSE3:
        return f'{{{get(ops[1], 8 if m == "movddup" else 16)}Vec a={D};Vec&d={D};{SSE3[m]}}}'
    if m in CHANGE:
        n, a, b, x = CHANGE[m]
        clear = '' if n == 1 or m in ('cvtpi2ps',) else f'{D}={{}};'
        return f'{{{get(ops[1], n * LANES[a])}{clear}for(int k=0;k<{n};k++){{auto a=s.{a}[k];{D}.{b}[k]={x.replace("fist32(", "fist32m(")};}}}}'
    if m in ('psllw', 'pslld', 'psllq', 'psrlw', 'psrld', 'psrlq', 'psraw', 'psrad'):
        lane = {'w': 'w', 'd': 'd', 'q': 'q'}[m[-1]]
        bits = LANES[lane] * 8
        n = f'u64 n={ops[1].imm & 255};' if ops[1].type == X86_OP_IMM else get(ops[1], W) + 'u64 n=s.q[0];'
        if m[2] == 's' and m[3] == 'r' and m[4] == 'a' or m.startswith('psra'):
            return f'{{{n}if(n>{bits - 1})n={bits - 1};for(int k=0;k<{W // LANES[lane]};k++){D}.s{lane}[k]>>=n;}}'
        return f'{{{n}for(int k=0;k<{W // LANES[lane]};k++){D}.{lane}[k]=n>{bits - 1}?0:{D}.{lane}[k]{"<<" if m[3] == "l" and m[2] == "l" or m.startswith("psll") else ">>"}n;}}'
    if m in ('pslldq', 'psrldq'):
        n = min(ops[1].imm & 255, 16)
        return f'{{Vec s={D};{D}={{}};memcpy({D}.b+{n if m == "pslldq" else 0},s.b+{0 if m == "pslldq" else n},{16 - n});}}'
    if m[:5] in ('punpc', 'unpck'):
        lane = {'bw': 'b', 'wd': 'w', 'dq': 'd', 'qdq': 'q', 'ps': 'd', 'pd': 'q'}[m[7:] if m[0] == 'p' else m[6:]]
        high = (m[6] if m[0] == 'p' else m[5]) == 'h'
        n = W // LANES[lane]
        if W == 16 and lane == 'd':
            return f'{{{get(ops[1], W)}{D}.v=__builtin_shufflevector({D}.v,s.v,{"2,6,3,7" if high else "0,4,1,5"});}}'
        return f'{{{get(ops[1], W)}Vec a={D};for(int k=0;k<{n // 2};k++){D}.{lane}[2*k]=a.{lane}[k+{n // 2 if high else 0}],{D}.{lane}[2*k+1]=s.{lane}[k+{n // 2 if high else 0}];}}'
    if m in ('packsswb', 'packssdw', 'packuswb'):
        a, b, t = {'packsswb': ('sw', 'sb', 's8'), 'packssdw': ('sd', 'sw', 's16'), 'packuswb': ('sw', 'b', 'u8')}[m]
        n = W // LANES[a]
        return f'{{{get(ops[1], W)}Vec a={D};for(int k=0;k<{n};k++){D}.{b}[k]=clip<{t}>(a.{a}[k]),{D}.{b}[k+{n}]=clip<{t}>(s.{a}[k]);}}'
    if m == 'pmaddwd':
        return f'{{{get(ops[1], W)}Vec a={D};for(int k=0;k<{W // 4};k++){D}.d[k]=(u32)(a.sw[2*k]*s.sw[2*k])+(u32)(a.sw[2*k+1]*s.sw[2*k+1]);}}'
    if m == 'psadbw':
        return f'{{{get(ops[1], W)}Vec a={D};for(int k=0;k<{W // 8};k++){{u64 v=0;for(int j=0;j<8;j++)v+=abs(a.b[8*k+j]-s.b[8*k+j]);{D}.q[k]=v;}}}}'
    if m in ('pshufd', 'pshufw', 'pshuflw', 'pshufhw', 'shufps', 'shufpd'):
        x = ops[2].imm & 255
        if m == 'shufpd':
            return f'{{{get(ops[1], 16)}Vec a={D};{D}.q[0]=a.q[{x & 1}];{D}.q[1]=s.q[{x >> 1 & 1}];}}'
        pick = [x >> 2 * k & 3 for k in range(4)]
        if m == 'shufps':
            return f'{{{get(ops[1], 16)}{D}.v=__builtin_shufflevector({D}.v,s.v,{pick[0]},{pick[1]},{pick[2] + 4},{pick[3] + 4});}}'
        lane, base = ('d', 0) if m == 'pshufd' else ('w', 4 if m == 'pshufhw' else 0)
        return f'{{{get(ops[1], W)}{D}=s;' + ''.join(f'{D}.{lane}[{k + base}]=s.{lane}[{p + base}];' for k, p in enumerate(pick)) + '}'
    if m == 'pinsrw':
        return f'{D}.w[{ops[2].imm & (W // 2 - 1)}]=(u16){rd(i, ops[1])};'
    if m == 'pextrw':
        s, n = WIDE[ops[1].reg]
        return wr(i, ops[0], f'(u32){s}.w[{ops[2].imm & (n // 2 - 1)}]')
    if m in ('pmovmskb', 'movmskps', 'movmskpd'):
        s, n = WIDE[ops[1].reg]
        lane = {'pmovmskb': 'sb', 'movmskps': 'sd', 'movmskpd': 'sq'}[m]
        return f'{{u32 v=0;for(int k=0;k<{n // LANES[lane]};k++)v|=({s}.{lane}[k]<0)<<k;{wr(i, ops[0], "v")}}}'
    if m in ('maskmovq', 'maskmovdqu'):
        a, n = WIDE[ops[-2].reg]
        return f'for(int k=0;k<{n};k++)if({WIDE[ops[-1].reg][0]}.sb[k]<0)M8(edi+k)={a}.b[k];'
    return None


def call(t):
    t = real(t)
    entries_called.add(t)
    return f'f_{t:x}(c);'


entries_called = set()
smalls = {}


def small(t):
    """The instructions of a function that only runs from top to bottom and is short, or None: it can stand where it is called."""
    t = real(t)
    if t not in smalls:
        smalls[t] = None  # one that calls itself is none
        o, a = [], t
        while t not in native and t not in flagged and code(a) and len(o) < 28 and (i := dis(a)):
            if a in PATCHES or i.mnemonic in ('int3', 'hlt', 'rdtsc', 'cpuid') or isjmp(i) or iscc(i) or throws(i) or i.mnemonic.startswith(('rep', 'loop', 'j')) or sets_jump(i):
                break
            if i.mnemonic == 'call':
                x = i.operands[0]
                at = x.imm & 0xFFFFFFFF if x.type == X86_OP_IMM else link.get(x.mem.disp, 0) if x.type == X86_OP_MEM and not x.mem.base and not x.mem.index else 0
                if not code(at) or not (inner := small(at)) or len(o) + len(inner) > 28:
                    break
            o.append(i)
            if i.mnemonic == 'ret':
                smalls[t] = o
                break
            a += i.size
    return smalls[t]


def inline(t, self_entry):
    """SMALL's code for the middle of another function: there every register already is where it belongs."""
    o = small(t)
    live, lives = frozenset(), []
    for i in reversed(o):
        lives.append(live)
        read, written = flag_rw(i)
        live = read | (live - written)
    if live:
        return None
    s, was = '', floats.state()
    for i, l in zip(o[:-1], reversed(lives)):
        x = emit(i, l, {}, self_entry)
        if x is None:
            floats.state(*was)
            return None
        s += x
    return f'{{esp-=4;{s}esp+={4 + (o[-1].operands[0].imm if o[-1].operands else 0)};}}'


def emit(i, live, labels, self_entry):
    m = i.mnemonic
    ops = i.operands
    a = i.address
    b0 = next(x for x in i.bytes if x not in (0x9B, 0x66, 0x2E, 0x3E, 0x26, 0x64, 0x65)) if any(x != 0x9B for x in i.bytes) else 0

    def go(t):
        if t in labels:
            return f'goto L_{t:x};'
        if t in entries:
            return f'{{{SPILL}{call(t)}return;}}'
        return f'{{{SPILL}bad_insn(c,{t:#x});}}'

    if 0xD8 <= b0 <= 0xDF:
        return floats.run(x87(i))
    if wide(i) or m in VECTORS:
        return vector(i)
    if m == 'cpuid':
        return 'cpu_id(eax,ebx,ecx,edx);'
    if m == 'rdtsc':
        return '{u64 v=cpu_cycles();eax=(u32)v;edx=(u32)(v>>32);}'
    if m in ('bsr', 'bsf'):
        x = '31-__builtin_clz(v)' if m == 'bsr' else '__builtin_ctz(v)'
        return f'{{u32 v={rd(i, ops[1])};zf=v==0;if(v){{{wr(i, ops[0], x)}}}}}'
    if m in ('nop', 'wait', 'cli', 'sti', 'emms', 'femms', 'prefetchnta', 'prefetcht0', 'prefetcht1', 'prefetcht2', 'prefetch', 'prefetchw', 'sfence', 'lfence', 'mfence', 'pause', 'endbr32'):
        return ''
    if m == 'mov':
        if ops[1].type == X86_OP_REG and ops[1].reg in SEGMENTS:  # only programs that look at their environment want these
            return wr(i, ops[0], SEGMENTS[ops[1].reg])
        if any(o.type == X86_OP_REG and o.reg not in REG for o in ops):
            return None
        return wr(i, ops[0], rd(i, ops[1]))
    if m.startswith('cmov'):
        return f'{{u{ops[0].size * 8} v={rd(i, ops[1])};if({CC[m[4:]][1]}){{{wr(i, ops[0], "v")}}}}}'
    if m == 'lea':
        return wr(i, ops[0], ea(i, ops[1]))
    if m == 'push':
        if ops[0].type == X86_OP_REG and ops[0].reg not in REG:
            return f'esp-=4;M32(esp)={SEGMENTS[ops[0].reg]};' if ops[0].reg in SEGMENTS else None
        if ops[0].size == 2 and i.bytes[0] == 0x66:
            return f'{{u16 v={rd(i, ops[0])};esp-=2;M16(esp)=v;}}'
        if ops[0].type == X86_OP_IMM:
            if i.imm_offset and a + i.imm_offset in patched:
                return f'esp-=4;M32(esp)=M32({a + i.imm_offset:#x});'
            return f'esp-=4;M32(esp)={ops[0].imm & 0xFFFFFFFF:#x}u;'
        return f'{{u32 v={rd(i, ops[0])};esp-=4;M32(esp)=v;}}'
    if m == 'pop':
        if ops[0].type == X86_OP_REG and ops[0].reg not in REG:
            return 'esp+=4;' if ops[0].reg in SEGMENTS else None
        w = ops[0].size
        return f'{{u32 v=M{w * 8}(esp);esp+={w};{wr(i, ops[0], "v")}}}'
    if m == 'leave':
        return 'esp=ebp;ebp=M32(esp);esp+=4;'
    if m == 'call':
        o = ops[0]
        ret = a + i.size
        pre = f'esp-=4;M32(esp)={ret:#x}u;{SPILL}'
        if o.type == X86_OP_IMM:
            t = o.imm & 0xFFFFFFFF
            j = dis(t)
            if (
                j
                and j.mnemonic == 'jmp'
                and j.operands[0].type == X86_OP_MEM
                and j.operands[0].mem.disp in imp_idx
                and not j.operands[0].mem.base
                and not j.operands[0].mem.index
            ):
                return f'{pre}import_fn[{imp_idx[j.operands[0].mem.disp]}](c);{LOAD}'
            t = real(t)
            if not live and code(t) and small(t) and (x := inline(t, self_entry)):
                return x
            return f'{pre}{call(t)}{LOAD}' if code(t) else None
        if o.type == X86_OP_MEM and not o.mem.base and not o.mem.index and o.mem.disp in imp_idx:
            return f'{pre}import_fn[{imp_idx[o.mem.disp]}](c);{LOAD}'
        if o.type == X86_OP_MEM and not o.mem.base and not o.mem.index and code(link.get(o.mem.disp, 0)):
            if not live and small(link[o.mem.disp]) and (x := inline(link[o.mem.disp], self_entry)):
                return x
            return f'{pre}{call(real(link[o.mem.disp]))}{LOAD}'
        return f'{{u32 v={rd(i, o)};{pre}call_addr(c,v);{LOAD}}}'
    if m == 'ret':
        n = 4 + (ops[0].imm if ops else 0)
        chk = f'if(esp!=esp0)clobbered(c,{a:#x},esp0,esp,0,0);' if CHECK else ''
        return f'{chk}esp+={n};{SPILL}{FLAGS_OUT if self_entry in flagged else ""}return;'
    if m == 'jmp':
        o = ops[0]
        if o.type == X86_OP_IMM:
            return go(o.imm & 0xFFFFFFFF)
        t = table_base(i)
        if t and not o.mem.base:
            cases = ''.join(f'case {k}:goto L_{x:x};' for k, x in enumerate(table(t)))
            return f'switch({REG[o.mem.index][0]}){{{cases}default:{{u32 v={rd(i, o)};{SPILL}call_addr(c,v);return;}}}}'
        if o.type == X86_OP_MEM and not o.mem.base and not o.mem.index and o.mem.disp in imp_idx:
            return f'{SPILL}import_fn[{imp_idx[o.mem.disp]}](c);return;'
        if o.type == X86_OP_MEM and not o.mem.base and not o.mem.index and code(link.get(o.mem.disp, 0)):
            return f'{SPILL}{call(real(link[o.mem.disp]))}return;'
        return f'{{u32 v={rd(i, o)};{SPILL}call_addr(c,v);return;}}'
    if iscc(i):
        t = ops[0].imm & 0xFFFFFFFF
        cond = {'jecxz': '!ecx', 'loop': '--ecx', 'loope': '(--ecx&&zf)', 'loopne': '(--ecx&&!zf)'}.get(m) or CC[m[1:]][1]
        return f'if({cond}){go(t)}'
    if m.startswith('set'):
        return wr(i, ops[0], f'(u8)({CC[m[3:]][1]})')
    if m in ('add', 'sub', 'cmp', 'and', 'or', 'xor', 'test', 'adc', 'sbb'):
        s = ops[0].size
        T = f'u{s * 8}'
        hb = s * 8 - 1
        r = f'{{{T} a={rd(i, ops[0])},b={rd(i, ops[1])};'
        C = {'add': '+', 'sub': '-', 'cmp': '-', 'and': '&', 'test': '&', 'or': '|', 'xor': '^', 'adc': '+', 'sbb': '-'}[m]
        extra = f'{C}cf' if m in ('adc', 'sbb') else ''
        r += f'{T} r=a{C}b{extra};'
        if m in ('add', 'adc'):
            if 'c' in live:
                r += f'cf=((u64)a+b{extra})>>{s * 8}&1;'
            if 'o' in live:
                r += f'of=(u32)((a^r)&(b^r))>>{hb}&1;'
        elif m in ('sub', 'cmp', 'sbb'):
            if 'c' in live:
                r += 'cf=a<b;' if m != 'sbb' else 'cf=(u64)a<(u64)b+cf;'
            if 'o' in live:
                r += f'of=(u32)((a^b)&(a^r))>>{hb}&1;'
        else:
            if 'c' in live:
                r += 'cf=0;'
            if 'o' in live:
                r += 'of=0;'
        r += zsp(live, s)
        if m not in ('cmp', 'test'):
            r += wr(i, ops[0], 'r')
        return r + '}'
    if m in ('inc', 'dec', 'neg', 'not'):
        s = ops[0].size
        T = f'u{s * 8}'
        top = 1 << (s * 8 - 1)
        r = f'{{{T} a={rd(i, ops[0])};{T} r=' + {'inc': 'a+1', 'dec': 'a-1', 'neg': '-a', 'not': '~a'}[m] + ';'
        if m != 'not':
            if 'c' in live and m == 'neg':
                r += 'cf=a!=0;'
            if 'o' in live:
                r += f'of=r=={top if m != "dec" else top - 1:#x}u;'
            r += zsp(live, s)
        return r + wr(i, ops[0], 'r') + '}'
    if m in ('shl', 'sal', 'shr', 'sar'):
        s = ops[0].size
        w = s * 8
        T = f'u{w}'
        r = f'{{{T} a={rd(i, ops[0])};u32 n=({rd(i, ops[1])})&31;if(n){{'
        if m in ('shl', 'sal'):
            r += f'{T} r=(u64)a<<n;'
            if live & set('co'):
                r += f'cf=((u64)a<<n)>>{w}&1;'
            if 'o' in live:
                r += f'of=(r>>{w - 1})^cf;'
        else:
            r += f'{T} r=(s64)({"s" if m == "sar" else "u"}{w})a>>n;'
            if 'c' in live:
                r += f'cf=(s64)(s{w})a>>(n-1)&1;' if m == 'sar' else 'cf=(u64)a>>(n-1)&1;'
            if 'o' in live:
                r += 'of=0;' if m == 'sar' else f'of=a>>{w - 1};'
        return r + zsp(live, s) + wr(i, ops[0], 'r') + '}}'
    if m in ('rol', 'ror'):
        s = ops[0].size
        w = s * 8
        T = f'u{w}'
        x = f'(a<<n)|(a>>(({w}-n)&{w - 1}))' if m == 'rol' else f'(a>>n)|(a<<(({w}-n)&{w - 1}))'
        cf = ('cf=r&1;' if m == 'rol' else f'cf=r>>{w - 1};') if live & set('co') else ''
        cf += (f'of=cf^r>>{w - 1};' if m == 'rol' else f'of=(r>>{w - 1}^r>>{w - 2})&1;') if 'o' in live else ''
        return f'{{{T} a={rd(i, ops[0])};u32 N={rd(i, ops[1])},n=N&{w - 1};{T} r={x};{f"if(N&31){{{cf}}}" if cf else ""}{wr(i, ops[0], "r")}}}'
    if m in ('rcl', 'rcr'):
        s = ops[0].size
        w = s * 8
        T = f'u{w}'
        st = f'u32 o=a>>{w - 1};a=(a<<1)|cf;cf=o;' if m == 'rcl' else f'u32 o=a&1;a=(a>>1)|((u64)cf<<{w - 1});cf=o;'
        of = ('of=cf^a>>%d;' % (w - 1) if m == 'rcl' else f'of=(a>>{w - 1}^a>>{w - 2})&1;') if 'o' in live else ''
        return f'{{{T} a={rd(i, ops[0])};u32 N=({rd(i, ops[1])})&31;for(u32 n=N;n;n--){{{st}}}{"if(N)" + of if of else ""}{wr(i, ops[0], "a")}}}'
    if m in ('shld', 'shrd') and ops[0].size == 2:
        x = '((u32)a<<16|b)<<n>>16' if m == 'shld' else '((u32)b<<16|a)>>n'
        cf = 'cf=a>>(16-n)&1;' if m == 'shld' else 'cf=a>>(n-1)&1;'
        return f'{{u16 a={rd(i, ops[0])},b={rd(i, ops[1])};u32 n=({rd(i, ops[2])})&15;if(n){{u16 r={x};{cf if "c" in live else ""}{"of=(a^r)>>15;" if "o" in live else ""}{zsp(live, 2)}{wr(i, ops[0], "r")}}}}}'
    if m in ('shld', 'shrd') and ops[0].size == 4:
        x = '(a<<n)|(b>>(32-n))' if m == 'shld' else '(a>>n)|(b<<(32-n))'
        cf = 'cf=a>>(32-n)&1;' if m == 'shld' else 'cf=a>>(n-1)&1;'
        cf = (cf if 'c' in live else '') + ('of=(a^r)>>31;' if 'o' in live else '')
        live |= {'c'}
        return f'{{u32 a={rd(i, ops[0])},b={rd(i, ops[1])},n=({rd(i, ops[2])})&31;if(n){{u32 r={x};{cf if "c" in live else ""}{zsp(live, 4)}{wr(i, ops[0], "r")}}}}}'
    if m in ('movzx', 'movsx'):
        return wr(i, ops[0], f'(u32)({"s" if m == "movsx" else "u"}{ops[1].size * 8}){rd(i, ops[1])}')
    if m == 'imul' and len(ops) > 1:
        s = ops[0].size
        x, y = (ops[0], ops[1]) if len(ops) == 2 else (ops[1], ops[2])
        fl = f'cf=of=(p!=(s{s * 8})p);' if live & set('co') else ''
        return f'{{s64 p=(s64)(s{s * 8}){rd(i, x)}*(s{s * 8}){rd(i, y)};{fl}{wr(i, ops[0], f"(u{s * 8})p")}}}'
    if m in ('mul', 'imul'):
        s = ops[0].size
        g = 's' if m == 'imul' else 'u'
        w = s * 8
        fl = f'cf=of=(p!=({g}64)({g}{w})p);' if live & set('co') else ''
        head = f'{{{g}64 p=({g}64)({g}{w})eax*({g}{w}){rd(i, ops[0])};{fl}'
        if s == 4:
            return head + 'eax=(u32)p;edx=(u32)((u64)p>>32);}'
        if s == 2:
            return head + 'eax=(eax&0xffff0000u)|(u16)p;edx=(edx&0xffff0000u)|(u16)(p>>16);}'
        return head + 'eax=(eax&0xffff0000u)|(u16)p;}'
    if m in ('div', 'idiv'):
        s = ops[0].size
        g = 's' if m == 'idiv' else 'u'
        if s == 4:
            return f'{{{g}64 n=({g}64)((u64)edx<<32|eax);{g}64 d=({g}32){rd(i, ops[0])};if(!d)bad_insn(c,{a:#x});eax=(u32)(n/d);edx=(u32)(n%d);}}'
        if s == 2:
            return f'{{{g}32 n=({g}32)(edx<<16|(u16)eax);{g}32 d=({g}16){rd(i, ops[0])};if(!d)bad_insn(c,{a:#x});eax=(eax&0xffff0000u)|(u16)(n/d);edx=(edx&0xffff0000u)|(u16)(n%d);}}'
        return f'{{{g}32 n=({g}16)eax;{g}32 d=({g}8){rd(i, ops[0])};if(!d)bad_insn(c,{a:#x});eax=(eax&0xffff0000u)|(u8)(n/d)|(u32)(u8)(n%d)<<8;}}'
    if m == 'cdq':
        return 'edx=(u32)((s32)eax>>31);'
    if m == 'cwde':
        return 'eax=(u32)(s16)eax;'
    if m == 'cbw':
        return 'eax=(eax&0xffff0000u)|(u16)(s8)eax;'
    if m == 'cwd':
        return 'edx=(edx&0xffff0000u)|(u16)((s16)eax>>15);'
    if m == 'xchg':
        return (
            f'{{u32 x={rd(i, ops[0])},y={rd(i, ops[1])};{wr(i, ops[0], "y")}{wr(i, ops[1], "x")}}}'
            if ops[0].type == X86_OP_REG
            else f'{{u32 A={ea(i, ops[0])};u32 x=M{ops[0].size * 8}(A),y={rd(i, ops[1])};M{ops[0].size * 8}(A)=y;{wr(i, ops[1], "x")}}}'
        )
    if m == 'bswap':
        return wr(i, ops[0], f'__builtin_bswap32({rd(i, ops[0])})')
    if m in ('bt', 'bts', 'btr', 'btc'):
        w = ops[0].size * 8
        new = {'bt': '', 'bts': 'v|(1u<<n)', 'btr': 'v&~(1u<<n)', 'btc': 'v^(1u<<n)'}[m]
        if ops[0].type == X86_OP_REG or ops[1].type == X86_OP_IMM:
            return f'{{u32 v={rd(i, ops[0])},n=({rd(i, ops[1])})&{w - 1};cf=v>>n&1;{wr(i, ops[0], new) if new else ""}}}'
        far = f'(s{w}){rd(i, ops[1])}>>{5 if w == 32 else 4}'  # a number of a bit in memory may lead far away
        return f'{{u32 A={ea(i, ops[0])}+(u32)({far})*{w // 8},n=({rd(i, ops[1])})&{w - 1},v=M{w}(A);cf=v>>n&1;{f"M{w}(A)={new};" if new else ""}}}'
    if m in ('cmpxchg', 'xadd'):
        w = ops[0].size * 8
        get = f'u32 A={ea(i, ops[0])};u{w} a=M{w}(A)' if ops[0].type == X86_OP_MEM else f'u{w} a={rd(i, ops[0])}'
        put = lambda v: f'M{w}(A)={v};' if ops[0].type == X86_OP_MEM else wr(i, ops[0], v)
        if m == 'xadd':
            return f'{{{get},b={rd(i, ops[1])},r=a+b;cf=r<a;of=(u32)((a^r)&(b^r))>>{w - 1}&1;{zsp(ALL, w // 8)}{wr(i, ops[1], "a")}{put("r")}}}'
        was = {8: 'eax=(eax&~0xffu)|a;', 16: 'eax=(eax&~0xffffu)|a;', 32: 'eax=a;'}[w]
        return f'{{{get},b=(u{w})eax,n={rd(i, ops[1])};{{u{w} r=b-a;cf=b<a;of=(u32)((b^a)&(b^r))>>{w - 1}&1;{zsp(ALL, w // 8)}}}if(a==b){{{put("n")}}}else{{{was}}}}}'
    if m == 'cmpxchg8b':
        return f'{{u32 A={ea(i, ops[0])};u64 a=M64(A);zf=a==((u64)edx<<32|eax);if(zf)M64(A)=(u64)ecx<<32|ebx;else{{eax=(u32)a;edx=(u32)(a>>32);}}}}'
    if m == 'aam':
        return f'{{u32 a=(u8)eax,d={ops[0].imm & 255 if ops else 10};if(!d)bad_insn(c,{a:#x});u8 r=a%d;eax=(eax&0xffff0000u)|(a/d)<<8|r;cf=of=0;{zsp(ALL, 1)}}}'
    if m == 'aad':
        return f'{{u8 r=(u8)eax+(u8)(eax>>8)*{ops[0].imm & 255 if ops else 10};eax=(eax&0xffff0000u)|r;cf=of=0;{zsp(ALL, 1)}}}'
    if m == 'enter' and not ops[1].imm:
        return f'esp-=4;M32(esp)=ebp;ebp=esp;esp-={ops[0].imm & 0xFFFF:#x};'
    if m == 'xlatb':
        return 'eax=(eax&0xffffff00u)|M8(ebx+(u8)eax);'
    if m == 'sahf':
        return '{u32 h=eax>>8;cf=h&1;pf=h>>2&1;zf=h>>6&1;sf=h>>7&1;}'
    if m == 'lahf':
        return 'eax=(eax&0xffff00ffu)|(cf|2|pf<<2|zf<<6|sf<<7)<<8;'
    if m in ('pushf', 'pushfw'):
        return 'esp-=2;M16(esp)=cf|2|pf<<2|zf<<6|sf<<7|df<<10|of<<11|0x200;'
    if m in ('popf', 'popfw'):
        return '{u32 v=M16(esp);esp+=2;cf=v&1;pf=v>>2&1;zf=v>>6&1;sf=v>>7&1;df=v>>10&1;of=v>>11&1;}'
    if m == 'pushfd':
        return 'esp-=4;M32(esp)=cf|2|pf<<2|zf<<6|sf<<7|df<<10|of<<11|0x200;'
    if m == 'popfd':
        return '{u32 v=M32(esp);esp+=4;cf=v&1;pf=v>>2&1;zf=v>>6&1;sf=v>>7&1;df=v>>10&1;of=v>>11&1;}'
    if m in ('clc', 'stc', 'cmc'):
        return {'clc': 'cf=0;', 'stc': 'cf=1;', 'cmc': 'cf=!cf;'}[m]
    if m in ('cld', 'std'):
        return f'df={int(m == "std")};'
    if m == 'pushal':
        return '{u32 s=esp;' + ''.join(f'esp-=4;M32(esp)={"s" if n == "esp" else n};' for n in R32) + '}'
    if m == 'popal':
        return ''.join(f'{"" if n == "esp" else n + "=M32(esp);"}esp+=4;' for n in reversed(R32))
    q = m.split()
    base = q[-1]
    rep = q[0] if len(q) > 1 else ''
    if (
        base[:-1] in ('movs', 'stos', 'lods', 'scas', 'cmps')
        and base[-1] in 'bwd'
        and not any(o.type == X86_OP_MEM and o.mem.segment == X86_REG_FS for o in ops)
    ):
        z = {'b': 1, 'w': 2, 'd': 4}[base[-1]]
        k = base[:-1]
        w = z * 8
        st = f'(df?-{z}u:{z}u)'
        if k == 'movs':
            return f'rep_movs(edi,esi,ecx,{z},df);ecx=0;' if rep else f'M{w}(edi)=M{w}(esi);edi+={st};esi+={st};'
        if k == 'stos':
            return f'rep_stos(edi,eax,ecx,{z},df);ecx=0;' if rep else f'M{w}(edi)=(u{w})eax;edi+={st};'
        if k == 'lods':
            one = f'{wr(i, ops[0], f"M{w}(esi)")}esi+={st};'
            return f'while(ecx){{ecx--;{one}}}' if rep else one
        x, y = (f'(u{w})eax', f'M{w}(edi)') if k == 'scas' else (f'M{w}(esi)', f'M{w}(edi)')
        body = f'u{w} a={x},b={y},r=a-b;edi+={st};' + (f'esi+={st};' if k == 'cmps' else '')
        fl = f'zf=r==0;cf=a<b;sf=r>>{w - 1};of=(u32)((a^b)&(a^r))>>{w - 1}&1;pf=parity(r);'
        if not rep:
            return f'{{{body}{fl}}}'
        return f'while(ecx){{ecx--;{body}{fl}if({"zf" if rep == "repne" else "!zf"})break;}}'
    return None


def func(e):
    labels = set()
    todo = [e]
    insns = {}
    targets = {e}
    while todo:
        a = todo.pop()
        while a not in insns:
            if a != e and a in hard:
                break
            i = dis(a)
            insns[a] = i
            if i is None:
                break
            if isjmp(i) or iscc(i):
                o = i.operands[0]
                if o.type == X86_OP_IMM:
                    ts = [o.imm & 0xFFFFFFFF]
                else:
                    ts = table(table_base(i)) if table_base(i) and not o.mem.base else []
                for t in ts:
                    if o.type == X86_OP_IMM and t != e and t in hard:
                        continue
                    if code(t):
                        targets.add(t)
                        todo.append(t)
            if isend(i):
                break
            a += i.size
    labels = targets
    order = sorted(insns)
    # flag liveness
    succ = {}
    rw = {}
    for a in order:
        i = insns[a]
        if i is None:
            succ[a] = []
            rw[a] = (frozenset(), ALL)
            continue
        s = []
        if isjmp(i) or iscc(i):
            o = i.operands[0]
            if o.type == X86_OP_IMM:
                s.append(o.imm & 0xFFFFFFFF)
            elif table_base(i) and not o.mem.base:
                s += table(table_base(i))
        if not isend(i):
            s.append(a + i.size)
        succ[a] = s
        rw[a] = (ALL, frozenset()) if i.mnemonic == 'ret' and e in flagged else flag_rw(i)
    livein = dict.fromkeys(order, frozenset())
    liveout = dict.fromkeys(order, frozenset())
    ch = True
    while ch:
        ch = False
        for a in reversed(order):
            lo = frozenset().union(*(livein.get(s, frozenset()) for s in succ[a]))
            li = rw[a][0] | (lo - rw[a][1])
            if lo != liveout[a] or li != livein[a]:
                liveout[a] = lo
                livein[a] = li
                ch = True
    if livein.get(e):
        warn.append(f'{e:#x}: flags {"".join(sorted(livein[e]))} live at entry')
    L = [
        f'void f_{e:x}(Ctx*c){{u32 '
        + ','.join(f'{n}=c->r[{k}]' for k, n in enumerate(R32))
        + ',t=c->top,cf=0,zf=0,sf=0,of=0,pf=0,df=0'
        + (',esp0=esp;' if CHECK else ';')
        + 'double S0,S1,S2,S3,S4,S5,S6,S7;'
    ]
    if order[0] != e:
        L.append(f'goto L_{e:x};')
    for n, a in enumerate(order):  # where one goes on that does not come next
        if insns[a] is not None and not isend(insns[a]) and a + insns[a].size in insns and order[n + 1 : n + 2] != [a + insns[a].size]:
            labels.add(a + insns[a].size)
    floats.flush()
    for n, a in enumerate(order):
        i = insns[a]
        if a in labels:
            L[-1] += floats.flush()
        s = f'L_{a:x}:;' if a in labels else ''
        x = None
        if i is not None:
            if i.mnemonic == 'call' and liveout[a] and not throws(i):
                t = i.operands[0]
                if t.type == X86_OP_IMM and code(t.imm & 0xFFFFFFFF):
                    asks.setdefault(e, set()).add(t.imm & 0xFFFFFFFF)
                else:
                    warn.append(f'{a:#x}: flags {"".join(sorted(liveout[a]))} used after a call nobody can follow')
            try:
                x = emit(i, liveout[a], insns, e)
                if x and sets_jump(i):
                    x += '/*setjmp*/'
                if x and i.mnemonic == 'call' and liveout[a]:
                    x += FLAGS_IN
                if throws(i):
                    x += '__builtin_unreachable();'
            except KeyError:
                x = None
        if x is None:
            if i is not None:
                unknown[i.mnemonic] += 1
                bad.setdefault(i.mnemonic, f'{a:#x} {i.mnemonic} {i.op_str} in {e:#x}')
            s += f'{floats.flush()}{SPILL}bad_insn(c,{a:#x});'
            L.append(s)
            continue
        s += PATCHES.get(a, '') + (floats.flush() if LEAVES.search(x) else '') + x
        if not isend(i):
            nx = a + i.size
            if nx not in insns:
                s += floats.flush()
                s += f'{{{SPILL}f_{nx:x}(c);return;}}' if nx in entries else f'{{{SPILL}bad_insn(c,{nx:#x});}}'
            elif n + 1 >= len(order) or order[n + 1] != nx:
                s += f'{floats.flush()}goto L_{nx:x};'
        L.append(s)
    txt = '\n'.join(L)
    # labels added late for overlapping code, and table targets that are other entries
    for t in labels:
        if f'\nL_{t:x}:;' not in txt:
            p = f'L_{t:x}:;'
            if t in insns:
                k = order.index(t) + (2 if order[0] != e else 1)
                L[k] = p + L[k]
            else:
                L.append(f'{p}{{{SPILL}f_{t:x}(c);return;}}')
    return registers('\n'.join(L) + '\n}\n')


def registers(text):
    """The registers of MMX and SSE, in variables while the function runs; unless it calls others more often than it uses them."""
    used = sorted(set(re.findall(r'c->([xm])\[(\d)\]', text)))
    if not used or len(re.findall(r'c->[xm]\[', text)) < 4 * text.count('c->top=t;'):
        return text
    text = re.sub(r'c->([xm])\[(\d)\]', lambda w: w[1].upper() + w[2], text)
    text = text.replace('c->top=t;', 'c->top=t;' + ''.join(f'c->{k}[{n}]={k.upper()}{n};' for k, n in used)).replace('t=c->top;', 't=c->top;' + ''.join(f'{k.upper()}{n}=c->{k}[{n}];' for k, n in used))
    return text.replace('double S0,', 'Vec ' + ','.join(f'{k.upper()}{n}=c->{k}[{n}]' for k, n in used) + ';double S0,', 1)


warn = []
bad = {}  # one place for each instruction nobody has written yet
asks = {}  # function -> those it calls and whose flags it looks at


def guarded(e, body):
    """A function that prepares for exceptions: when one ends in it, go on where its handler says."""
    if 'M32(0x0u+c->fsbase)=esp;' not in body and '/*setjmp*/' not in body:
        return body
    return body.replace(f'void f_{e:x}(', f'static void f_{e:x}_b(', 1) + f'void f_{e:x}(Ctx*c){{guard(c,f_{e:x}_b);}}\n'


def body(e):
    if e not in native:
        return guarded(e, func(e))
    mine = native[e]
    theirs = guarded(e, func(e)).replace(f'void f_{e:x}(', f'void f_{e:x}_game(', 1)
    return theirs + f'void {mine}(Ctx*);void f_{e:x}(Ctx*c){{{mine}(c);}}\n'


def worker(pipe):
    global tables, patched, hard, soft, native, flagged, entries
    told = set()
    while (order := pipe.recv()) is not None:  # until nobody finds anything new
        new = follow(*order) - told
        told.update(new)
        pipe.send((new, tables))
    pipe.send((hard, soft, patched))
    mine = [e for e in pipe.recv() if owner(e) == me and code(e) and dis(e) is not None]
    pipe.send({e: real(e) for e in mine})
    while (order := pipe.recv()) is not None:
        hard, soft, tables, patched, native, flagged, wanted = order
        entries = hard | soft
        for x in (unknown, bad, warn, entries_called, asks):
            x.clear()
        pipe.send(({e: body(e) for e in wanted if owner(e) == me}, set(entries_called), dict(unknown), dict(bad), list(warn), dict(asks)))


pipes = []
fork = get_context('fork')
for me in range(WORKERS):
    ours, theirs = fork.Pipe()
    fork.Process(target=worker, args=(theirs,), daemon=True).start()
    pipes.append(ours)


def ask(messages):
    for p, m in zip(pipes, messages):
        p.send(m)
    return [p.recv() for p in pipes]


known = set()


def explore(news, sure):
    global known
    news = set(news) - known
    known |= news
    while news:
        todo = [[] for _ in pipes]
        for a in news:
            todo[owner(a)].append(a)
        news = set()
        for new, t in ask([(w, sure) for w in todo]):
            news |= new
            tables.update(t)
        news -= known
        known |= news


explore(hard, True)
slots = {t + 4 * k for t in tables for k in range(len(table(t)))}  # the cases of a "switch" are no functions
pointers = {u32(r) for r in relocs if not code(r) and r not in slots and code(u32(r))}
for lib, base in MODULES.items():
    if libs[lib].OPTIONAL_HEADER.DATA_DIRECTORY[5].Size:
        continue
    for s in libs[lib].sections:  # no list of addresses: whatever looks like one
        if not s.Characteristics & 0x20000020:
            a = base + s.VirtualAddress
            for k, x in enumerate(struct.unpack_from(f'<{s.Misc_VirtualSize // 4}I', im, a - B) if a - B + s.Misc_VirtualSize <= len(im) else ()):
                if B <= x < END and is_code[x - B] and a + 4 * k not in slots and a + 4 * k not in imp_idx and plausible(x):
                    pointers.add(x)
for m in re.finditer(rb'[\x20-\x22]\x05\x93\x19', im) if stripped else ():  # what Microsoft's C++ notes about exceptions: destructors and "catch" blocks
    a = m.start() + B
    if not guessed(a) or a + 20 > END:
        continue
    count, undo, tries, blocks = struct.unpack_from('<4I', im, a - B + 4)
    found = [undo + 8 * k + 4 for k in range(count)] if count < 4096 else []
    for k in range(tries if tries < 1024 else 0):
        if B <= blocks + 20 * k < END - 20:
            n, catches = struct.unpack_from('<2I', im, blocks + 20 * k + 12 - B)
            found += [catches + 16 * j + 12 for j in range(n if n < 256 else 0)]
    pointers |= {u32(x) for x in found if B <= x < END - 4 and code(u32(x))}
    pointers |= {x.start() + B for x in re.finditer(re.escape(b'\xb8' + struct.pack('<I', a)), im) if code(x.start() + B)}  # the handler itself
for m in re.finditer(rb'\x6a\xff\x68(.{4})\x68.{4}', im, re.S) if stripped else ():  # and its C: __try, as (the one around it, filter, handler)
    a, k = struct.unpack('<I', m[1])[0], 0
    while guessed(m.start() + B) and B <= a + 12 * k < END - 12 and (u32(a + 12 * k) == 0xFFFFFFFF or u32(a + 12 * k) < k) and code(u32(a + 12 * k + 8)):
        pointers |= {x for x in (u32(a + 12 * k + 4), u32(a + 12 * k + 8)) if code(x)}
        k += 1
soft |= pointers
explore(soft, False)
for p in pipes:
    p.send(None)
for h, s, q in [p.recv() for p in pipes]:
    hard |= h
    soft |= s
    patched |= q
ends = {k: v for d in ask([hard | soft] * WORKERS) for k, v in d.items()}
hard = {ends[e] for e in hard if e in ends} | {e for e in hard if e in ends}
soft = ({ends[e] for e in soft if e in ends} | {e for e in soft if e in ends}) - hard
entries = hard | soft
es = sorted(entries)
native = {}  # address -> name of our own function
if (config.parent / 'replaced.txt').exists():
    bases = {pathlib.PurePath(k.replace('\\', '/')).name.upper(): v for k, v in MODULES.items()}
    for line in (config.parent / 'replaced.txt').read_text().splitlines():
        if line.strip() and line[0] != '#':
            lib, n, mine = line.split()
            at = find(n[1:]) if n[0] == '=' else int(n, 16) if n[:2] == '0x' else exports.get((lib.upper(), n))
            if at is None or real(at) not in entries:
                print('not in this game:', lib, n)
            else:
                native[real(at)] = mine


def save(name, text):  # only what changed, so that only that is compiled again
    path = out / name
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


out.mkdir(parents=True, exist_ok=True)
flagged, written, strange, wrong, odd, wants = set(), {}, collections.Counter(), {}, [], {}
todo = entries
while todo:  # again for functions that answer with a flag, once it is known that somebody looks at it
    asked = {}
    for texts, called, u, b, w, q in ask([(hard, soft, tables, patched, native, flagged, todo)] * WORKERS):
        written |= texts
        entries_called |= called
        if not flagged:
            strange.update(u)
            wrong.update(b)
            odd += w
        for caller, callees in q.items():
            asked[caller] = callees
    wants |= asked
    new = {real(t) for c in asked.values() for t in c} - flagged
    flagged |= new & entries
    todo = (new & entries) | {c for c, ts in wants.items() if any(real(t) in new for t in ts)}
for p in pipes:
    p.send(None)
missing = entries_called - entries
if missing:
    print('called but not found:', *map(hex, sorted(missing)[:20]))
protos = ''.join(f'void f_{e:x}(Ctx*);' + ('\n' if n % 8 == 7 else '') for n, e in enumerate(es)) + ''.join(f'void f_{e:x}_game(Ctx*);' for e in native)
save('layout.h', f'#define CODE_LO {B:#x}u\n#define CODE_HI {END:#x}u\n')
save('protos.h', '#include "cpu.h"\n' + protos)
save('native.h', '#include "protos.h"\n' + ''.join(f'#define {n}_game f_{e:x}_game\n#define {n}_at {e:#x}\n' for e, n in native.items()))
bodies = [written[e] for e in es]
total = sum(map(len, bodies))
files = [[]]
for b in bodies:
    files[-1].append(b)
    if sum(map(len, files[-1])) > max(total / NFILES, 200000):
        files.append([])
kept = {'layout.h', 'native.h', 'protos.h', 'tables.cpp'}
for k, f in enumerate(files):
    save(f'code{k:02}.cpp', '#include "protos.h"\n' + ''.join(f))
    kept.add(f'code{k:02}.cpp')
for old in out.iterdir():
    if old.suffix in ('.cpp', '.h') and old.name not in kept:
        old.unlink()
t = '#include "protos.h"\nextern const CodeEntry code_table[]={\n' + ''.join(f'{{{e:#x},f_{e:x}}},\n' for e in es) + '{0,0}};\n'
t += f'extern const int import_count={len(imports)};\nFn import_fn[{len(imports) + 1}];\nextern const ImportEntry import_table[]={{\n'
t += ''.join(f'{{{a:#x},"{n}"}},\n' for a, n in imports) + '{0,0}};\n'
t += 'extern const LinkEntry link_table[]={\n' + ''.join(f'{{{a:#x},{x:#x}}},\n' for a, x in link.items()) + '{0,0}};\n'
t += 'extern const ExportEntry export_table[]={\n' + ''.join(f'{{"{k}","{n}",{a:#x}}},\n' for (k, n), a in exports.items()) + '{0,0,0}};\n'
t += 'extern const Module modules[]={\n'
for lib, base in MODULES.items():
    o = libs[lib].OPTIONAL_HEADER
    t += f'{{"{lib}",{base:#x},{base + o.AddressOfEntryPoint if o.AddressOfEntryPoint else 0:#x},{o.SizeOfImage:#x}}},\n'.replace('\\', '\\\\')
save('tables.cpp', t + '{0,0,0,0}};\n')
print(f'{len(es)} functions ({len(soft)} of them guessed from addresses), {len(tables)} jump tables, {len(patched)} patched spots, {len(flagged)} that answer with a flag, {total >> 20} MB of C++')
if strange:
    print('instructions nobody has written yet:', *(f'{n} {k}' for k, n in strange.most_common()), sep='\n  ')
    for a in list(wrong.values())[:40]:
        print('   ', a)
if odd:
    print(len(odd), 'warnings', *odd[:20], sep='\n  ')

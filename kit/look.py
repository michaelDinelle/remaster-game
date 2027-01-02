"""What is this game? Reads a folder, an installer or a disc image without running or changing anything, and says what it is made of and which way to go.
Usage: look.py PATH [GAME.PY]   the second writes a first configuration for translate.py"""

import collections, math, pathlib, re, struct, sys

GIVEN = {  # libraries that are replaced, not translated: what they are for
    'ddraw': 'graphics: DirectDraw, and Direct3D up to 7', 'd3dim': 'graphics: Direct3D', 'd3dim700': 'graphics: Direct3D', 'd3drm': 'graphics: Direct3D Retained Mode', 'd3d8': 'graphics: Direct3D 8',
    'd3d9': 'graphics: Direct3D 9', 'd3d10': 'graphics: Direct3D 10', 'd3d10_1': 'graphics: Direct3D 10', 'd3d11': 'graphics: Direct3D 11', 'd3d12': 'graphics: Direct3D 12', 'dxgi': 'graphics: windows and screens of Direct3D 10 to 12',
    'vulkan-1': 'graphics: Vulkan', 'd3dcompiler_43': 'graphics: compiles shaders while it runs', 'd3dcompiler_47': 'graphics: compiles shaders while it runs', 'dxcompiler': 'graphics: compiles shaders while it runs', 'glide': 'graphics: 3dfx Glide 2', 'glide2x': 'graphics: 3dfx Glide 2', 'glide3x': 'graphics: 3dfx Glide 3', 'opengl32': 'graphics: OpenGL', 'rave': 'graphics: RAVE',
    'dsound': 'sound: DirectSound', 'mss32': 'sound: Miles', 'mss16': 'sound: Miles', 'wail32': 'sound: Miles', 'fmod': 'sound: FMOD', 'fmodex': 'sound: FMOD', 'openal32': 'sound: OpenAL', 'eax': 'sound: EAX',
    'winmm': 'sound, timers, joysticks: WinMM', 'msacm32': 'sound: codecs of Windows', 'audiere': 'sound: Audiere', 'bass': 'sound: BASS', 'a3d': 'sound: A3D', 'xaudio2_7': 'sound: XAudio 2', 'xaudio2_8': 'sound: XAudio 2', 'xaudio2_9': 'sound: XAudio 2', 'xaudio2_9redist': 'sound: XAudio 2', 'x3daudio1_7': 'sound: XAudio 2', 'fmod64': 'sound: FMOD', 'fmodstudio': 'sound: FMOD', 'aksoundengine': 'sound: Wwise', 'dmusic': 'music: DirectMusic',
    'smackw32': 'films: Smacker', 'binkw32': 'films: Bink', 'binkw64': 'films: Bink', 'bink2w32': 'films: Bink 2', 'bink2w64': 'films: Bink 2', 'mfplat': 'films: Media Foundation', 'mfreadwrite': 'films: Media Foundation', 'msvfw32': 'films: Video for Windows', 'avifil32': 'films: AVI', 'quartz': 'films: DirectShow', 'strmiids': 'films: DirectShow', 'qtmlclient': 'films: QuickTime',
    **dict.fromkeys(('ogg', 'vorbis', 'vorbisfile'), 'sound: Ogg Vorbis, whose source is open'), 'zlib1': 'zlib, whose source is open', 'zlib': 'zlib, whose source is open',
    'dinput': 'input: DirectInput', 'dinput8': 'input: DirectInput 8', **dict.fromkeys(('xinput1_3', 'xinput1_4', 'xinput9_1_0'), 'input: XInput'), **dict.fromkeys(('steam_api', 'steam_api64', 'galaxy', 'galaxy64', 'eossdk-win64-shipping'), 'the shop: achievements, friends, saves in the cloud'), 'ifc21': 'input: Immersion force feedback', 'dplayx': 'network: DirectPlay', 'wsock32': 'network: sockets', 'ws2_32': 'network: sockets',
}
WINDOWS = set('''kernel32 user32 gdi32 advapi32 shell32 ole32 oleaut32 comctl32 comdlg32 version winspool.drv imm32 ntdll msvcrt msvcrt20 msvcrt40 msvcrtd msvcirt msvcp50 msvcp60 msvcp70 msvcp71 msvcr70 msvcr71 msvcr80
msvcp80 msvcr90 mfc40 mfc42 mfc42u mfc71 atl crtdll dbghelp imagehlp psapi rpcrt4 wininet urlmon shlwapi lz32 mpr setupapi uuid hid secur32 shfolder ucrtbase
vcruntime140 vcruntime140_1 msvcp100 msvcr100 msvcp110 msvcr110 msvcp120 msvcr120 msvcp140 bcrypt crypt32 iphlpapi dwmapi shcore powrprof avrt winhttp'''.split()) | set(GIVEN)
ENGINES = [  # a file that gives it away, the engine, what exists
    (r'\.(unr|utx|uax|umx)$', 'Unreal Engine 1 or 2', 'translate the game\'s own libraries: hp1-remastered and hp2-remastered are the pattern'),
    (r'\.(upk|xxx)$', 'Unreal Engine 3', 'translate the program and replace its graphics, sound and input, as in hp1- to hp3-remastered; its scripts are UnrealScript still'),
    (r'(^|/)content/paks/|\.(utoc|ucas)$', 'Unreal Engine 4 or 5', 'one large program for x64: translate it and replace its graphics, sound and input'),
    (r'(^|/)pak\d\.pak$', 'Quake engine or a relative', 'its source is open (Quake, Quake II): build that, and translate only a closed game library'),
    (r'\.pk3$', 'Quake III engine', 'its source is open (ioquake3): build that, and translate only a closed game library'),
    (r'\.wad$', 'Doom engine or a relative', 'its source is open, and there are many ports'),
    (r'(^|/)(resource\.(map|00\d)|resmap\.\w+|sciv\.exe)$', 'Sierra SCI', 'ScummVM plays it'), (r'(^|/)(logdir|picdir|viewdir)$', 'Sierra AGI', 'ScummVM plays it'),
    (r'\.(lfl|la0|la1|sm0|000)$', 'LucasArts SCUMM, perhaps', 'ScummVM may play it'), (r'(^|/)(conquer|redalert|tibsun|local)\.mix$|\.mix$', 'Westwood', 'several are open source now, others have OpenRA'),
    (r'\.(vpk|vmt)$', 'Source', 'engine and game are separate libraries: translate them and replace its graphics, sound and input'), (r'\.(grp)$', 'Build engine', 'its source is open (EDuke32 and relatives)'), (r'\.(gob|lab)$', 'LucasArts Jedi engine or a relative', 'look for an open engine first'),
    (r'\.(mpq)$', 'Blizzard', 'look for an open engine first (DevilutionX plays Diablo)'), (r'\.(esm|bsa)$', 'Bethesda', 'OpenMW plays Morrowind'), (r'\.(bif|key)$', 'BioWare Infinity or Aurora', 'GemRB, xoreos'),
    (r'\.(dxr|dcr|cxt|x32)$', 'Macromedia Director', 'ScummVM plays a number of them; otherwise the scripts inside are what matters'), (r'\.(ags)$|(^|/)acsetup\.cfg$', 'Adventure Game Studio', 'its source is open, ScummVM plays it too'),
    (r'(^|/)dos4gw\.exe$|\.(exp|le|lx)$', 'a DOS extender', 'the same instructions as in Windows: give the kit a loader, and play the screen and the sound card (references/unknown.md)'),
    (r'\.(rws|dff|txd|rx3|rp3)$', 'RenderWare', 'statically linked, so it gets translated with the game'), (r'\.(cs|dso|mis|dif|dts|vol|zbd)$', 'Dynamix Darkstar or Torque, perhaps', 'translate: kq8-remastered is the pattern'),
    (r'(^|/)global-metadata\.dat$', 'Unity, its scripts made into machine code (IL2CPP)', 'Cpp2IL gives the names of everything in GameAssembly; translate that, or read it and go on from the scripts'),
    (r'(^|/)(unityplayer\.dll|globalgamemanagers)$', 'Unity', 'rules in .NET (read them with ILSpy), unless the line above shows too; the same version of its player exists for other systems'),
    (r'\.(swf|dir)$', 'Flash or Director', 'Ruffle plays Flash'), (r'(^|/)data\.win$', 'GameMaker', 'rules in bytecode that runs on other systems; UndertaleModTool reads it'),
    (r'\.pck$', 'Godot (or a package of sounds by Wwise)', 'its source is open: build the same version for the new system; gdsdecomp reads the scripts'), (r'\.xnb$', 'XNA or MonoGame', 'rules in .NET; FNA is the open player'), (r'\.(rpa|rpyc)$', 'Ren\'Py', 'its source is open, and it runs everywhere'),
    (r'\.(rgssad|rgss2a|rgss3a)$', 'RPG Maker XP, VX or Ace', 'mkxp-z plays it'), (r'(^|/)rpg_rt\.ldb$', 'RPG Maker 2000 or 2003', 'EasyRPG plays it'), (r'(^|/)(rpg_core\.js|rmmz_core\.js|app\.asar|package\.nw)$', 'a game of web pages', 'its rules are JavaScript: any web view runs them'),
    (r'\.(jar|class)$', 'Java', 'it runs as it is'), (r'(^|/)(default\.xex|default\.xbe|eboot\.(bin|elf)|s[lc][uep][sm]_\d+\.\d+|main\.dol)$', 'a console game', 'translate it from its own processor (references/unknown.md)'),
]
PACKERS = {b'UPX0': 'UPX (upx -d undoes it)', b'.aspack': 'ASPack', b'.petite': 'Petite', b'PEC2': 'PECompact', b'.neolit': 'NeoLite', b'.shrink': 'Shrinker', b'.MPRESS1': 'MPRESS'}
LOCKS = {b'BoG_ *90.0&!!  Yy>': 'SafeDisc', b'.cms_t\0': 'SecuROM', b'.cms_d\0': 'SecuROM', b'.sforce': 'StarForce', b'.securom': 'SecuROM', b'stxt774': 'SafeDisc', b'stxt371': 'SafeDisc', b'LASERLOK': 'LaserLock', b'.SMTSTUB': 'SteamStub', b'.bind\0': 'SteamStub', b'.vmp0': 'VMProtect', b'.vmp1': 'VMProtect', b'.themida': 'Themida'}
SETUP = {b'Inno Setup': 'Inno Setup (innoextract)', b'Nullsoft': 'NSIS (7z)', b'InstallShield': 'InstallShield (unshield, 7z)', b'WiseMain': 'Wise (7z)', b'PackageForTheWeb': 'InstallShield (7z)'}
MEDIA = [  # first bytes
    (b'SMK2', 'films: Smacker'), (b'SMK4', 'films: Smacker'), (b'BIK', 'films: Bink'), (b'KB2', 'films: Bink 2'), (b'\0\0\1\xba', 'films: MPEG'), (b'\x30\x26\xb2\x75', 'films or sound: Windows Media'), (b'\x84\x10\xff\xff', 'films: id RoQ'),
    (b'OggS', 'sound: Ogg'), (b'MThd', 'music: MIDI'), (b'FORM', 'IFF (AIFF, LBM, XMIDI)'), (b'ID3', 'sound: MP3'), (b'Extended Module', 'music: tracker'), (b'IMPM', 'music: tracker'), (b'DDS ', 'pictures: DDS'), (b'BM', 'pictures: BMP'),
    (b'\x89PNG', 'pictures: PNG'), (b'GIF8', 'pictures: GIF'), (b'\xff\xd8\xff', 'pictures: JPEG'), (b'PACK', 'archive: Quake pack'), (b'PK\3\4', 'archive: ZIP'), (b'ISc(', 'archive: InstallShield cabinet'), (b'MSCF', 'archive: cabinet'), (b'SZDD', 'compressed by Microsoft (expand)'),
]
OTHERS = {  # programs of other systems, by their first bytes
    b'\x7fELF': 'Linux, or a console', b'XBEH': 'Xbox', b'XEX2': 'Xbox 360', b'NSO0': 'Switch', b'\xca\xfe\xba\xbe': 'Mac, for several processors', b'\xcf\xfa\xed\xfe': 'Mac, iPhone', b'\xce\xfa\xed\xfe': 'Mac, iPhone', b'\xfe\xed\xfa\xce': 'Mac',
}
CPUS = {3: 'x86', 8: 'MIPS', 20: 'PowerPC', 21: 'PowerPC', 40: 'ARM', 42: 'SH4', 62: 'x64', 183: 'ARM64', 7: 'x86', 0x1000007: 'x64', 12: 'ARM', 0x100000C: 'ARM64', 18: 'PowerPC'}  # as ELF and Mach-O number them
CODECS = {1: 'plain', 2: 'Microsoft ADPCM', 0x11: 'IMA ADPCM', 0x55: 'MP3', 0x50: 'MPEG', 6: 'A-law', 7: 'mu-law', 0x31: 'GSM', 0x69: 'Xbox ADPCM'}


def entropy(b):
    return -sum(n / len(b) * math.log2(n / len(b)) for n in collections.Counter(b).values()) if b else 0


def other(path, d):
    """The same of a program for another system."""
    big = d[0] in (0xCA, 0xFE) or d[:4] == b'\x7fELF' and d[5] == 2
    u = lambda f, at: struct.unpack_from('><'[not big] + f, d, at)[0]
    if d[:4] == b'\xca\xfe\xba\xbe':
        if u('I', 4) > 20:
            return None  # a class of Java begins with the same bytes
        cpus = [u('I', 8 + 20 * k) for k in range(u('I', 4))]
    else:
        cpus = [u('H', 18)] if d[:4] == b'\x7fELF' else [u('I', 4)] if d[0] in (0xCF, 0xCE, 0xFE) else []
    names = [CPUS.get(c, hex(c)) for c in cpus] or [{b'XBEH': 'x86', b'XEX2': 'PowerPC', b'NSO0': 'ARM64'}[d[:4]]]
    wide = d[4] == 2 if d[:4] == b'\x7fELF' else d[0] in (0xCF, 0xCA) and cpus[0] >> 24 == 1 or d[:4] == b'NSO0'
    return {'path': path, 'size': path.stat().st_size, 'imports': {}, 'notes': [], 'bits': 64 if wide else 32, 'kind': OTHERS[d[:4]], 'cpu': ' and '.join(names), 'dll': False}


def program(path):
    """A dictionary of what a program or library says about itself, or None."""
    with open(path, 'rb') as f:
        d = f.read(1 << 26)  # of an installer with a whole game behind it, the beginning is enough
    if len(d) < 64:
        return None
    if d[:4] in OTHERS:
        return other(path, d)
    if d[:2] != b'MZ':
        return None
    at = struct.unpack_from('<I', d, 0x3C)[0]
    kind = d[at : at + 2] if at + 4 <= len(d) else b''
    r = {'path': path, 'size': path.stat().st_size, 'imports': {}, 'notes': [], 'bits': 32 if kind in (b'LE', b'LX') else 16, 'kind': {b'NE': 'Windows before 95', b'LE': 'DOS with an extender, or a driver', b'LX': 'DOS with an extender, or OS/2', b'PE': 'Windows'}.get(kind, 'DOS')}
    if kind != b'PE':
        r['notes'] += ['uses an extender: ' + x.decode() for x in (b'DOS/4G', b'PMODE', b'CauseWay', b'DOS/32') if x in d]
        return r
    cpu, count, stamp, _, _, opt, flags = struct.unpack_from('<HHIIIHH', d, at + 4)
    o = at + 24
    wide = struct.unpack_from('<H', d, o)[0] == 0x20B
    r |= {'bits': 64 if wide else 32, 'cpu': {0x14C: 'x86', 0x8664: 'x64', 0xAA64: 'ARM64', 0x1F0: 'PowerPC', 0x1F2: 'PowerPC (Xbox 360)', 0x1A6: 'SH4'}.get(cpu, hex(cpu)), 'stamp': stamp, 'dll': bool(flags & 0x2000)}
    r['linker'], r['entry'] = f'{d[o + 2]}.{d[o + 3]}', struct.unpack_from('<I', d, o + 16)[0]
    r['base'] = struct.unpack_from('<Q' if wide else '<I', d, o + (24 if wide else 28))[0]
    dirs = o + (112 if wide else 96)
    directory = lambda k: struct.unpack_from('<II', d, dirs + 8 * k) if struct.unpack_from('<I', d, dirs - 4)[0] > k else (0, 0)
    sections = [struct.unpack_from('<8sIIIIIIHHI', d, o + opt + 40 * k) for k in range(count)]
    r['sections'] = [(s[0].rstrip(b'\0').decode('latin1'), s[1], s[3], bool(s[9] & 0x20000020)) for s in sections]

    def off(rva):
        for s in sections:
            if s[2] <= rva < s[2] + max(s[1], s[3]):
                return s[4] + rva - s[2] if rva - s[2] < s[3] else None
        return rva if rva < 0x400 else None

    def text(rva):
        k = off(rva)
        return d[k : d.index(b'\0', k)].decode('latin1') if k is not None and b'\0' in d[k : k + 4096] else '?'

    for which, size, name_at, table_at in ((1, 20, 12, 0), (13, 32, 4, 16)):
        k = off(directory(which)[0]) if directory(which)[0] else None
        while k is not None and k + size <= len(d) and struct.unpack_from('<I', d, k + name_at)[0]:
            name = text(struct.unpack_from('<I', d, k + name_at)[0]).lower()
            t = struct.unpack_from('<I', d, k + table_at)[0] or struct.unpack_from('<I', d, k + 16)[0]
            names, step, top = [], 8 if wide else 4, 63 if wide else 31
            p = off(t)
            while p is not None and p + step <= len(d) and len(names) < 5000 and (v := struct.unpack_from('<Q' if wide else '<I', d, p)[0]):
                names.append(f'#{v & 0xFFFF}' if v >> top else text(v + 2))
                p += step
            r['imports'][name.removesuffix('.dll')] = names
            k += size
    r['moves'], r['net'] = bool(directory(5)[1]), bool(directory(14)[1])
    for s in sections:
        body = d[s[4] : s[4] + s[3]]
        if s[9] & 0x20 and len(body) > 4096 and entropy(body[:200000]) > 7.4:
            r['notes'].append(f'{s[0].rstrip(chr(0).encode()).decode("latin1")} looks packed or encrypted')
    table = d[o + opt : o + opt + 40 * count]
    r['notes'] += ['packed with ' + x for k, x in PACKERS.items() if k in table]
    r['lock'] = next((x for k, x in LOCKS.items() if k in (table if k[:1] in b'.s' else d)), None)
    r['notes'] += ['an installer: ' + x for k, x in SETUP.items() if k in d][:1]
    r['named'] = {x.decode().lower() for x in re.findall(rb'([\w-]{2,20})\.dll\0', d, re.I)}
    r['self'] = bool(any(s[9] & 0x80000020 == 0x80000020 for s in sections))
    if b'GCC: ' in d or b'mingw' in d.lower():
        r['by'] = 'GCC'
    elif b'Borland' in d:
        r['by'] = 'Borland'
    elif b'WATCOM' in d:
        r['by'] = 'Watcom'
    else:
        r['by'] = {'2': 'Delphi, or Visual C++ 2', '3': 'Visual C++ 4', '4': 'Visual C++ 4', '5': 'Visual C++ 5', '6': 'Visual C++ 6', '7': 'Visual C++ 2002 or 2003', '8': 'Visual C++ 2005', '9': 'Visual C++ 2008', '10': 'Visual C++ 2010', '11': 'Visual C++ 2012', '12': 'Visual C++ 2013', '14': 'Visual C++ 2015 or later'}.get(r['linker'].split('.')[0], 'an unknown compiler')
    r['by'] += ', linker ' + r['linker']
    return r


def image(path):
    """Is it a disc? Its name, or None."""
    with open(path, 'rb') as f:
        for at in (0x8001, 0x9311, 0x9319):  # plain, raw in two modes
            f.seek(at)
            if f.read(5) == b'CD001':
                f.seek(at + 39)
                return f.read(32).decode('latin1').strip() or 'without a name'


def main(where, config):
    where = pathlib.Path(where)
    if not where.exists():
        sys.exit(f'{where} does not exist')
    files = [where] if where.is_file() else sorted(f for f in where.rglob('*') if f.is_file())
    size = sum(f.stat().st_size for f in files)
    print(f'{len(files)} files, {size / 1e6:,.0f} MB')
    for f in files:
        if f.stat().st_size > 1 << 20 and (name := image(f)):
            print(f'  {f.name}: a disc, {name!r}. Mount it read-only or unpack it with 7z or bsdtar, and look again')
    names = [str(f.relative_to(where) if f != where else f.name).replace('\\', '/').lower() for f in files]
    media, bulk, maybe = collections.Counter(), collections.Counter(), []
    for f in files:
        bulk[f.suffix.lower() or '(none)'] += f.stat().st_size
        with open(f, 'rb') as h:
            b = h.read(256)
        if b[:2] == b'MZ' or b[:4] in OTHERS:
            maybe.append(f)
        kind = next((k for s, k in MEDIA if b.startswith(s)), None)
        if b[:4] == b'RIFF' and b[8:12] == b'WAVE' and (k := b.find(b'fmt ')) > 0 and k + 10 <= len(b):
            tag = struct.unpack_from('<H', b, k + 8)[0]
            kind = 'sound: WAV, ' + CODECS.get(tag, f'codec {tag:#x}')
        elif b[:4] == b'RIFF' and b[8:12] == b'AVI ':
            kind = 'films: AVI, ' + (b[112:116].decode('latin1') if b[108:112] == b'vids' else '?')
        if kind:
            media[kind] += 1
    print('  most of it:', ', '.join(f'{k} {n / 1e6:,.0f} MB' for k, n in bulk.most_common(8)))
    if media:
        print('  known by their first bytes:', ', '.join(f'{k} ({n})' for k, n in media.most_common()))
    found = [(e, way, sum(bool(re.search(p, n)) for n in names)) for p, e, way in ENGINES]
    for e, way, n in sorted((x for x in found if x[2]), key=lambda x: -x[2]):
        print(f'  {n} files as in {e}: {way}')
    programs = [p for f in maybe if (p := program(f))]
    mine = {p['path'].stem.lower(): p for p in programs}
    for p in sorted(programs, key=lambda p: -p['size']):
        what = f"{p['kind']}, {p['bits']}-bit" + (f", {p['cpu']}" if 'cpu' in p else '') + (f", {p['by']}" if 'by' in p else '')
        print(f"\n{p['path'].name} ({p['size'] / 1e6:.1f} MB): {what}" + ('' if p.get('moves', True) else ', no list of its addresses'))
        for n in p['notes']:
            print('  !', n)
        if p.get('net'):
            print('  ! .NET: read it with a decompiler for .NET; only native parts need translation')
        if p.get('self'):
            print('  ! its code may be written to: it may change itself while it runs')
        if p.get('lock'):
            print(f"  ! {p['lock']}: the program lies encrypted behind copy protection. Leave the lock alone: use an edition sold without it, the publisher's own patch, or a road that does not need this program")
        if plain := [k for k in p['imports'] if (k in WINDOWS or k.startswith('api-ms-win')) and k not in GIVEN]:
            print('  Windows:', ', '.join(f"{k} {len(p['imports'][k])}" for k in plain))
        if own := [k for k in p['imports'] if k in mine and k not in WINDOWS]:
            print('  its own libraries:', ', '.join(f"{k} {len(p['imports'][k])}" for k in own))
        for k, v in p['imports'].items():
            if k in GIVEN or k not in mine and k not in WINDOWS and not k.startswith('api-ms-win'):
                print(f"  {k}: {len(v)} functions ({GIVEN.get(k, 'not here, and unknown')})")
        if named := sorted((k for k in p.get('named', ()) if (k in GIVEN or k in mine) and k not in p['imports'] and k != p['path'].stem.lower())):
            print('  loads while it runs, perhaps:', ', '.join(f"{k} ({GIVEN.get(k, 'its own library')})" for k in named))
    if not config:
        return
    mains = [p for p in programs if p['kind'] == 'Windows' and not p['dll'] and not p['lock'] and not re.search('setup|unins|install|config|launch|crash|update|dxsetup', p['path'].stem, re.I) and not any(n.startswith('an installer') for n in p['notes'])]
    if not mains:  # the launcher is missing or locked: the game may still lie in its libraries
        mains = [p for k, p in mine.items() if p['kind'] == 'Windows' and p['dll'] and not p['lock'] and k not in WINDOWS]
    if not mains:
        sys.exit('\nno configuration yet: translate.py does not read these programs so far. How to go on: "Choose the road" and "Widen the kit" in references/unknown.md')
    first = max(mains, key=lambda p: p['size'])
    todo, take = mains if first['dll'] else [first], []
    while todo:  # it, and its own libraries
        p, *todo = todo
        if p not in take:
            take.append(p)
            todo += [mine[k] for k in p['imports'] if k in mine and k not in WINDOWS]
    text = set().union(*(p['named'] for p in take))
    later = [p['path'].name for k, p in mine.items() if p not in take and p.get('dll') and p['bits'] == first['bits'] and k not in WINDOWS and k in text]
    root = where if where.is_dir() else where.parent
    lines = ''.join(f"    {str(p['path'].relative_to(root))!r}: None,\n" for p in take)
    pathlib.Path(config).write_text(f'PROGRAMS = {{  # what gets translated, and where it lies in memory (None: where it wants)\n{lines}}}\n' + (f'# named in there, so perhaps loaded while it runs: {", ".join(later)}\n' if later else ''))
    print(f'\nwrote {config}: {", ".join(p["path"].name for p in take)}' + (f'. Perhaps also, loaded while it runs: {", ".join(later)}' if later else ''))
    if first['cpu'] != 'x86':
        print(f"translate.py reads x86 so far. Teach it {first['cpu']} first: 'Widen the kit' in references/unknown.md")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)

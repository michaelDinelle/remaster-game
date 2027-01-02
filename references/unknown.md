# A game nobody has done yet

What to do in the first hour with a game you know nothing about, from any year and any system. The tools lie in [kit](../kit): they belong to no game.

Contents: look · choose the road · translate · start it · prove it · widen the kit · what the next game will bring

## 1 · Look (two minutes)

```
python3 kit/look.py FOLDER game.py
```

It reads and changes nothing, runs nothing, and says: which programs there are, for which system and processor, which compiler, what graphics, sound and films they ask for (also what they load only while running), which engine the files remind it of, whether something is packed or locked. It opens no disc images and installers, but recognises them: unpack those into an empty folder first, and look again. The second argument gets a first configuration for the translator.

Then look at the biggest files yourself, and at the words in the program (`strings`): a console, debug messages and script names tell more about an engine than anything else.

## 2 · Choose the road

Every game has a road, because every game is one of two things, or both: **rules in machine code**, which can be translated, and **rules in scripts or bytecode**, which need a player. Take the first line that fits; the higher ones are less work.

| What it is | The road |
|---|---|
| An open engine or a source port plays it | Use that, and put all work into [feel.md](feel.md) |
| Its source was released | Port it. Translate only a closed library beside it |
| The same engine as one of the finished games | Clone that repository, and change what belongs to the game |
| Rules in scripts or bytecode: Unity with .NET, XNA, Godot, GameMaker, RPG Maker, Ren'Py, Java, Flash, Director, web pages | Take a player of today: an open one (FNA, mkxp-z, EasyRPG, Ruffle, ScummVM), or the same version of the engine for the new system. What was made for one system has to be made for the other: a Unity game for Windows brings shaders for Direct3D alone, and on an iPad .NET has to be compiled beforehand. Read the rules with ILSpy, UndertaleModTool or gdsdecomp. Translate the native libraries beside them |
| Unity with IL2CPP | Machine code with the names of everything beside it (`global-metadata.dat`). Cpp2IL joins the two; then go either way: translate it, or work from what it shows |
| Machine code for Windows: one program, or one with libraries, of any age | **The kit**, below; for 64 bits teach it those first ("Widen the kit"). Big engines (Unreal 3 to 5, Source, a studio's own) as well: translate the program, and replace its graphics, sound and input |
| Machine code for DOS, a Mac, Linux, a console, a phone | The same method with another loader and another set of things to provide: "Widen the kit". For some there is a translator to take: N64Recomp, XenonRecomp with XenosRecomp for the shaders (Xbox 360), PS2Recomp |
| Part of it is locked | Leave the lock alone and look at what is open: often only a small launcher is locked, and the game lies in libraries, scripts and data. "Locks" in [native.md](native.md) |

Several editions of one game? Look at each: a version for Linux or an old Mac, for a console or a phone may have names in it, sharper pictures, or simpler graphics than the one for Windows.

If a piece is missing for the road you need, the road is not closed: that piece is the first work. Say in two lines what you found, which road you take and what you will have to build. Then go.

## 3 · Translate (minutes)

```
python3 -m venv venv && venv/bin/pip install capstone==5.0.9 pefile==2024.8.26
venv/bin/python kit/translate.py game.py FOLDER translated
```

- It takes .exe and .dll together, moves those that collide, and turns calls between them into plain calls.
- It finds functions from the entry, exports, calls, tables and every address in the data. A program without a list of its addresses (most .exe of the time) works too: it then reads what the compiler left about exceptions, and guesses with care. On King's Quest, with the list hidden, it found every one of the 12,165 functions we knew.
- **Read what it prints.** "Instructions nobody has written yet" are usually data taken for code. If real code is among them, write them, and add them to `tests/torture.py`.
- If the running program asks for a function nobody had found, it stops, writes the address into `found.txt`, and you translate again. This happens a few times with a program without a list.
- Today it reads 32-bit x86 programs for Windows. Any other begins with "Widen the kit", below. What is still to be written, when a game needs it: 64 bits, `__try` blocks that really catch something, and code made while the game runs. Each stops with a message that says where. (3DNow! needs nothing: programs ask for it first, and the answer is no.)

## 4 · Start it (the first hour)

Copy `kit/runtime` into the project. `main.cpp` needs no more than this:

```cpp
#include "rt.h"
int main(int, char **v) {
    project = v[1];                                  // where game.py lies
    start(v[2], [] { windows_basics(); /* yours */ }); // a COPY of the game's folder: it writes there
    guest_call(modules[0].entry, {});
}
```

Compile with `clang++ -std=c++20 -O2 -fwrapv -fno-strict-aliasing -ffp-contract=off`. At the start it lists every function that is asked for and not written yet: **that list is the work ahead**, and by its libraries you see what kind of work. Files, memory, threads, time and the C library are there already. Treated as an unknown, King's Quest came as far as asking for its window without one line of its own; a small program by somebody else, from another compiler and with its C library inside, ran to its end.

| File | What it is |
|---|---|
| `cpu.h` | The processor: registers, memory, the FPU |
| `rt.h` | How to write a function for the game: `STD("GetTickCount", ()->u32 { return ticks(); });`, `CDECL`, methods, COM objects |
| `base.cpp` | Loads the programs, memory, threads that take turns, the report after a crash. `TRACE=1` logs every call |
| `windows.cpp` | What nearly all programs ask for first |
| `throw.cpp` | C++ exceptions and type information, as Visual C++ has them |

Then the window, which every game wants differently. Take it from the closest relative:

| It asks for | Start from |
|---|---|
| A window, messages, keys, mouse (`user32`) | `src/runtime/user.cpp` in kq8-remastered |
| Glide | `src/runtime/glide.cpp` there |
| DirectSound | `src/runtime/sound.cpp` there: a complete example of a COM object |
| OpenAL, or an engine that has its own driver libraries | `src/` in hp2-remastered: replace the driver, keep the engine |
| Direct3D 8, DirectInput 8 | `src/d3d8.cpp` and `src/dinput.cpp` in hp3-remastered |
| DirectDraw, Direct3D 9 | You write the first one. They are COM objects: `com_object({STDCALL(...), ...})` in the order of the methods in the header, each stopping with its name until it is asked for. Start with what the first picture needs; Direct3D 9 is `d3d8.cpp` with shaders of the game's own |
| Direct3D 10, 11, 12, Vulkan | The same kind of objects, but the game brings finished shaders. See "Newer graphics" in [native.md](native.md) |
| XAudio 2, FMOD, Wwise | Voices that play pieces of memory: `sound.cpp` with another face. Replace the library where it is one |
| A shop's library (Steam, GOG, Epic) | Its few functions: no friends, achievements kept in a file, saves in the player's folder. The player's own copy has to be a real one; "Locks" in [native.md](native.md) |
| Smacker, Bink, Miles | Replace the library: its exported names are few. Films go through ffmpeg once |

The rule for all of it: write a function when the game first stops at it, never before.

## 5 · Believe it only when it is proven

```
python3 kit/tests/torture.py WORKFOLDER venv/bin/python
```

One minute. It compiles more than five hundred small cases and some ordinary code for Windows, translates them, and compares 360,000 answers with those of a real x86 program (Rosetta runs it, so this needs a Mac, and zig). Run it after every change to the translator. The first time, it found mistakes in translators that had already carried three finished games: flags after a rotation, and one instruction that quietly did nothing, in two places of King's Quest.

With a new game, add the instructions it brings. A difference you cannot explain is not noise.

## 6 · Widen the kit

The kit grew out of the games it was fed, so what it can do today says which games came first, and nothing about which can come next. Each thing it lacks is one of these:

| Missing | What it takes |
|---|---|
| **A loader** | Where the pieces of the file go, what it imports, which numbers are addresses. A page of code for each format: PE, ELF, Mach-O, LE and LX (DOS extenders), NE, XEX, the formats of other consoles |
| **A processor** | `capstone` already reads x86 in 16, 32 and 64 bits, ARM, MIPS, PowerPC, SH, 68000, 6502 and RISC-V. Write what each instruction does, and **before you trust it** let a real processor or a proven emulator check it, as `tests/torture.py` does |
| **The world around it** | What the system provided. For Windows these are functions. Where a game spoke to the hardware by itself (DOS, consoles), they are places in memory and ports: a screen at an address, a timer, a sound chip. Play those |

**64 bits (x64)** is what most games of the last ten years are. In good part it is kinder than what the kit reads now:

- The program lists its own functions: `.pdata` says where each begins and ends. Missing are those that touch no stack and call nobody, and some entries are only a part of a function. In our test the list covered 97 % of the code. There is one way to call a function instead of five. Nearly every program also lists the places that hold an address; the tables of a `switch` are not among them, as they hold distances of 32 bits.
- Numbers are in SSE and AVX registers, which every processor of today has an answer to. The old 80-bit stack is gone.
- It lies far above 4 GB, so its pointers are real pointers. No more `base + address`, and a function of yours takes the game's structures directly. Write their fields with sizes, though: `long` has 4 bytes and `wchar_t` 2 on Windows, 8 and 4 on a Mac. The address it wants is often taken there: move it, as its list of addresses allows.
- To write: sixteen registers of 64 bits, where a write to the lower 32 clears the rest; addresses relative to the instruction; AVX; exceptions by tables (`.xdata`, to which `.pdata` points; newer compilers pack them tighter, as `__CxxFrameHandler4`).
- **Let its threads run side by side.** The kit gives turns to one thread at a time, right for a game of 2002. A newer engine spreads each picture over all cores, and turns would strangle it. x86 promises an order between threads that ARM does not: read shared memory with acquire and write it with release; make every `lock` instruction, and every `xchg` with memory, a real atomic one and a full barrier, like `mfence` (the kit leaves all of these out today). What a function keeps on its stack and shows to nobody needs none of it. Test this on the ARM processor itself, with many threads: Rosetta keeps the order of x86 and would never show the fault.
- It is big: fifty megabytes of code are common. Split it into many files, compile on all cores, keep what did not change, and measure early how long the first build takes.

**Code made while it runs**: on an iPad nobody may do that, so find out who makes it. Nearly always it is a known engine with a slower, plain way beside the quick one (LuaJIT has an interpreter, .NET can be compiled beforehand).

Build the piece as small as the game at hand needs it, prove it, and put it here if a second game could want it.

## What the next game will bring

Nobody knows, which is why it is worth doing. Write down what was missing. Write it as a way ("for X, do Y; not tried yet"), never as a border.

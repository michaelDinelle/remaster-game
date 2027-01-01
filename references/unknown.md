# A game nobody has done yet

What to do in the first hour with a game you know nothing about. The tools lie in [kit](../kit): they belong to no game.

## 1 · Look (two minutes)

```
python3 kit/look.py FOLDER game.py
```

It reads and changes nothing, runs nothing, and says: which programs there are, 16 or 32 bits, which compiler, what graphics, sound and films they ask for (also what they load only while running), which engine the files remind it of, whether something is packed or locked. It opens no disc images and installers, but recognises them: unpack those into an empty folder first, and look again. The second argument gets a first configuration for the translator.

Then look at the biggest files yourself, and at the words in the program (`strings`): a console, debug messages and script names tell more about an engine than anything else.

## 2 · Choose the road

Take the first line that fits. An open engine that is good beats everything else: less work, and it is right already.

| What it is | The road |
|---|---|
| ScummVM, a source port or an open engine plays it | Use that, and put all work into [feel.md](feel.md) |
| Its source was released | Port it. Translate only a closed library beside it |
| 32-bit Windows, one program or a program with libraries | **The kit**, below |
| The same engine as one of the finished games | Clone that repository instead, and change what belongs to the game |
| .NET, Java, Director, Flash, Unity, GameMaker | Nothing to translate: its scripts need a player, and most have an open one |
| DOS with an extender (LE, LX) | The instructions are the same, the rest is not: it writes to the screen's memory and to ports by itself. Say so, and offer DOSBox first. The translator needs a loader for that format, and somebody has to play the hardware |
| 16-bit Windows or DOS | Not with this kit. DOSBox, or an open engine |
| A console game (MIPS, PowerPC, SH4, ARM) | Another translator: N64Recomp, XenonRecomp and their relatives |
| The program itself is locked by copy protection | Stop and talk to the person: an edition without it, or the publisher's own patch. Do not break it open |

Say in two lines what you found and which road you take. Then go.

## 3 · Translate (minutes)

```
python3 -m venv venv && venv/bin/pip install capstone==5.0.9 pefile==2024.8.26
venv/bin/python kit/translate.py game.py FOLDER translated
```

- It takes .exe and .dll together, moves those that collide, and turns calls between them into plain calls.
- It finds functions from the entry, exports, calls, tables and every address in the data. A program without a list of its addresses (most .exe of the time) works too: it then reads what the compiler left about exceptions, and guesses with care. On King's Quest, with the list hidden, it found every one of the 12,165 functions we knew.
- **Read what it prints.** "Instructions nobody has written yet" are usually data taken for code. If real code is among them, write them, and add them to `tests/torture.py`.
- If the running program asks for a function nobody had found, it stops, writes the address into `found.txt`, and you translate again. This happens a few times with a program without a list.
- Left out on purpose: 3DNow! (programs ask for it first, and the answer is no), `__try` blocks that really catch something, and programs that write new code while they run. Each stops with a message that says where.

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
| DirectDraw, other Direct3D | Not done yet. They are COM objects: `com_object({STDCALL(...), ...})` in the order of the methods in the header of that time, each stopping with its name until it is asked for. Start with what the first picture needs |
| Smacker, Bink, Miles | Replace the library: its exported names are few. Films go through ffmpeg once |

The rule for all of it: write a function when the game first stops at it, never before.

## 5 · Believe it only when it is proven

```
python3 kit/tests/torture.py WORKFOLDER venv/bin/python
```

One minute. It compiles more than five hundred small cases and some ordinary code for Windows, translates them, and compares 360,000 answers with those of a real x86 program (Rosetta runs it, so this needs a Mac, and zig). Run it after every change to the translator. The first time, it found mistakes in translators that had already carried three finished games: flags after a rotation, and one instruction that quietly did nothing, in two places of King's Quest.

With a new game, add the instructions it brings. A difference you cannot explain is not noise.

## What the next game will bring

Nobody knows, which is why it is worth doing. Write down what was missing here, and put it into the kit if a second game could want it.

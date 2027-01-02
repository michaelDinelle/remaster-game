# From a finished program to a native one

Contents: how it works · the translator · several libraries and C++ · locks · known engines · the world around it · graphics · newer graphics · music that repeats itself · the window · hunting a flicker · economies · sound and films · memory · size · speed · other devices · traps

All of this was learned on four Windows games of 1998 to 2004. The methods belong to every game; the numbers and file names belong to those. For another processor or system see "Widen the kit" in [unknown.md](unknown.md).

## How it works

Static recompilation: read the program's machine code once, write the same steps as C++, and compile that for any processor. The game's logic stays exact, bug for bug. Around it you write what its system used to provide, and only the parts this game calls.

It beats an emulator in speed and in what you can change, and beats a decompilation in time: hours instead of years. In exchange the translated code is unreadable, belongs to the game's owner, and must be made anew on each player's computer.

## The translator (`kit/translate.py`)

It belongs to no game; the first three games have older ones of their own (`tools/recomp.py`). How to use it: [unknown.md](unknown.md).

- Disassemble with capstone, read the file with pefile. Follow calls and jumps from the entry point, then from every pointer in the data that lands in code. Without a list of addresses in the file, read what the compiler left about exceptions: that is where the last three hundred functions were.
- One C++ function for each original one, with the registers in a structure and the flags computed only where something reads them. Work out which flags and registers are alive: it is worth a factor of several in speed.
- Jump tables, functions that change the stack, exceptions, and the 80-bit floating point stack need care. Keep x87 results in `double`; compile with `-fwrapv -fno-strict-aliasing -ffp-contract=off`. That fits Visual C++, which set the FPU to 53 bits; DOS programs often calculated with all 80, so compare a long run of theirs with the original.
- Calls through pointers go through a table from address to function, and an unknown address stops the program with a message that says where from.
- Replacements and hooks are lists beside the configuration: "this function is mine", "run this before that instruction". Keep them few and say why for each.
- **Ask a real processor.** Three finished games ran on a translator with wrong instructions, because nothing ever looked wrong enough. `kit/tests/torture.py` asks Rosetta, and takes a minute. The worst was not a hard instruction: the disassembler reports the 1 in `rcl [x], 1` with no size, and it became a 0.
- Write several files of similar size, so that they compile side by side.
- **Registers belong into variables.** A compiler can hardly improve code that keeps every number in a structure in memory. The translator now holds the x87 stack in variables for each straight run of instructions, the SSE registers for a whole function, and writes short functions into their callers. Prisoner of Azkaban went from 155 to 211 pictures a second in the same spot, and every one of 363,927 answers stayed the same.

Memory: for a 32-bit game, reserve its 4 GB in one piece at a fixed address, so that every access is `base + address`. Leave the first 64 KB unreadable: null pointers then stop where they happen. Choose the address per system (`kit/runtime/cpu.h`): Windows hands out low addresses at random, iPads give an app less room.

## Several libraries, and C++

Engines often come as a small .exe and big .dlls. Good news: libraries export their functions *by name*, with the argument types in it. The example here is [Chamber of Secrets](https://github.com/michaelDinelle/hp2-remastered): its `tools/recomp.py`, `tools/uc.py` (reads the scripts) and `src/script.h` (reaches them).

- Translate all of them in one go into one address space; move those whose addresses collide (their relocation table says what to change). Calls between them become plain calls.
- Replace a function by its name, not its address: a text file with "library, their name, ours". Skip whole drivers that way (Direct3D, OpenAL) while keeping the object and settings they register.
- Many engines keep the rules in scripts (UnrealScript, QuakeC, Lua). Write a small decompiler first, for reading: most questions are answered there. Then reach variables and functions by name and wrap functions, instead of patching machine code. A wrapper must call the original once, even if it hides what that does: the call also moves the script on.
- Exceptions (Microsoft C++): unpack the handler's tables (`mov eax, info; jmp __CxxFrameHandler`), run the destructors, call the catch block on the function's own frame, and unwind the host's stack with an exception of your own. Wrap only functions that write to `fs:[0]` (x64 has tables instead). Engines use this for a missing file, not only for disasters.
- Code that rewrites itself (inner loops kept among the data): read those operands from memory instead of baking them in.
- Say that you are the plainest processor there is (`cpuid`), and the MMX and 3DNow variants are never called. A newer game wants at least SSE2, often more, or it will not start: name what you have written.

## Locks

A lock is on a file, seldom on the whole game. Look before you plan: on a protected disc usually only the small .exe is locked. If it is just a launcher, leave it shut and write your own: it creates memory, log, files and settings, starts the engine, and calls it for each picture. Then also write what else it drew, such as a start menu.

If the game itself is inside, do not break it open, however old or new it is. Look for the way that needs no key, and tell the person which you found: an edition sold without the lock, the publisher's own patch, a version for another system, an open engine that reads the same data.

- **A shop's library** (Steam, GOG, Epic) is mostly no lock: achievements, friends, saves. Provide those quietly. But where the game asks the shop whether the copy was bought, that question is a lock: let the real shop answer. Where there is none, as on an iPad, use an edition that does not ask.
- **Data the game packs or scrambles itself** is no lock for us: the translated game opens it with its own code, as it always did. Leave its key where it is, and never publish it.
- **Against other people online**: leave the maker's servers and the guard against cheating alone. Playing alone, in one room, or on servers the maker gave away is open ground.

## Known engines

- **Unreal 1** (Harry Potter 1-3, Deus Ex, Rune, Undying, Wheel of Time…): interfaces as Epic published them for UT 432. `appInit(name, line, malloc, log, error, warn, files, config, 1)`, then load the class in `ini:Engine.Engine.GameEngine`, `Init`, `Tick(seconds)`. Settings: of several lines with one key the *last* counts. The command line starts with the program's name. A level name after it opens that level. Log every `UObject::CallFunction` and you can read what the scripts do.
- **Unreal 1, the small print**: a step shorter than 5 ms counts as 5 ms, so beyond 200 pictures a second everything hurries; hold it below. The engine's own archive drops names and objects, and the file writer of the launcher had to keep the names: without that a level forgets everything, or hangs, when one comes back to it. The first Harry Potter mixes with Galaxy, where the volume for effects counts twice.
- **Unreal 2** (build 2226: Harry Potter 3; relatives: UT2003, Splinter Cell, XIII…): the same scripts, names and wrappers as in Unreal 1, but Direct3D 8, a GUI of pages in scripts, skeletal figures and static meshes. See [hp3-remastered](https://github.com/michaelDinelle/hp3-remastered). Its drivers measure the processor in a loop while loading (30 ms gone at a start), and it refuses to open a film larger than its picture. Its option "reduce mouse lag" reads the screen back after each picture: answer that from nothing, or the graphics chip and the processor wait for each other all day.
- **Dynamix/Sierra 3Space** (King's Quest 8): see [its repository](https://github.com/michaelDinelle/kq8-remastered).

## The world around it (`src/runtime`)

Write each function when the game first asks for it; print its name and stop until then. SDL carries windows, input, sound and controllers on every system. Things that differ from what you expect:

- Files: names with any capitals, backslashes, drive letters, and "text" files whose line ends are the game's business. Open everything as bytes.
- Threads: let only one run the game's code at a time, and hand over only where Windows could have. Races that never happened in 1998 will happen now. An engine made for many cores needs them side by side instead ("Widen the kit").
- Time: games of that age ask for the time in a tight loop, or draw after each small file they read. Do not let them wait for the screen each time.
- Protection and disc checks: with a GOG copy they are already gone. If not: "Locks", above.

## Graphics

- Glide and early Direct3D are a short list of states. Log every distinct combination in one picture, and support those.
- Draw into a canvas of twice the window's size and scale down; then put menus and pointers on top at full sharpness.
- Widescreen: change the game's own lens, not the picture. Then look for everything that was glued to the 4:3 edges: bars, pointers, fades, things that appear at the border, corners that nobody clears.
- Smooth motion: the world usually moves 15 to 30 times a second. Keep that clock, remember the last two states, and draw in between (`src/remaster/smooth.cpp`): positions, turns, and the shape of every body. Match points by which one they are, not by order. Leave out what jumps.
- Few, large orders: walls of one material together, all light maps on one sheet (with a border of one point around each), one small shader for each kind of surface instead of one that asks. 271 orders became 50, and speed doubled where it was short.
- Direct3D 8 (`src/d3d8.cpp` in hp3-remastered) is a list of states as well: build one small shader for each combination of texture stages that turns up, keep vertex buffers as buffers of the chip, and answer `GetDeviceCaps` like a good card of that year. Draw at the size of the screen, whatever the game believes its picture to be, and multiply its viewports.
- Count the game's own picture as 600 lines and as wide as the window asks. Then all its pages, letters and bars keep their size, and only what was glued to the sides has to be moved.
- Scenes with black bars: the bars are usually painted over a whole picture. Leave them out, put the words on a soft shade, and walk through every scene to see what the bars were hiding.
- A picture format you do not know: draw it in bright pink, log it, and let the tests fail on that line. Searching the files for it is no proof that nobody uses it.
- Letters and icons made for 480 lines: draw the letters again from outlines, and enlarge small pictures along smooth curves with soft edges.
- Effects that work per step will strobe if you compute them once per step but draw four times. Hold their result.

## Newer graphics

None of our games has walked this road yet: this is the plan, not the report. Correct it with the first one that does.

- From Direct3D 9 on the game brings its own shaders, already compiled: in the files, or inside the program. Collect **all** of them while building on the player's computer, and translate them there. Those of Direct3D 9 are short lists: by hand. Those of Direct3D 10 and 11 (DXBC) and 12 (DXIL) become SPIR-V with the compiler inside DXVK or with dxil-spirv; SPIRV-Cross makes Metal out of SPIR-V, which is also what Vulkan games bring. For DXIL there is a direct way, Apple's [Metal shader converter](https://developer.apple.com/metal/shader-converter/), for the newer systems on Mac, iPad and iPhone. They belong to the game like its code: never into the repository.
- Prepare every shader before the level begins, and with it every *combination*: Metal also wants to know how the corners are laid out, how colours mix and what is drawn into, and that is only known at the draw. Write each combination down in a test through all levels, and make them ahead. One that is first seen while playing stops the picture: that is the stutter newer games are known for, and the remaster can be the version without it.
- OpenGL ends at 4.1 on a Mac and at ES 3.0 on an iPad, both without compute shaders. A game that needs those wants Metal, or Vulkan through MoltenVK.
- Others have answered Direct3D before you: DXVK (8 to 11, on Vulkan), vkd3d-proton (12), DXMT (10 and 11, on Metal). They come from the world of Wine, though DXVK also builds without it. Build in what fits, or read there what games really ask for. Mind the licence of each.
- The method stays: log every distinct state in one picture, write those, and stop with a name at the next.

## Music that repeats itself

The person heard it in a clip: the same second and a half, again and again. Measuring loudness had shown nothing, and the silent test run was fine, because there the main loop rests between pictures. In a real window it did not.

- **Threads that take turns must be given turns.** Many engines read music ahead in a thread of their own. If only one translated thread runs at a time, the main loop has to let go at *every* step, also when it is late, and now and then while a level loads. On Windows nobody can keep the processor for himself; here somebody can.
- **Asking is waiting.** A thread that asks again and again whether something is ready (a wait of 0 ms) has to let go each time, or the one that would make it ready never runs. Letting go in new places without this gave us a game that stood still during its first film.
- **Music that ran dry goes on with what comes.** Starting a stopped queue again plays the old pieces once more. Silence is the smaller fault.
- **Listen by machine.** Write down what goes to the speakers and look for each second of it in the original file (`tests/hear.py` in hp3-remastered). The place has to go on as the time does. Do it unseen, in a real window, on a slow machine, and in the film recorder, and make sure that the old program fails.

## The window

Unseen tests know nothing of the window, and it was the first thing the player stumbled over: black at the start, thrown out of full screen, a page with a seam.

- **Test it as a ghost.** `COS_GHOST=1` in hp3-remastered opens a real window on the real screen, with no opacity, without focus, and mouse and keys go through it. `window FILE` takes a picture of what is truly in it. Change its size and go to full screen while the films run, in the menu, while loading and in play.
- **Tell the window something only when the wish is new.** We repeated the stored setting at every level. Whoever was just on the way to full screen was thrown out again, and saw black meanwhile. If it should open in full screen, create it that way.
- **macOS keeps hold of you while a window grows.** Draw from an event watch (`SDL_EVENT_WINDOW_EXPOSED` with `data1` = 1): lay your own pages out anew, and show the world's last picture as large as it has to be. Otherwise the old picture stands beside black.
- **Tell the engine as well,** once the new shape has held still for a moment (Unreal: `SetRes`). On a screen of the same shape nobody notices that it was never told.
- **Every page has a second way in.** The loading page was wide where we had looked, and for 4:3 where the engine painted it by itself: before the first level. Film the first second of a *first* start, and the picture after every button, one by one.

**"It runs twice as fast."** Believe the feeling, measure before you slow anything down. Here the clock, the steps, the legs, the view and everybody in the courtyard were the same with 30 and with 240 steps a second (`tests/pace.py`), and the scripts on the disc asked for exactly that speed. What had changed was the game: its makers let Harry run 1.7 times as fast as in the part before. Say so, with the numbers, and leave it alone: how fast a game runs is its makers' decision. Do not offer to change it, not even as an option.

## Hunting a flicker

It is there for one picture and gone, often only from some angles. Stills, averages and your own eyes will all say that everything is fine.

1. Film with the camera creeping, a tenth of a point per picture, over the place they named. Neighbours must then look the same, and whatever jumps out and back is the fault. `scripts/blink.py` finds it and draws a map. At normal speed it reports the grain of every wall that slides past.
2. Hold the camera where the map is bright, and log for every picture what is drawn at that point: surface, material, light, fog, the order. Compare a good picture with a bad one, input by input, down to the numbers in the textures. The one that differs is the answer.
3. The usual ones: two things in the same place (z-fighting: a lining you added, a wall drawn twice); **something replaced while it is still waiting to be drawn** (you collect orders, the engine reuses one texture for the next surface: draw what waits first); **memory the engine never cleared** (it fills only the used part of a texture: read `UClamp` and `VClamp`, and repeat the edge); an effect computed once per step and drawn four times; a texture with one size only, which shimmers far away (make the smaller ones yourself).
4. Film again, the same path, and compare the maps. Moving water and fire stay on them; that is what they are for.

**Two machines in lockstep** is the strongest test we have (`tests/lockstep.py` in hp3-remastered). Give the game a clock that moves by a thirtieth of a second with each picture, let the iPad simulator and the Mac walk and turn the same way, and compare all 150 pictures. The simulator has no graphics chip, so these are two entirely different ways of drawing, and whatever only one of them shows is a mistake in one of them. On its first day it found what hundreds of screenshots had not:

- **Orders that vanish once a second, on every device.** Corners went into a ring of memory, and the place to read them from was *start of this order minus its first number*. Whenever the ring began again, that fell below zero, and the chip leaves such an order out without a word: for one picture somebody has no legs, or a shadow is black all over. Begin again far enough in.
- **The simulator cuts triangles wrongly** at the edge of the picture and drops pieces: one order in ten, holes that come and go as one turns. Real chips do not. Cut them yourself there (`cut_all` in `src/d3d8.cpp`), a hair inside the edge, and always in the same order of corners: walls are painted in several layers, and all have to be cut alike to the last bit.
- A picture that somebody *does* see in the simulator deserves the same care as one on the device. "It is only the simulator" was true for the holes, and false for the flicker beside them.

**An honest judge.** We "proved" a cure with a test that counted only what was missing; the cure had magnified the picture, so nothing was missing, and the count was 0 of 16,187. Count what is too much as well, and look at one picture with your own eyes before you believe a number.

## Economies

Every engine saves work wherever it can, for the computers of its year, and with a sharp picture at 120 a second one sees it. Look for these on purpose, before anyone reports them:

- Models lose corners with the distance: a knight without feet. In Unreal 1 it is a number in every model (`LODStrength`, `LODMinVerts`).
- In newer engines: things and textures that arrive late because a hard disk was slow, far figures that move at half the pace, shadows that end at a line, a picture drawn smaller and enlarged.
- Tests done only in every 4th or 16th picture, decals and lights that end early, bodies that move only every other step, textures with one size.
- A **countdown looked at by a slower timer**: `while (time > 0) Sleep(0.1)`. For up to a tenth of a second it runs below zero, and whoever divides by it leaps across the room. That was three pictures; now it is a dozen. Search the scripts for it.

Take away the economy, not the look: compare pictures before and after, and the speed.

## Sound and films

Resample with a proper filter: straight lines between samples of 22 kHz speech sound like tin. Old films (Indeo, Cinepak, Smacker) go through ffmpeg once, on the player's computer, to H.264 that every system plays by itself. Read the rows of a decoder as it stores them; it may be wrong about their length.

## Memory

If the engine throws models out and loads them again, it notices a new one by its address. Give freed addresses back as late as you can, and throw out much later than it wanted: there is room now.

The same goes for what *you* remember by address: a class, a function, a name. Hook the engine's own clean-up and start every such cache anew after it. A name that lived on in ours was written into the saved game as something else, and a chest then never told the cauldron that it was open. Freed memory reads correctly for a while, so a test must ask the engine's own table whether the thing is still alive.

## Size

Worth doing last, and worth doing: three games went from 1,790 to 890 MB without losing a bit. The engines are written in Blood and lie ready-made in the [King's Quest repository](https://github.com/michaelDinelle/kq8-remastered/tree/main/blood); take them rather than begin anew.

1. **Weigh first**, by kind of file and by what the game unpacks onto the disk by itself. Sierra's game copied every world to the player's folder, 100 MB each. Doubles are common, old films often lie there twice.
2. **Ordinary packing** (LZMA, in blocks of 1 MB, like beside like) is right for code, maps and models. Sound, speech and textures barely shrink with it: predict them. Sound from its own past, in the steps its format really uses; pictures of 256 colours from their neighbours, after giving alike colours alike numbers; MPEG field by field.
3. **Leave it packed.** Small blocks, all cores, and work ahead: what a level reads is always the same, so note it once in a test and fetch exactly that when the level begins. Guessing ahead unpacked five times too much. Sounds start with a second that was made ready before.
4. **Know things by their contents**, not by their path. The same file under two names was unpacked twice, and cost more than all the rest.
5. **Prove it**: unpack and compare while packing; then read every file through the game's own reader and compare again; then time the levels beside the raw files. And try the update on a copy of a real player's folder, **opened the way they open it, with their settings**: an extra that was off in every test read a packed file as if it were not, and the start menu hung for 39 seconds. Search the sources for every plain `fopen` first.
6. Measure before rewriting: the hand-written part of such a program is half a megabyte. Rewriting it in another language saves nothing.

Worker threads of the system have small stacks (512 KB): keep an engine's tables on the heap. A commit with `git add -A` right after a test build can sweep the app and its game files into the history: ignore `*.app` everywhere, and look at the list before every commit.

## Speed

People feel launching, doors and saving more than pictures a second. The yardstick is the first version, from before anything was packed or tuned: keep it, or rebuild it from its commit, and let old and new take turns in one script. Otherwise you end up proud of repairing what you slowed down yourself.

**Measure what is seen.** A start ends with the first picture, not with a line in the log: two games opened their window only after that line. Use a clock of your own beside the game's. Once we gave the engine a quicker clock that ran wrong, and every level seemed three times as fast. And a sampler makes loading libraries look ten times as slow as it is: it shows where to look, only the stopwatch says whether it helped.

**The machine was never too slow.** In the order of what it brought:

1. **Waiting for the graphics chip.** Whoever replaces the pixels of a texture that the last picture still uses stops the whole game until the chip is done. New pixels go into a new texture, always. Five lines: a new game began after 3 seconds instead of 6.
2. **Waiting for the screen.** An old game redraws its progress bar after every small file, hundreds of times a second. While it loads or saves, let it draw 30 times a second and wait for nothing. Look for every way into a world: new game, door, saved game.
3. **One core works, the others watch.** macOS needs 85 ms for a window, whatever you do, and only the main thread may open it. So open it first, and let the others unpack, list folders, decode menu pictures and wake the sound service and the graphics driver meanwhile. Not too many of them: more than three for the files slowed the window down.
4. **Work nobody asked for.** Unreal compares all variables of all classes to send them over a network together (150 ms at every start; its editor skips it with one jump), sorts the same list after every object it reads, measures the processor for 30 ms, and looks for references in numbers and words when it throws things away (70 ms at every level, now 30). Sample, take the largest single function, read it, and ask whether a game for one player needs it.
5. **Your own packing.** Behind each packed sound lay 28 bytes the engine reads while loading, packed with it: so it unpacked hundreds of sounds for a few bytes each. Cut where the file says the thing ends. Count the processor time of a start, too: 8 seconds of work in one second goes unnoticed on 14 cores, and not on a phone.
6. **Two kinds of hurry.** What is fetched ahead for later must be able to become urgent. Ours could not, and the game unpacked a voice alone, piece by piece, for 200 ms in the middle of play.
7. **Deliberate pauses.** A fade of half a second before every level was written for disc drives. Shorten it; keep the look.

**Prove that nothing changed.** What replaces a part of the engine runs beside the original first, on the same data, in the same game: 2,200 sorts with the same outcome, 80 sweeps repeated the other way without one object of difference. A difference between two separate runs may be chance, and the same outcome may be, too.

**Take out what did not help.** Half of what we tried brought nothing. It is gone again.

## Other devices

- **iPad, iPhone**: the same sources as a library in a small Xcode project; OpenGL ES 3, or Metal for a newer game; the app may be put to sleep at any moment, so stop drawing at once. Films must be skippable by touch. On an iPad the window's own renderbuffer must stay bound (SDL shows whichever is bound at that moment: bind `SDL_PROP_WINDOW_UIKIT_OPENGL_RENDERBUFFER_NUMBER` just before it swaps, or the screen is black while every test picture is right), the finished picture is drawn into the window rather than copied (copying is refused), and compressed textures (S3TC) must be unpacked first, or, with Metal, asked for (`supportsBCTextureCompression`) and made into ASTC where the chip says no. A simulator has no graphics chip: draw fewer points there, and judge speed on a real device. The person will try the simulator all the same, so it must not embarrass you.
- **Memory on an iPad or iPhone** is smaller. A game that wants many GB: keep it packed on the disk and unpack what is near ("Size"), load pictures in the size this screen can show, throw out early what is far away, and ask the system for more (`com.apple.developer.kernel.increased-memory-limit`).
- **A new device** needs its Developer Mode switched on by the person, and has to join their team: sign one app first, then the others, since two at once both try to add it. A build for the simulator leaves its files where the real one looks: build for the device again.
- **Windows**: zig compiles for it from anywhere. Put what differs in one file per system (`platform_*.cpp`, `film_*`). Wine is a fair test, not a proof; say so.
- **Intel Macs**: a second pass of the compiler, and Rosetta to test it.
- One set of sources for all of them. What a finger or a key does is decided in one place, so that no device falls behind.

## Traps that cost us hours

- A list that is 99 % right hides the one function that is wrong until the third world. Keep a script that opens every level.
- A Mac does not tell `CUTSCENES` from `Cutscenes`: deleting one deletes the other. Unpack into an empty folder and compare with the disc afterwards.
- `exec` in Perl with one argument that has a space in it starts nothing and says nothing.
- iPads and Macs do not tell a program `Game` from a folder `game` beside it.
- Uninitialised memory was zero on Windows by luck. Fill it with zeros.
- "Updated" is a claim about the device, not about the build. A different identifier makes a second app beside the old one, and you go on testing the old one. After installing, compare the installed program with the one you built, or make it do something only the new one can.
- Every door between two places, opened the way the game's own scripts open it, in a hurry and with its question answered: on the other side one must be able to walk. Previews and tests that jump straight to a place never take that road, and ours froze on all of it for a week.
- A number you set to 0 to switch something off may be multiplied somewhere else. Leave the value and change the comparison.
- Opening every level once proves little. Leave one and come back; save, quit and continue; and check what is remembered. Code shared by two games needs all of that in both. Compare what the things of a level call each other (tags, events, groups) before and after: twice round three levels, from a game that was saved and continued. Check first that the test fails on the old program.
- A new level can lie at exactly the address of the one before. Never tell levels apart by address: count them, and count when one is *loaded*, since a last picture of the old one is still drawn while the new one loads.
- **Never keep the address of something the game may destroy.** A list of creatures that is a second old holds some that are gone, and their memory is already something else: it crashes once in an hour, right after a fight. Before each use keep only those the level still lists, and write a test that destroys them while your code looks (`tests/spells.py` in hp1-remastered).
- The game writes its own settings back at every new level. If the system changed one meanwhile (full screen by the green button), store that, or the next level undoes it.
- Two copies of a truth (is the weapon drawn? is the menu open?) will disagree. Ask the game each time.
- A disc image needs no tool: `.iso` and `.bin` are sectors with a list of files (ISO 9660, with the long names of Joliet). A hundred lines of Python read it in less than a second (`Disc` in `remaster.py` of hp3-remastered), and one dependency is gone.
- The screen's old films go on behind your start menu: stopping one starts the next, with its sound, and decoding them cost four times as much as the menu. Send the script home that plays them. And a level may begin mute until it stands (`EnableSound`): music asked for before that is lost.
- **Two files, one name.** Two `.cpp` files each had a `struct Corner` of their own, and both put it into a `std::vector`: the linker keeps one of the two vectors, and one file reads its corners with the other's ruler. Nothing warns. Put what belongs to one file into an unnamed namespace; `scripts/twins.py SRC` lists the candidates. It broke a figure that the tests for drawing never switched on: after any change run the tests with *every* setting.
- A system service can hang (sound, above all). Do not wait for it forever at the start.

---
name: remaster-anything
description: Turns any game that someone legitimately owns, of any age, engine or system, into a native, modern version for Mac, iPad, iPhone and Windows without an emulator or Wine, and then makes it feel good to play today - any screen shape, smooth motion, the controls of today, new menus, touch, short loads, bug fixes, and a publishable repository without any of the game's files. Use it whenever someone wants to run, port, recompile, decompile, remaster, modernise or mod a game, whether it came on a floppy or last year from a shop, says "get this game working on my Mac" or "I want this on my iPad", drops an installer, a game's folder, a disc image or an .exe on you, or asks for WASD, 16:9, ultrawide, 120 fps, touch controls or faster loading in a game, even if they never say "remaster".
---

# Remaster anything

The result is the *original game*, running as a native program and feeling the way people remember it rather than the way it was. The game's own code keeps making every decision; what is modern lives around it.

## No borders of our own

This skill is for every game. No year, system, processor, engine or size is too old, too new or too much. Where a page here seems to say otherwise, it only tells which games came first.

- **What our tools cannot do yet is work, not an answer.** Say what is missing, how you will build it, and begin. "Widen the kit" in [references/unknown.md](references/unknown.md) is how.
- **Never write a sentence that closes a road** ("not supported", "only for", "too new", "use an emulator instead"): not in a plan, not on a page, not in this skill. Write "for X, do Y".
- **Say exactly what has been tried.** Wide and honest go together: "any game; four finished so far". A road nobody has walked yet is called that, and then walked.

What stays closed belongs to other people: a copy that is not theirs, a lock ([references/native.md](references/native.md)), and publishing without a yes.

## The first four


| Game | Look here for |
|---|---|
| [King's Quest: Mask of Eternity](https://github.com/michaelDinelle/kq8-remastered) (1998) | One program, 3dfx Glide, 3Space engine, Windows as well |
| [Harry Potter and the Chamber of Secrets](https://github.com/michaelDinelle/hp2-remastered) (2002) | Unreal Engine 1, nine libraries, C++ exceptions, scripts, a character of one's own |
| [Harry Potter and the Philosopher's Stone](https://github.com/michaelDinelle/hp1-remastered) (2001) | A second game on the same engine: all code is shared, only `game.py`, `src/game.h` and `src/first.cpp` are its own |
| [Harry Potter and the Prisoner of Azkaban](https://github.com/michaelDinelle/hp3-remastered) (2004) | Unreal Engine 2, Direct3D 8, reads disc images by itself, and the quickest translation |

A file named in these pages, such as `src/runtime/user.cpp`, is the one in King's Quest unless it says otherwise; `kit/` and `scripts/` are here. Clone the closest game into a folder of its own beside the project, read the file before writing yours, and take what fits; the licence allows it. Any other game starts from the kit, and its method is the same.

## What "remaster this" means

All of it. Runs, looks, feels, menus, every device, their emblem, one command, the page. Nobody will list these for you, and they should not have to: [references/pipeline.md](references/pipeline.md) is the list, in order, with how to know that each part is done. Copy it into the project at the start and work through it without waiting to be asked for the next piece. Stop only where it says **ask**.

A recent game goes through the same list with other boxes ticked: it may look right already, and not run on this computer at all. What it lacks is usually this: devices it never came to, a cap on its pictures per second, other screen shapes, long loads, its size on the disk, touch, menus for a small screen.

If they want less ("just get it running"), do less. If they add wishes, those go in front.

## Before anything else

- **Whose copy is it?** Work from the files the person brings. Never download the game, never put its files, its translated code or its artwork in a repository, and never offer to share the finished app.
- **Stay in the folder you were given.** Do not go looking through their other projects or accounts for something that seems related. If you find such a thing, ask first.
- **Say what you will do, then do it.** Ask only about what is theirs to decide: taste, money, publishing, passwords, anything that leaves the computer.
- **Version control from the first day it runs.** Commit each change alone, with a tag for every state they called good. People get bolder with ideas when nothing can be lost.

## The road

The short version of the pipeline:

1. **Look.** Unpack the installer and let `kit/look.py` list the programs and libraries: which processor, graphics interface (drawn by itself, Glide, any Direct3D, OpenGL, Vulkan), sound and film formats. Look for symbols, debug strings and scripts: many games are half data, and their consoles are still there.
2. **Choose the way in.** Take the first that holds:
   - the engine has a good open-source replacement (ScummVM, ioquake3, OpenMW…): use it and go straight to step 5;
   - the source was released: port it;
   - its rules are scripts or bytecode (.NET, most of Unity, Godot, GameMaker…): give them a player of today;
   - otherwise translate the program itself. Read [references/native.md](references/native.md).

   [references/unknown.md](references/unknown.md) is the first hour with any game: `kit/look.py` says what it is, `kit/translate.py` translates it, and `kit/runtime` starts it and lists what is missing.
3. **First picture.** Aim for the title screen, however ugly, then a menu, then the world. Every step shows the next missing piece, so do not write what has not been asked for yet.
4. **Make it right.** Compare with the original until pictures, speed and sound match. Do not improve anything yet: you cannot tell a feature from a bug before this point.
5. **Make it feel good.** Read [references/feel.md](references/feel.md). This is where most of the work and nearly all of the joy is.
6. **Bring it to other devices**: see the end of [references/native.md](references/native.md).
7. **Make it last, and ship it.** A crash report that explains itself, a self-contained app, saved games outside of it, one command that builds everything, the page with its then-and-now: [references/publish.md](references/publish.md). Making something public is their decision each time.

Give them something to play as early as step 3 and after every improvement. An hour of their playing finds more than a day of your measuring.

## How to test without driving anyone mad

You will start the game hundreds of times. Prepare for that once:

- **Unseen and silent.** No window, no sound, not in the Dock. Have the game say where its sound goes, and read it: a library may have chosen the speakers before your setting arrives (SDL 3 reads its environment variables once, at the start; use a hint). Draw into a canvas of your own instead of the hidden window: such a window may have no picture at all.
- **Two at a time at most**, each on its own copy of the game's folder, and never near the person's saved games. Check that they are not playing before you replace the app.
- **Scripted input** from a text file with times ("walk, jump, open the menu, take a picture, quit"), read by the game itself. See `script_input()` in `src/runtime/user.cpp` and `tests/play.py`.
- **Put the character where you need it.** Engines have a console or a function that moves people and changes worlds; find it early.
- **Test at the speed people see.** Unseen the game may run at 400 pictures a second, where its clock and its physics are not the same. Hold it at 120.
- **Look at the pictures you take.** Not at the numbers about them: at them. A scrambled film has a perfectly good average brightness.
- **But a still never shows a flicker.** What lasts one picture of 120 needs a film and a machine that compares every picture with its neighbours: `scripts/blink.py`, and "Hunting a flicker" in [references/native.md](references/native.md).
- **Open a copy of their save** when they report something: it stands where they stood. Keep the dates when copying (`cp -p`), or *Continue* opens another game.
- **Give every script a limit** for time and memory. One runaway decoder can take the whole computer with it.

A measurement says what changed; only a person says whether it is good. When theirs and yours disagree, theirs is right and your measurement is measuring something else. If they say "it stutters" and you see 60 pictures a second, find out what *does* move only fifteen times.

## When something is wrong

1. Get it to happen on purpose first. If you cannot, build the recorder that will catch it next time (what was going on, where, the last keys, the functions that were running) rather than changing things in hope.
2. Find out whose it is. Many "bugs of the original" are your own replacement being quicker, tidier or stricter than the old system was: memory handed out again too soon, a wait that no longer waits, a file opened as text.
3. Change nothing on a theory. Log what is really there at that spot, in that picture. Three good theories in a row can be wrong, and each would have left a "fix" behind: what the measurement does not confirm comes out again.
4. Fix it where it comes from, for every place it can happen, not only where they saw it, and in every game that shares the code. Then go back to exactly where they stood and look again.
5. **Prove the proof.** The new test has to fail on the old program. Keep that program from *before* the first change, or you compare the cure with itself. Log once that your code is called at all.
6. Say plainly what you found, including when it was your own doing, and what you could not test.

## What must stay

The pace: how fast people run, fall, fight and talk is what the makers wanted, and there is no option for it. Puzzles, distances, damage, the time it takes to land, the order of things. If a change makes the game *easier* and not merely easier *to control*, it is a decision for the person, not a detail for a table: ask, and make it easy to say no. Offer the original look as a setting. Remove what nobody will find or would hit by accident.

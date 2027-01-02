# The whole pipeline

This is the default order, and the default *scope*: someone who points at a game wants all of it, not a first picture and a question. Work through it by yourself. Copy the boxes into `PIPELINE.md` in the project and keep them honest: ticked means seen working, with a word on how; crossed out means "this game does not need it", with the reason. "We cannot do that yet" is no reason: it is the next piece of work. A recent game begins with other boxes ticked than an old one: look, tick them, go on to the rest.

Stop for the person only where a stage says **ask**. Show something at every gate (▸): a picture, a film of ten seconds, an app to open. Commit at every gate.

## 1 · Runs

- [ ] The copy is theirs and untouched; the project has its own folder and version control; the game's files are ignored by it
- [ ] Which engine, which processor, which graphics and sound, what is protected, what is data: `kit/look.py`, and the road chosen in two lines ([unknown.md](unknown.md))
- [ ] Every instruction of the program is translated, and `kit/tests/torture.py` agrees with a real processor; or every script runs in its player
- [ ] ▸ Title or first level on the screen, by the game's own code
- [ ] Sound, music, speech and films, each once: played, stopped, and *not* still playing in the next place
- [ ] **Every level opens and closes** by script; look at the sheet of pictures
- [ ] New game → play → save → quit → load → the same place, the same things in the pockets
- [ ] No ceiling left from its day: pictures a second, size of the picture, distance, memory, cores. The game's own clock stays as it is
- [ ] Speed is right at 30, 60 and 120 pictures a second, and the time between pictures is *even* in a real window, on a 60, a 120 and a 240 Hz screen

## 2 · Looks right on today's screens

- [ ] Fills any window: 16:9, 16:10, 21:9, 4:3, a phone, upright. More world at the sides, nothing stretched, nothing cut
- [ ] As sharp as the screen, edges smoothed; letters and icons at a size one can read from the sofa, not shrunk by the resolution
- [ ] Everything that was glued to 4:3: bars, pointers, fades, loading screens, film borders, credits, menu backgrounds, corners nobody clears
- [ ] Who waits beside the picture? Scenes park actors just outside a 4:3 frame. List every script that places somebody while a scene runs, and calculate the angle to each of its cameras: whoever stands between the old edge and the new one is seen. Hide them with the game's own switch, and play the scene to its end, watched and skipped
- [ ] Things that wait just outside the old picture do not pop in at the new edge
- [ ] Everything moves as smoothly as the camera does: bodies, particles, moving platforms, first person hands
- [ ] A comfortable angle of view, and a slider for it
- [ ] The original's own best effects are on, fast, and do not flicker (creep the camera and let `scripts/blink.py` compare every picture)
- [ ] Nothing flickers *in motion*: the same walk on two different ways of drawing (simulator and Mac), by one clock, all pictures alike (`tests/lockstep.py` in hp3-remastered)
- [ ] Models keep all their corners and textures all their detail at any distance ("Economies" in [native.md](native.md))
- [ ] Opens in its final shape: no flash of another size, no black, no old message for a blink
- [ ] Start, levels, saving: no slower than the first version, measured in turns until the first picture (`scripts/race.py`; "Speed" in [native.md](native.md))

## 3 · Feels right

- [ ] WASD *and* arrows, mouse look, no two fingers needed for what one does ([feel.md](feel.md))
- [ ] Forgiving: near counts, early counts, any order counts. Difficulty, damage, distances unchanged
- [ ] A game controller: sticks, buttons, triggers, unplugged and plugged in again
- [ ] Every scene and film can be skipped with any obvious key, a button and a finger, says so for a moment, and leads straight to the next place: no loading screen
- [ ] Pausing when the window loses the player; letting go of the mouse then and in every menu
- [ ] ▸ Play for half an hour like a person: explore, fight, solve, die, come back. Write down what annoys. Fix it. Again

## 4 · Menus

- [ ] Start, pause, load, save, options, credits: one family, in the game's own letters and materials, filling the screen
- [ ] Continue comes first when there is something to continue. Saves have a picture, a place and a time
- [ ] Options in groups, and for each a true word and a live picture of *what it changes*, never its list of choices again: picture, view, sound, controls (keys that can be changed), language, the original look
- [ ] Complete with arrows and Enter, with the mouse, with a controller, with a finger. Back is always visible
- [ ] The game's own messages, tips and prompts match, and name what the player has in hand: the key, the button, or the thing to tap. Lessons too: a voice may say "right mouse button", the words below it need not

## 5 · Goes anywhere

- [ ] One self-contained app: no other installation, any folder, any newer system down to the oldest that is reasonable; Intel as well
- [ ] Saves and settings in the player's own folder, never in the app; a new version finds them
- [ ] A log of this session and the last, and a report when it crashes that says where and what was going on. Crash once on purpose and see whether you could find the cause from the report alone
- [ ] Full screen, window, size: however it was changed, it stays through every new level and the next start
- [ ] iPad and iPhone: one swipe leaves, fixed controls where thumbs rest, buttons only when they do something, skip, saves in the Files app, the app put to sleep and woken, every shape of screen with everything open; small enough to live there ("Size" in [native.md](native.md)). **Ask** before installing on their device; never while they play. Starting a game there by remote control throws them out of whatever they are in: say so first, or let them tap it
- [ ] Before a new version goes on their device: the same identifier as the old one (another makes a second app without the saves), their saves copied off it, installed *over* the old app, then every file compared with the copy. Tried on a tablet is not tried on a phone: look at the start menu, every page of the options, play and the journal in both shapes first
- [ ] Windows, and whatever else they play on. Say what was only tried in Wine

## 6 · Theirs

- [ ] Their emblem, if they have one, in *one* place, usually the marker of the start menu; everywhere else (loading, options, questions, icon) the game's own art, which is why they are here. It turns, waits or marks. In the game's own light and colours, with depth if it turns, never pasted on
- [ ] If they want somebody new in the game: she is made the way *this* game makes its people, from its own parts (body, clothes, face, the painter's light), on the bones of whom she replaces, and looks at home beside them. Nobody from another game fits, not even from the one before. Draw her from all sides without starting the game, close up and talking, before you show her, and with her head turned, raised and lowered: what lies on clothes must move as the clothes do. Long hair is several layers that overlap, each running on over the temples and ears; one sheet with a fringe on top looks like a wig
- [ ] **The game's own icon, as sharp as today's.** People know it, and anything new looks invented. Look for a large picture of the same thing first (box, manual, start screen, textures, other sizes inside the .ico and .exe). If there is only the old small one, restore it on the player's computer as a painter would: enlarge along the strokes, take out the single stray points, then draw again by hand what the eye goes to (eyes, mouth, edges, letters). Plain enlargement looks like fog. 1024 points, and looked at in 1024, 180 and 64 beside the original

## 7 · Ships

- [ ] One command makes it all from their copy; proven from an empty folder ([publish.md](publish.md))
- [ ] The page, in the shape every remaster has: then and now, how to, what is new, six pictures, honest limits; links to where the game is sold and to them
- [ ] ▸ Then and now: the same instant twice, labelled, moving, with a point to it
- [ ] If they want to post it: one or two clips of a few seconds as MP4, and words
- [ ] No game files, names, keys or addresses in the history. **Ask** before anything becomes public, and say what could go wrong with the owner of the game *before* it does

## 8 · Leaves the place clean

- [ ] Test folders, copies and pictures gone; nothing still running; their saves unchanged
- [ ] What this game taught that the next one could use is written into this skill, in the skill's own repository and nowhere else: as a way, never as a border

## How to keep going alone

- Decide matters of taste yourself and say in one line what you chose. They can see it and will tell you.
- When something resists for the third time, step back: is there a way around it, is it needed at all? Then the next box; come back later.
- Long work gets lost between sessions. After each gate write into `PIPELINE.md` what works, what does not, what you were about to do.
- "It works" means you looked. Report what you did not look at in the same breath.

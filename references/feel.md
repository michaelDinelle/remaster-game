# Making it feel good

The rule: **modernise the hands, not the game.** People remember the game through a haze of being twelve. Give them what they remember. With a newer game the rule is the same: take away what stands between the hands and the game.

## The order that worked

Cross out what the game has already, and go on to what it lacks.

1. Widescreen, and clean edges.
2. The keys and the mouse everyone's hands already know. Look with the mouse, move the way you look, a small dot instead of a pointer, a key that brings the pointer back.
3. Smooth motion for *everything*, or for nothing. A smooth camera over a world that moves 15 times a second looks worse than both being slow.
4. Forgiveness.
5. Menus.
6. Light and shadow the original could do but nobody's computer could.
7. Touch.

## What people say, and what it meant

| They said | It was |
|---|---|
| "movement feels jittery" at a steady 60 | the body moved in steps under a camera that did not |
| "like a slide show" in first person | the view turned only with the game's own clock |
| "you have to get it just right" | the thing must be *exactly* under the pointer; let near ones count, nearest to the middle first |
| "it's hard to do a backflip" | the keys had to come in one order; let any order within a moment count, and remember a press made slightly too early |
| "I got stuck, and an alarm sounded" | the game refused a key in the middle of an animation; wait for the end and then do it |
| "the stick feels weird" | its middle moved; a control that stays put can be learned |
| "his head shakes, only indoors" | a second level of detail with its points in another order |
| "something flickers over there" | an effect held for one picture of four |
| "it flickers when I turn, but looks fine in a picture" | your own drawing in batches: a picture was replaced before the wall that needed it was drawn. No still shows it; see "Hunting a flicker" in [native.md](native.md) |
| "meshes disappear as I walk around", "don't trust a screenshot" | two faults on top of each other, and one of them on every device. Film a walk in lockstep on two machines; see "Hunting a flicker" in [native.md](native.md) |
| "the statue has no feet until I come closer" | the engine drops corners with the distance, for a PC of its day. Turn it off; see "Economies" in [native.md](native.md) |
| "it glitches out when it dies" | a countdown that runs below zero until a slower timer looks at it. A few pictures then, a dozen now |
| "it leaves full screen by itself" | the game puts its own stored setting back at each level. Whatever the system changes has to be stored as well |
| "things clip when I walk, like the ivy" | the camera had no body: let a box, not a line, find its way, and let whatever comes too near the eye fade like glass: depth first, then blended. A pattern of dots looks like a fault where edges are not smoothed. Not in scenes; those have close-ups |
| "the camera is mushy" | it followed the hand an eighth of a second later. Look for smoothing in the mouse *and* in the camera; old smoothing also makes the speed depend on the frame rate |
| "the camera snaps", "the view isn't stable" | removing that smoothing also removed it from the game's *own* wishes (tilt while walking, after a jump): keep the hand direct and those soft. Near walls look a moment ahead, along the turn and the walk, and come closer in time. Never change the lens while someone looks through it: only at a cut, and not for a remark in passing |
| "the water runs too fast" | something is counted in pictures. Film the same seconds at 30 and at 120 pictures a second with a fixed clock and compare: textures, particles, everything that turns. Give what has no pace of its own the pace of its neighbours |
| "the music sounds like two things at once" | it is: your new menu plays over a level with music of its own. Log every piece that starts, and take the piece the game's *code* plays there, not the file with the likeliest name. Compare a recording with the file on the disc |
| "the menu is one of the cinematics, I can hear him talking" | a level behind your menu begins its own opening scene. Stop the scenes and hide who waits for his, then do yourself what else the scene did: often it alone turns on the light and sends people through the room |
| "Back messes things up" | opening one of the game's own pages ended your start menu, and Back loaded it all again. Let the title wait behind such a page, and give the game's first page a sister in your own menu |
| "I can't see the cursor" | old games leave the pointer to Windows in a window and draw their own only in full screen: look at a picture of *every* menu, theirs and yours, with the mouse in it. Draw the game's own pointer yourself, *all* of it: read the code that draws it and everything that sets it up (a second picture, a spark, a sound), let the original draw its own once in a test and compare, and ask the screen where the mouse is: a window knows of none until it moves. Hidden tests cannot show this; open a real window once |
| "the skip button does nothing" | pressed and let go between two pictures. A tap must last about a tenth of a second |
| "it looks blurry" | menus painted into the small picture of the world and stretched with it. Paint them onto the window itself |
| "the menu is laggy" | measure where it goes. Make the drawing faster; never quietly replace it with less, they notice and mind |
| "a micro stutter, I don't know if it's real" | it was: a screen of 240 Hz, and a game that reached 114. Above 180 Hz wait for every second beat, and smooth the length of the step you hand to the engine. Measure the *spread* between pictures in a real window, not the average |
| "there is a second one of him at the edge" | the scene plays with a double inside the hero's animation, and the real one is parked where a 4:3 picture did not look. See "Who waits beside the picture" in the pipeline |
| "Space isn't jump" | move the key, then look for everything that pressed the old one on the player's behalf: controller, touch buttons, subtitles, the page |
| "skipping a scene shows a loading screen" | the scene ended by loading the next one. Treat it as a cut in a film: hold the last picture, dark, run ahead unseen and silent, open on the next place |
| "it's hard to close the app" | full screen games on an iPad ask for two swipes by default. Ask for one: hide the bar, defer nothing (SDL: `SDL_HINT_IOS_HIDE_HOME_INDICATOR` = "1", not "2") |
| "it's hard on my thumb" | the stick sat in the very corner. Its middle belongs near three quarters of the height on a tablet, where a thumb rests while the hand holds the thing |
| "that button does nothing" | it was there before it had anything to do. Show a button when it is useful, with its number on it, and then hide the game's own counter of the same thing |
| "jump looks like a spell" | a sign borrowed from the game that means something else there. A sign shows what happens: an arrow leaving the ground |
| "he snaps around when I steer" | three things at once: he turned at one fixed speed and stopped dead (let the turn swing in and out, about a fifth of a second), the sideways step was played until he had come round, and sideways he was pushed half as hard as forwards. Log place, speed, facing and the name of the move for every picture of a walk in all four directions |
| "it's super loud" | everybody in a crowd has loud shoes. Record the same moments of this game and of one they like, compare the loudness (LUFS) and the peaks, read how the original multiplied its volumes, and hold back what is louder than speech |
| "the textures are messed up" | walls marked "do not smooth" were taken for icons, whose edges must not repeat. Let a test command name the picture and the flags of the wall under a point |
| "the statues have holes" | models were open where nobody looked at 640 points. Draw the inside of solid ones, too, but only where there is none: a chest that already has a lining gets two, and they flicker through each other. Compare the whole cast *and the furniture* before and after |
| "I don't like the big text", "it's too modern" | what you add over the game must look as if it had always been there, or not be there. Menus from the game's own stone, frames and signs; no glass, no titles, no colours it does not have |
| "a list within the list makes no sense" | the card beside a setting repeated its choices. It must *show the effect* |

They are nearly always right about *that*, and often not about *what*. Reproduce it in their spot, with their movement.

## Controls

- One source of truth for each state, shared by all views and devices.
- A key does what it says, both ways: what draws a weapon also puts it away.
- Anything can be skipped, with any key and with a finger. Show how for a moment.
- Every menu works completely with the arrows and Enter, with the mouse, and with touch. No dead ends: from everywhere there is a visible way back.
- Name the key the player has set, not the default.
- No hidden switches. If it is not in a menu, it will be pressed by accident.

## Touch

Fixed controls in the corners where thumbs rest, shapes instead of words, the same place with and without other bars. Dragging anywhere else looks around. Touching a thing uses it: walk there, then act. Fewer buttons; one big one that does whatever is sensible. Check every screen shape with everything open, and upright too: give the player one of *everything* the game counts, all at once, and see what lies under a thumb or under another counter.

The stick is analog: it points where the hero goes, all the way round, and with one thumb alone the camera follows the turn, so that a long walk needs one hand.
A thumb often rests on the stick before a scene is over: let it take hold the moment the player may move, without lifting it first. In lessons, puzzles and duels look where the game puts its own signs, and move or hide yours.

## Menus

- Draw them with the game's own letters, stone and gold, cut from the player's copy. They should look as if the original team had had another year.
- Keep every option they know, and say what each does. Show it: a small film of the real game beside each setting, chosen for effect, not taken at the starting point.
- What each says must be *true*: read in the code what a setting changes. "How hard creatures hit" was a guess, and wrong.
- Settings that cannot be filmed are shown another way: the live world in a small window for the lens and the light, bars that move with the music, a creature that calls at the chosen loudness, a line of subtitles, the key lighting up.
- Pages, groups, a list on the left and a card on the right hold any number of settings. Arrows reach everything, also back and the pages; the game's own small sounds for moving and choosing; a finger drags a list and chooses on release.
- The second game deserves the menus of the first. Put pictures of both side by side before you call it done.
- Let a script wander: random keys and clicks through all menus, then only *Back*; it has to end at the title or in the running game, with nothing paused and nobody talking. An hour of clicking by hand finds less (`tests/menus.py` in hp2-remastered).
- One tap, one menu: what closes yours must not also reach the game's own menu under it. Try *Back* by key, mouse and finger, from the title and in the middle of a game.
- Offer mock-ups before you build, and more than one.

## Look

Try the original's own switches first: dynamic light and shadows were often made, and then left off because no computer of the day could carry them. Fix their speed before inventing new ones. Darkness is a mood, not a defect. Leave the models alone unless they ask.

## A new face

Someone may want a character of their own in the game, or in the place of another.

- **Study one of the game's own first**: points, triangles, size of the pictures, bones, how hair and cloth are done. Build to the same numbers. What stands out as "off" is usually too much detail, or hair that sits on a head like a hat: in old models it shares the points of the face and is painted in the same picture.
- **Show it in the engine, beside its neighbours, before it goes in.** A modeller's own light flatters. Show the face from the front and at an angle, with the mouth open: resting poses often have it so.
- **Put the model on the bones of the one it replaces**, not those it was made on. Then every move, height, scene and camera fits by itself.
- **Look at the mouth open, and up from below the jaw.** A line painted past the corner of the lips tears open when she talks, and a neck that ends under the jaw lets you see the hair behind. Search the model for edges that only one triangle has. Where skin meets cloth, let both use the same points; parts that only touch come apart as soon as she turns.
- **Let the face act.** Old games often mark every line with a mood and then do nothing with it: look in the scripts and in the list of lines before inventing one. A few points for brows, lids, cheeks and mouth, moved a little for each mood and eased in and out, say more than any texture. Never leave a lopsided smile on for good: it looks like a stroke. And halve what you think is right: what reads well in a still is a grimace in motion.
- **Swap what is inside the models, not the names.** Scripts compare names and saved games keep them.
- **All their clothes**: search the scripts for every model that character wears (sport, a duel, a scene of its own).
- **All their pictures**: a face beside a health bar, a portrait, a card. Draw it from the new model, tied to the same setting. A close-up of the model also shows what nobody saw from afar, such as the old character's ear in the new one's hair.
- **A switch with a live figure turning beside it**, the original as the default.
- **Nothing of the game in the repository**: if you paint with one of its pictures, keep your own strokes as a layer and put the two together when it is built from the player's copy.
- **To film one scene**, first end the scenes that are running, or they fight over actors and camera. Compare with the original character once: odd framing may be the original's.

## Tell them

What changed, in their words. What you did not test. When something you changed goes beyond control into difficulty, say it in its own sentence.

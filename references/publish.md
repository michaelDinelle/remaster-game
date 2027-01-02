# Publishing it

## What may be in the repository

Your own code, your own art, free libraries with their licences. **Not**: the game's files, code translated from them, films, sounds, fonts, icons or textures from it, or sentences copied from its manual, not even reworded ones. The finished app holds the game: put `*.app` and every file type of the game into `.gitignore` *before* the first commit, because one `git add -A` is enough. Check the *history* as well: an icon removed today is still in yesterday's commit. Start a clean history if in doubt.

Everything else is made on the player's computer from the copy they own. Compare a checksum of the program first, and say kindly what to do when it is another version. Screenshots are customary, not a right: keep them few, credit the owner, take them down if asked. Say that you are not affiliated. The newer the game, the closer its owner watches: send people to the shop first, and tell the person about that risk before they decide. You are not a lawyer, so tell them that too.

## One command

`./remaster INSTALLER` and a finished app. Dropping the installer on a file does the same. It finds the installer by itself in the usual places, offers to install missing free tools, says in one line what it is doing and how long it took, and does only what changed the next time. Errors name the next step.

An agent is a user as well: `AGENTS.md` says what to run when someone hands over an installer, and how to check the result.

**Make it quick.** People judge a project by its first minute. Put a stopwatch on every command before changing any. What it was for us, from 70 seconds to 13, with the same bytes at the end: the translator on all cores (deal the code out in blocks, let each worker follow its own paths and hand on the rest); the project's own code compiled while the disc unpacks; pictures painted and the app assembled while the compiler works; `-O1` instead of `-O2` for translated code after measuring that the *game* is no slower; `-O0` for libraries that must be there but never run, such as a level editor. Keep the old output and compare: faster and different is a bug.

**Prove it.** Copy the repository to an empty folder, give it nothing but the installer, and let the finished game play itself: new game, walk, save, load. Do it again on every system you name on the page. Name only what you have seen work.

## The page

Every remaster gets the same page, so that they look like one family. Copy the README of [King's Quest](https://github.com/michaelDinelle/kq8-remastered) and change what is in it. Under 800 words, in this order:

1. **Title**, one sentence (what it is, where it runs, "No emulator"), badges; a button to the shop if the game is still sold.
2. **Then and now**, moving, without sound: the picture below.
3. **"No part of the game is in here."**
4. **Make it yours**: numbered steps, how long it takes, one line for agents, one for the iPad.
5. **What is new**: a table, then and now, five rows. What was left alone, what is kinder than it was, how to get the old look back.
6. **The grid**: six pictures, below.
7. **Something of its own**, if there is one, such as a new character; a clip of a few seconds may go here.
8. **Controls**, folded away in `<details>`.
9. **Good to know**: each system with how it was tested, what was not tried, where to report trouble. Then links to `docs/how-it-works.md` to [this skill](https://github.com/michaelDinelle/remaster-anything) and to the other remasters; add the new one to theirs, too. Link to it, do not copy it into the game's repository: copies drift apart.
10. **Fair and square**: whose game it is, not affiliated, do not pass the app on, licences, how the owner can reach you.

No trailer. It is the part an owner minds most (their music, their voices), it takes longest to make, and a picture that moves by itself says it faster. Make one only when asked, and keep it off the page.

### Then and now

The same instant of the game twice, side by side: on the left the original in its own shape, on the right the remaster, both labelled in the corner ("1998", "Now"), a thin gold line between them. It has to explain itself to someone who scrolls past.

- Somebody does something in it, and it has a point: a beast becomes a unicorn, a rival says the best line. Two views of a wall say nothing.
- Truly the same instant. Film both looks from one run while the game's clock waits (`film` in `src/remaster/preview.cpp`, used by `tools/previews.py`), or play the same script twice with a fixed clock.
- One shot of three to five seconds, no cut, ending on the point and before the next subtitle. It goes round for ever.
- Whatever you do to the light, do to both sides alike. Keep black black.
- `scripts/then_and_now.py` puts it together, so that every page has the same one: 1352 x 432, animated WebP, under 2 MB, shown at `width="860"`. The alternative text says what happens on both sides.
- Look at the edges. A wide picture shows what the makers hid beside a narrow one.

### The grid

A table of two columns and three rows, WebP, 1280 wide: a fight, a place worth travelling to, a person, a puzzle or a creature, **the iPad with its buttons**, **the new options**. Real play with the bars on, each from another part of the game, never the starting point. Nobody walks into a wall. Each with a sentence for people who cannot see it.

### A clip with sound

GitHub only shows a player for files on its own attachment server; links to a release or to a file in the repository are removed. Upload from the command line, no browser needed:

```bash
ID=$(gh api repos/OWNER/REPO --jq .id)
gh api --method POST "https://uploads.github.com/user-attachments/assets?name=clip.mp4&content_type=video%2Fmp4&repository_id=$ID" -H "Content-Type: application/octet-stream" --input clip.mp4
```

Put the address it returns on a line of its own. The limit is 10 MB for a repository on a free plan. H.264, AAC, `+faststart`. Releases are for versions of the software, not for videos. We found no way to take an uploaded file back, and older versions of the page keep showing it: decide first.

### Clips for X

Real scenes of the game, 6 to 26 seconds, cut where the game cuts, sound from the game alone, about -15.5 LUFS. 1920 x 1080 and 60 pictures a second, H.264, AAC, under 30 MB. Videos begin muted there: make the game's own subtitles half as large again while filming. Then-and-now stacks better than it stands side by side (1200 x 1360), since a phone is tall. Never begin on black. Film a scene the way a player gets there, from the level's own beginning: begun by hand while another one still ran, ours had a wand humming under everything, a star floating about, and a fall without the push. List what sounds (`hum` in hp3-remastered) before you call a film finished. Look at the first and the last picture of every finished file.

### Before it goes out

Look at the page as GitHub draws it, at full size. After publishing, visit it signed out: every picture, every link, the ZIP. GitHub shows strangers the old page for a minute or so.

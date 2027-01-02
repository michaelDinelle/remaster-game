<h1 align="center">remaster-anything</h1>
<p align="center">
  A skill for coding agents: hand it an old PC game you own, and get it back <b>native, in widescreen, with touch controls</b>.<br>
  No emulator, no source code needed.
</p>
<p align="center">
  <a href="LICENSE"><img src="media/badges/license.svg" alt="MIT license"></a>
  <a href="https://x.com/michaeldinelle"><img src="media/badges/x.svg" alt="Follow @michaeldinelle on X"></a>
  <a href="https://ko-fi.com/michaeldinelle"><img src="media/badges/kofi.svg" alt="Support on Ko-fi"></a>
</p>

<p align="center"><a href="https://github.com/michaelDinelle/kq8-remastered"><img src="https://raw.githubusercontent.com/michaelDinelle/kq8-remastered/main/media/then-and-now.webp" width="860" alt="King's Quest: Mask of Eternity, 1998 and now: a cursed beast turns into a white unicorn"></a></p>
<p align="center"><a href="https://github.com/michaelDinelle/hp2-remastered"><img src="https://raw.githubusercontent.com/michaelDinelle/hp2-remastered/main/media/then-and-now.webp" width="860" alt="Harry Potter and the Chamber of Secrets, 2002 and now: the same line in the bookshop"></a></p>
<p align="center"><a href="https://github.com/michaelDinelle/hp1-remastered"><img src="https://raw.githubusercontent.com/michaelDinelle/hp1-remastered/main/media/then-and-now.webp" width="860" alt="Harry Potter and the Philosopher's Stone, 2001 and now: the same quarrel with Malfoy"></a></p>
<p align="center"><a href="https://github.com/michaelDinelle/hp3-remastered"><img src="https://raw.githubusercontent.com/michaelDinelle/hp3-remastered/main/media/then-and-now.webp" width="860" alt="Harry Potter and the Prisoner of Azkaban, 2004 and now: Draco in 4:3, Malfoid in widescreen, the same line"></a></p>

| Made with it | |
|---|---|
| **[King's Quest: Mask of Eternity](https://github.com/michaelDinelle/kq8-remastered)** (1998) | Taught it |
| **[Harry Potter and the Chamber of Secrets](https://github.com/michaelDinelle/hp2-remastered)** (2002) | The first one made with it |
| **[Harry Potter and the Philosopher's Stone](https://github.com/michaelDinelle/hp1-remastered)** (2001) | The same engine again, in a fraction of the time |
| **[Harry Potter and the Prisoner of Azkaban](https://github.com/michaelDinelle/hp3-remastered)** (2004) | The next engine, with Direct3D |

## Install it

For [Claude Code](https://claude.com/claude-code):

```bash
git clone https://github.com/michaelDinelle/remaster-anything ~/.claude/skills/remaster-anything
```

To update it later, run `git -C ~/.claude/skills/remaster-anything pull`. Any other agent: tell it to read `SKILL.md` first.

## Use it

Put your game's installer or disc image into an empty folder, open the folder with your agent and say:

> Remaster this game.

It works through the whole list by itself, shows you something to play early, and asks only what is yours to decide.

## What it does

| | |
|---|---|
| **Runs** | Translates the game's own machine code into a native program, so every rule stays exact |
| **Looks** | True widescreen, sharp letters, smooth motion |
| **Feels** | Keys and mouse of today, controllers, forgiving clicks, scenes you can skip |
| **Menus** | Redrawn in the game's own style, with live previews |
| **Travels** | Mac, iPad and iPhone; Windows where the game allows it |
| **Ships** | One command that builds it from the player's own copy, and a page like those of the ones above |

## What is inside

| File | For |
|---|---|
| [SKILL.md](SKILL.md) | The road, and how to test without driving anyone mad |
| [pipeline.md](references/pipeline.md) | The whole list, box by box |
| [unknown.md](references/unknown.md) | The first hour with a game nobody has done yet |
| [kit](kit) | Recognises a game, translates any 32-bit Windows program, starts it, and says what is missing |
| [native.md](references/native.md) | From an old .exe to a native program |
| [feel.md](references/feel.md) | What players say, and what it meant |
| [publish.md](references/publish.md) | What may be public, and the page every remaster gets |
| [then_and_now.py](scripts/then_and_now.py) | Makes the pictures at the top |
| [blink.py](scripts/blink.py) | Finds flicker that no screenshot shows |
| [twins.py](scripts/twins.py) | Finds types that share a name in two files, a mistake no compiler mentions |
| [race.py](scripts/race.py) | Lets two versions start in turns and says which is quicker |

## Good to know

- Four games on three engines so far, all on a Mac with Claude Code. The kit is checked against a real processor. Expect surprises with an engine nobody has tried, above all with DirectDraw and Direct3D versions other than 8.
- It is for 32-bit Windows games. For DOS and 16-bit Windows it points you to something better suited.
- It takes hours, not minutes, and a person who plays and says what feels wrong. That part cannot be skipped.
- It does not break copy protection. If the game itself is locked, it stops and says so.

## Fair and square

- Only for games you own. It never downloads a game, and never puts a game's files into a repository.
- Whether you may publish a remaster depends on the game and on where you live. The skill tells you the risks; it is not a lawyer.
- [MIT license](LICENSE). The games belong to their owners, who have nothing to do with this.

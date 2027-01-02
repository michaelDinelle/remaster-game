<h1 align="center">remaster-anything</h1>
<p align="center">
  A skill for coding agents: hand it a game you own, and get it back <b>native, in widescreen, with touch controls</b>.<br>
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

Put your game into an empty folder (its installer, disc image or installed folder), open the folder with your agent and say:

> Remaster this game.

It works through the whole list by itself, shows you something to play early, and asks only what is yours to decide.

## What it does

| | |
|---|---|
| **Runs** | Translates the game's own machine code into a native program, or gives its scripts a player of today, so every rule stays exact |
| **Looks** | Any screen shape, sharp letters, smooth motion |
| **Feels** | Keys and mouse of today, controllers, forgiving clicks, scenes you can skip |
| **Menus** | Redrawn in the game's own style, with live previews |
| **Travels** | Mac, iPad, iPhone, Windows |
| **Ships** | One command that builds it from the player's own copy, and a page like those of the ones above |

## What is inside

| File | For |
|---|---|
| [SKILL.md](SKILL.md) | The road, and how to test without driving anyone mad |
| [pipeline.md](references/pipeline.md) | The whole list, box by box |
| [unknown.md](references/unknown.md) | The first hour with any game, and how the kit learns what it lacks |
| [kit](kit) | Recognises a game, translates its program, starts it, and says what is missing |
| [native.md](references/native.md) | From a finished program to a native one |
| [feel.md](references/feel.md) | What players say, and what it meant |
| [publish.md](references/publish.md) | What may be public, and the page every remaster gets |
| [then_and_now.py](scripts/then_and_now.py) | Makes the pictures at the top |
| [blink.py](scripts/blink.py) | Finds flicker that no screenshot shows |
| [twins.py](scripts/twins.py) | Finds types that share a name in two files, a mistake no compiler mentions |
| [race.py](scripts/race.py) | Lets two versions start in turns and says which is quicker |

## Good to know

- **Any game**, of any year, engine or system. What the tools lack for yours, the agent builds first, and the skill says how.
- **Finished so far:** four Windows games from 1998 to 2004, on three engines, all on a Mac with Claude Code; one of them runs on Windows, too. Their kind (32-bit, Glide or Direct3D 8) is ready-made and checked against a real processor. A modern 64-bit game with Direct3D 11 or 12 is mapped out, but nobody has walked that road yet: expect more work, and [tell us](../../issues) how it went.
- It takes hours for games like these, longer for a big new one, and a person who plays and says what feels wrong. That part cannot be skipped.
- It leaves copy protection alone and looks for a way that needs no key.

## Fair and square

- Only for games you own. It never downloads a game, and never puts a game's files into a repository.
- Whether you may publish a remaster depends on the game and on where you live. The skill tells you the risks; it is not a lawyer.
- [MIT license](LICENSE). The games belong to their owners, who have nothing to do with this.

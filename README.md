# TIO Studio

One person with a phone runs a music and video studio. An always-on laptop does the errands, a PC with a big graphics card does the heavy work, and [Claude](https://claude.ai) built the tools and runs both machines.

This repo is the setup: how it fits together, what you need, every tool with its official link, and the scripts that do the work. It has no art, no prompts and no house style in it. You bring those.

## How it works

```mermaid
flowchart LR
  P["Phone<br/>ideas, yes or no"] <--> C["Claude<br/>plans, writes tools, checks work"]
  C <--> L["Laptop, always on<br/>browser, filing, posting, music catalog"]
  C <--> G["PC with a graphics card<br/>stills, animation, 3D, sound, cutting"]
  L <--> D[("Cloud drive<br/>files and logs")]
  G <--> D
  C <--> M["Music generator<br/>through its connector"]
  L --> S["Social platforms"]
```

| Who | Job |
|---|---|
| **You, on the phone** | Say what you want, look at drafts, say yes or no. Nothing is posted, bought or deleted without that yes. |
| **Claude** | Turns the idea into a plan, writes or fixes the tools, starts jobs on both machines, looks at the results and reports back. |
| **Laptop** | Always on. Browser work, sorting downloads, checking renders, scheduled jobs, posting. |
| **PC** | One heavy job at a time: pictures, image to video, lip sync, 3D, stems, sharpening, the final cut. |
| **Cloud drive** | The meeting point. Both machines see the same files, and so does your phone. |

More in [docs/1-how-it-fits-together.md](docs/1-how-it-fits-together.md).

## What it takes

| | Works with | This setup was tested on |
|---|---|---|
| PC | Windows, NVIDIA RTX card | 24 GB card, 64 GB memory |
| Disk | About 150 GB free on an SSD | The film models are about 70 GB |
| Laptop | Any Windows laptop that can stay on | No graphics card needed |
| Claude | A paid plan with the desktop app | Desktop app on both machines, mobile app on the phone |
| Music | Any generator, or your own songs | Suno, through its connector in Claude |

No laptop? The PC can do both jobs. No big graphics card? The laptop half, the web visualizer, the drawn clips and the riff maker all work without one.

## Set it up

1. Install Python 3.12 and Git on each machine, then get this repo onto both.
2. **Laptop:** run `setup.bat laptop`, then follow [docs/2-laptop.md](docs/2-laptop.md).
3. **PC:** run `setup.bat pc`, then follow [docs/3-pc.md](docs/3-pc.md).
4. **Claude:** connect both machines and your phone with [docs/4-claude.md](docs/4-claude.md).
5. Check yourself: `.venv\Scripts\python tools\doctor.py laptop` or `pc`.
6. Make something: [docs/5-make-things.md](docs/5-make-things.md).

You can also open Claude on the machine, connect this folder and say: *Read the README and docs, then set this machine up as the PC. Ask me before you change any Windows settings.*

## What's inside

| Folder | What it does |
|---|---|
| `laptop/` | Tool server for Claude, downloads sorter, render checker, contact sheets |
| `pc/` | Job runner, stills, image to video, sharpen, cut to the beat, video check, model downloads |
| `audio/` | Stems, effects, loudness match, beat finder, riff maker |
| `visualizers/` | Particle videos, a web visualizer, motion clips drawn in C |
| `three_d/` | Depth maps, 3D pop-out from a flat clip, Blender turntable |
| `tools/` | Setup check, personal-details check |
| `examples/` | A shot list you can copy |

## Guides

- [1. How it fits together](docs/1-how-it-fits-together.md)
- [2. Laptop setup](docs/2-laptop.md)
- [3. PC setup, with every download link](docs/3-pc.md)
- [4. Claude setup](docs/4-claude.md)
- [5. Make things: songs, films, visualizers, 3D](docs/5-make-things.md)
- [6. Lessons and fixes](docs/6-lessons.md)

## Licenses

The code here is under the [MIT License](LICENSE). The programs and models it uses belong to their makers and are not included. Read each one's license before you sell work made with it.

# 1. How it fits together

## A normal day

1. An idea hits you away from the desk. You type it into Claude on your phone, or send a picture.
2. Claude answers with a plan or a rough draft: a storyboard, a song package, a few stills.
3. You say yes, no, or "darker, and more movement".
4. Claude puts jobs on the PC's list and the PC works through them, overnight if it needs to.
5. Claude looks at the results, redoes what failed and sends you a small copy.
6. You approve the final. The laptop files it and schedules the posts you said yes to.

## Why two machines

Rendering fills the graphics card for hours. Browser work needs a machine that is awake, signed in and not busy. Splitting them means a long render never blocks a post, and a crashed browser never kills a render.

## Who does what

| Laptop | PC |
|---|---|
| Runs the tool server Claude talks to | Runs the job runner |
| Loads prompts into web generators | Makes stills on your own card |
| Names and files every download | Turns stills into moving shots |
| Reads the lettering in renders and flags mistakes | Lip sync, 3D, particle videos |
| Keeps the music catalog and light audio work | Clean stems and album matching |
| Schedules and posts, after your yes | Sharpens, smooths and cuts the final |

## How the parts talk

- **Phone to Claude:** a normal chat. That is the whole remote control.
- **Claude to a machine:** the Claude desktop app, with only the folders you connected.
- **Laptop tools:** a small local server that speaks MCP, the standard way to give Claude tools. One call does a job that used to take twenty clicks.
- **PC jobs:** a `.bat` file dropped in a folder. The runner does them in order, one at a time, and writes a log. If the chat closes, the jobs keep going.
- **Shared files:** a cloud drive folder that both machines sync.
- **Memory:** a few plain text files say how things work, what is waiting and what was learned. Any new chat reads those first.

## Rules that keep it safe

- Nothing public, paid or permanent happens without a fresh yes from you.
- Claude never types passwords. You sign in yourself.
- Files are parked, not deleted. Finals get a new version number and are never overwritten.
- One graphics-card job at a time.
- Official download pages only, and Windows protection stays on.
- Label AI-made work the way each platform asks.
- Use songs, faces and characters you have the right to use.

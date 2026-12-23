# 6. Lessons and fixes

Things that cost hours to learn.

## Pictures and shots

| Problem | Fix |
|---|---|
| The character keeps the old pose | Start from a standing picture and say where both feet are |
| Signs come out as gibberish | Ask for blank signs, or give the exact word |
| Two copies of the character appear | Use only the first 2 or 3 seconds, or change the seed |
| The shot barely moves | Use the full settings, give one big action, and name what the cloth, water and light do |
| It looks like a cartoon | Say "live-action film", name real materials, and put cartoon words in the negative prompt |
| Sharpened shots look plastic | Blend the sharpened picture with the original, about 65 to 35. `finish.py` does this |
| Words on screen melt | Add titles in the cut, never in the generator |

## The PC

| Problem | Fix |
|---|---|
| Out of memory, or a render stalls | Close games and other AI programs. One job at a time. Try 480x832 |
| A model is missing from the list | Check its folder and exact file name, then restart ComfyUI |
| ComfyUI gets slow after many models | Restart it between kinds of work. The scripts here start and stop their own copy |
| Video2X reports an error after a good run | Check the file, not the exit code |
| Blender stalls with several copies open | Graphics memory is full. Run two at most |
| Your cloud drive syncs gigabytes of models | Keep models and work outside the synced folder |
| A render dies when the chat closes | Use the job runner, not a chat command |

## Sound

- Set social videos near -14 LUFS with peaks under -1 dB. A loud master can clip when it is turned into AAC.
- Get the exact time of the first beat and the tempo, then count in bars. Cutting by eye drifts.
- Keep big flashes to three a second or fewer. It is a safety limit for people with photosensitive epilepsy.

## Working with Claude

- Show it what you like. One reference picture beats a paragraph.
- Ask for one test before a long run. Approve the storyboard before the overnight render.
- Say what is wrong in plain words: "too stiff" is enough to change the whole approach.
- Keep one home for each rule. Two copies always disagree later.
- When something works, save the exact settings that day.

## Before you share your own copy

Run `python tools\scrub.py yourname yourcomputer`. It looks for user folders, emails, share links, IDs and keys. `config.json` stays out of Git because it holds your paths.

# 5. Make things

Run these from the repo folder with `.venv\Scripts\python`, or tell Claude what you want and let it run them.

## A song

1. Tell Claude the mood, the story and what it should sound like. It drafts a title, style, lyrics and structure.
2. Make a short hook first. It costs less than a full song and tells you if the idea works.
3. Change one thing at a time between tries.
4. Finish locally, for free:

```
audio\toolbox.py beats song.wav --json beats.json
audio\toolbox.py stems song.wav --kind best
audio\toolbox.py fx song.wav out.wav --preset master
audio\toolbox.py match new_song.wav loud_song.wav out.wav
```

**Stuck for a riff?** `audio\riff_lab.py --sets 1` writes seven new 8-bar riffs as MIDI, with previews. Upload the one you like to your music generator. Every set has a seed number, so you can get it back.

## A film cut to a song

This is the main event. Copy `examples/shots.example.json` into a new folder with your song and one good picture of your character.

1. **Stills.** `pc\stills.py shots.json` puts your character in each scene, two takes each. Say where both feet are, and ask for real materials and film lighting.
2. **Look at them.** Fix or drop bad ones now. Animating a bad still wastes ten minutes.
3. **Test.** `pc\animate.py shots.json --fast 01_door` makes a quick small version.
4. **Animate.** `pc\animate.py shots.json` makes every shot at full quality, about 10 minutes each on a 24 GB card. Forty shots is an overnight job.
5. **Sharpen and smooth.** `pc\finish.py up shots.json`
6. **Cut.** `pc\finish.py cut shots.json --preview`, look, then run it without `--preview`.
7. **Check.** `pc\check_video.py film_v1.mp4` reports length, loudness and flashes, and saves a contact sheet.

Write each `motion` line like a director: what the character does, how the cloth moves, the light, the camera. "He strides at the camera, coat snapping, puddles exploding under his boots" beats "man walking".

In `cut`, `to_bar` is the bar where that shot ends, so every cut lands on the beat. `start` skips into the shot. `speed` below 1 slows it down.

### The settings that made it move

| Setting | First half (high noise) | Second half (low noise) |
|---|---|---|
| Speed LoRA | Off | On, strength 1.0 |
| CFG | 3.5 | 1.0 |
| Steps | 0 to 5 of 10 | 5 to 10 of 10 |
| Shift | 8 | 8 |
| Sampler, scheduler | euler, simple | euler, simple |

Size is 720x1280, 81 frames at 16 frames a second. The fast 4-step mode is fine for tests, but it can look sleepy.

## Lip sync

```
pc\comfy.py pc\workflows\lipsync_infinitetalk.json out image=face.png audio=vocal.wav swap=20 "prompt=a woman singing to the camera"
```

Put the picture and the vocal stem in ComfyUI's `input` folder first. Use the vocal alone, not the full song, and a face that looks at the camera. More `swap` uses less graphics memory.

## Visualizers

- **Particles:** `visualizers\particles.py --audio song.wav --preset blue --aspect 9:16 --start 60 --duration 30`. Add `--stems folder` for sharper reactions and `--shape logo.png` to gather the particles into your logo. With an NVIDIA card, `pip install cupy-cuda12x` makes it much faster.
- **Web:** open `visualizers/web/index.html` in a browser. Pick a song or use the microphone. Put the folder on any web host, such as GitHub Pages, to share it.
- **Drawn motion:** `visualizers\motion\make.py out.mp4 --song song.wav --start 30 --bpm 140`. Every pixel comes from `scene.c`. Ask Claude to rewrite the `scene()` part for a new look.

## 3D

- **Pop-out:** make a flat vertical clip climb out of a glowing frame.

```
three_d\depth.py clip.mp4 depth.npy
three_d\popout.py clip.mp4 depth.npy out.mp4
```

- **Turntable:** `blender -b --python three_d\turntable.py -- model.glb frames 6 1080x1920`
- **A character that performs:** make four views with `pc\stills.py`, turn them into a model in ComfyUI, then have Claude add bones and animate it in Blender. It looks like a cartoon toy, which is great when that is what you want. For real weight and cloth, use the film route.

## Posting

Have Claude write a release pack first: files, captions, dates, links and labels in one page. Say yes to the pack, and the laptop schedules exactly what is on it.

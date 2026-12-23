# 3. PC setup

You need a Windows PC with an NVIDIA RTX card and about 150 GB free on an SSD. Everything was tested on a 24 GB card. Smaller cards were not tested: start with small sizes and expect slower renders. Allow a few hours, mostly downloads.

Install only the parts you want. `tools\doctor.py pc` shows what is missing.

## Base

| Program | Why | Link |
|---|---|---|
| NVIDIA driver | The graphics card | [nvidia.com](https://www.nvidia.com/en-us/drivers/) |
| Python 3.12 | Runs these scripts | [python.org](https://www.python.org/downloads/windows/) |
| Git | Gets this repo | [git-scm.com](https://git-scm.com/download/win) |
| 7-Zip | Unpacks ComfyUI | [7-zip.org](https://7-zip.org/) |
| ffmpeg | Cuts video and adds sound | [ffmpeg.org](https://ffmpeg.org/download.html) |

Then run `setup.bat pc` in this folder.

For stems on the graphics card, install the CUDA build of PyTorch last, using the command from [pytorch.org](https://pytorch.org/get-started/locally/) inside `.venv`. Other packages can pull in the slower processor-only build.

## Stills and animation

1. Download [ComfyUI portable for NVIDIA](https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z) and unpack it to a short path such as `C:\Studio`. The [official guide](https://docs.comfy.org/installation/comfyui_portable_windows) has pictures.
2. Install [Video2X](https://github.com/k4yt3x/video2x). It sharpens the picture and smooths the motion.
3. Set `comfy` and `video2x` in `config.json`.
4. Run `.venv\Scripts\python pc\fetch_models.py stills animate`. That gets these, about 70 GB:

| Model | Job | Page |
|---|---|---|
| Qwen Image Edit 2511 | Puts your character in a new scene | [model](https://huggingface.co/Comfy-Org/Qwen-Image-Edit_ComfyUI), [guide](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit-2511) |
| Qwen Image text encoder and VAE | Parts it needs | [model](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI) |
| Qwen Image Edit Lightning | Speeds up the stills to 4 steps | [model](https://huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning) |
| Wan 2.2 image to video, 14B | Turns a still into a 5-second shot | [model](https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged), [guide](https://docs.comfy.org/tutorials/video/wan/wan2_2) |
| Wan 2.1 text encoder | A part it needs | [model](https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged) |

## Lip sync (optional)

- **InfiniteTalk** follows a singing voice best. Add the [WanVideoWrapper](https://github.com/kijai/ComfyUI-WanVideoWrapper) and [KJNodes](https://github.com/kijai/ComfyUI-KJNodes) nodes to ComfyUI, then run `fetch_models.py lipsync`. Workflow: `pc/workflows/lipsync_infinitetalk.json`.
- **LTX-2.3** is much faster and good for short inserts. Read its [license](https://huggingface.co/Lightricks/LTX-2.3-fp8), then run `fetch_models.py ltx`. It also needs the Gemma 3 text encoder and the LTX-2.3 spatial upscaler. The [ComfyUI LTX guide](https://docs.comfy.org/tutorials/video/ltx/ltx-2-3) lists both.

## Other upscaler (optional)

[FlashVSR](https://github.com/OpenImagingLab/FlashVSR) upscales video in ComfyUI. The workflow here also needs [VideoHelperSuite](https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite).

## Sound

`setup.bat pc` installs these:

| Tool | Job |
|---|---|
| [audio-separator](https://github.com/nomadkaraoke/python-audio-separator) | Splits vocals, drums and music |
| [Pedalboard](https://github.com/spotify/pedalboard) | Effects and limiting |
| [Matchering](https://github.com/sergree/matchering) | Makes one track as loud and bright as another |
| [librosa](https://librosa.org/) | Tempo and beats |

Good extras: [Beat This!](https://github.com/CPJKU/beat_this) for sharper beat times and [All-In-One](https://github.com/mir-aidj/all-in-one) for song sections. All-In-One needs Linux, so use WSL on Windows.

## 3D and drawn motion

- [Blender](https://www.blender.org/download/) for real 3D. Set its path in `config.json`.
- A C compiler for the drawn clips and pop-out effect, such as [WinLibs](https://winlibs.com/) GCC. Put its `bin` folder on your PATH.
- Picture to 3D model: search "3D" in ComfyUI's template library. Feed it four clean views of your character: front, left, back, right.

## Motion graphics (optional)

[HyperFrames](https://github.com/heygen-com/hyperframes) turns a web page into a video on your own machine. You don't need an account for local renders.

## Start the runner

Double-click `pc\start_runners.bat`. Now any `.bat` dropped in `<work>\jobs\inbox` runs by itself, one at a time. Quick jobs that don't use the card go in `inbox2`.

A job file looks like this:

```bat
@echo off
cd /d C:\path\to\tio-studio
.venv\Scripts\python pc\animate.py C:\Studio\films\first\shots.json
```

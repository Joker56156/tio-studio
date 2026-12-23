# 2. Laptop setup

The laptop stays on, plugged in and online. Give it its own Windows account if you can.

## Install

1. [Python 3.12](https://www.python.org/downloads/windows/) with "Add python.exe to PATH" ticked, and [Git](https://git-scm.com/download/win).
2. A browser, signed in to the sites you use. Sign in yourself.
3. Your cloud drive's desktop app, such as [Google Drive for desktop](https://support.google.com/drive/answer/10838124), so shared files show up as a normal folder.
4. The [Claude desktop app](https://claude.com/download), and [Claude in Chrome](https://claude.ai/chrome) if you want Claude to work in your browser.
5. This repo: `git clone` it, open a terminal in the folder and run `setup.bat laptop`.

## Set your folders

Open `config.json` and set two paths:

- `shared`: a folder inside your cloud drive
- `downloads`: a folder just for renders. Point the browser's downloads at it, so the sorter never sees your other files.

## Add the tools to Claude

In the Claude desktop app, open Settings, then Developer, then Edit Config. Add this with your own path, then quit and reopen the app:

```json
{
  "mcpServers": {
    "studio": {
      "command": "C:/path/to/tio-studio/.venv/Scripts/python.exe",
      "args": ["C:/path/to/tio-studio/laptop/server.py"]
    }
  }
}
```

Start the sorter with `laptop\start_laptop.bat`. To start it with Windows, press Win+R, type `shell:startup` and put a shortcut to that file there.

Then ask Claude: *run the studio health check*.

## The tools

| Tool | What it does |
|---|---|
| `health` | Is the shared folder there, is the sorter running, what is waiting |
| `list_batch` | Shows the prompts in a batch file |
| `copy_prompt` | Puts one prompt on the clipboard, ready to paste |
| `expect_downloads` | Tells the sorter what is about to arrive, in order |
| `check_renders` | Reads the lettering in each picture and compares it with the prompt |
| `contact_sheet` | One picture of the whole batch, sized for a phone |
| `log_note` | Adds a line to the shared log |

Batch files go in `<shared>/prompts/<batch>.md`: a label line with a code, then the prompt in a fenced block. The top of `laptop/library.py` shows the format.

## Keep it awake

In Windows Settings, open System, then Power, and set sleep to Never while plugged in.

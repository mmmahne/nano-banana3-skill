<img src="assets/icon.svg" width="64" height="64" alt="">

# nano-banana3-skill

An agent skill for **Nano Banana 3** that sends every request the way the Gemini image studio at
[gemini.google.com/image](https://gemini.google.com/image) does: Images mode on, the native
aspect-ratio buttons, transparent PNGs, follow-up edits and cutouts from a reference. The agent
writes the prompt, runs one script, **looks at the result** and iterates. The skill also covers the
12 Nano Banana 3 capabilities from Google's docs and says how far each one goes on the web.

<p align="center">
  <img src="examples/workflow/1-generate.webp" width="30%" alt="Generated product shot of a banana-pattern mug">
  <img src="examples/workflow/2-follow-up-edit.webp" width="30%" alt="Follow-up edit: same scene, cobalt blue glaze">
  <img src="examples/workflow/3-cutout.webp" width="30%" alt="Cutout of the blue mug on a transparent background">
</p>
<p align="center"><sub>Generate (3:4) &rarr; follow-up edit with <code>--session</code> &rarr; cutout with <code>--ref --transparent</code>. Tested 2026-12-09.</sub></p>

> **Heads up.** This drives the **unofficial** Gemini web interface through
> [`gemini-webapi`](https://github.com/HanaokaYuzu/Gemini-API) with your own logged-in session.
> It is not the Gemini API, it can break when Google changes the site, and it spends your plan's
> daily credits (about 20 to 30 per image). Use it with your own account, within Google's terms.
> Not affiliated with Google.

## What changed from chat-based skills

Older Gemini-web skills send prompts as a normal chat from `gemini.google.com/app` and ask for the
aspect ratio in words. This skill copies what the `/image` page sends:

| | chat route (`/app`) | this skill (`/image`) |
|---|---|---|
| Image mode | the model decides whether to draw | `FEATURE_MODE_IMAGE_GENERATION` is set |
| Aspect ratio | "Aspect ratio: 16:9" in the prompt | the page's aspect-ratio option, exact 2K size (16:9 &rarr; 2720x1530) |
| Transparency | hit or miss | RGBA PNG when asked (`--transparent`) |
| Origin | `/app` | session and requests from `/image` |

How it was found, and how to fix it when Google changes the page:
[`references/web-protocol.md`](skills/nano-banana-3/references/web-protocol.md).

## Install

You need Python 3.10+ and a Google account that can use Nano Banana 3 at
[gemini.google.com/image](https://gemini.google.com/image).

```bash
git clone https://github.com/mmmahne/nano-banana3-skill.git
cd nano-banana3-skill
pip install -r requirements.txt
cp -r skills/nano-banana-3 ~/.claude/skills/        # Claude Code; use your agent's skills folder
```

Windows (PowerShell): `Copy-Item -Recurse skills\nano-banana-3 $HOME\.claude\skills\`.
Use `.claude/skills/` inside a project to keep it project-only. Start a new session afterwards.

### Sign in (cookies)

There is no API key. The script acts as your browser, so it needs your Google session cookies.
Gemini now wants the **full** Google cookie set (`SID`, `HSID`, `APISID`, ...), not only
`__Secure-1PSID`. Pick one of these:

- **Firefox (simplest):** sign in to gemini.google.com in Firefox and add `--browser firefox`.
- **Cookie file:** export all cookies of gemini.google.com with
  [Cookie-Editor](https://cookie-editor.com) (Export &rarr; JSON) to
  `~/.nano-banana-pro/cookies.json` (Windows: `C:\Users\<you>\.nano-banana-pro\cookies.json`).
- **Environment:** `GEMINI_1PSID` and `GEMINI_1PSIDTS` (often not enough any more).

Check it without spending credits:

```bash
python skills/nano-banana-3/scripts/nanobanana.py --quota
python skills/nano-banana-3/scripts/nanobanana.py --models
```

The cookies are a password for your Google account. The script keeps them in
`~/.nano-banana-pro/` (locked to your user), never prints them, and `.gitignore` blocks
cookie-like files. Never paste them in a chat, an issue or a screenshot. If they leak, sign out of
all sessions at [myaccount.google.com](https://myaccount.google.com).

## Use it

Ask your agent: *"make a 16:9 hero image of ..."*, *"cut the product out of this photo"*,
*"turn the mug blue, keep everything else"*. Or run the script yourself:

```bash
S=skills/nano-banana-3/scripts/nanobanana.py

python $S "a ceramic cat sleeping on a city highway at dawn, 24mm, low angle" -o out/cat.png --aspect 16:9
python $S --prompt-file examples/prompts/product-hero.json -o out/hero.png --aspect 16:9
python $S --prompt-file examples/prompts/sticker-pack-item.json -o out/sticker.png --aspect 1:1 --transparent
python $S "Keep everything the same, but make it night" -o out/cat_night.png --session cat   # after a run with --session cat
python $S "Segment and extract only the bottle onto a transparent background" -o out/cut.png --ref photo.jpg --transparent
```

| Option | What it does |
|---|---|
| `--aspect` | `1:1 9:16 3:4 4:3 16:9` native on /image (2K tier); other ratios go into the prompt |
| `--ref a.png` | reference or image to edit, repeatable (max 14) |
| `--transparent` | real RGBA PNG; the `INFO` line reports `alpha=yes/no` |
| `--session NAME` | continue the same conversation (multi-turn editing) |
| `--count N` | N variations as N separate requests |
| `--model` | default `gemini-4-hydrogen` (the /image default); `--models` lists yours; `auto` lets Gemini pick |
| `--surface app` | fall back to a plain chat request from /app |
| `--video` | short Veo clip (`.mp4` + `.jpg` thumbnail) |
| `--quota` / `--models` | read-only account checks |

Output is one item per line (`SURFACE`, `MODEL`, `SAVED`, `INFO`, `SESSION`, `QUOTA`,
`LIMIT_REACHED`). Exit codes: `0` ok, `1` no image or refused, `2` authentication, `3` missing
dependency, `4` daily limit reached, `5` timeout, `6` bad arguments.

Local helpers (free, no Gemini calls) live in `scripts/imgtools.py`: `info`, `preview` (alpha on a
checkerboard), `trim`, `mark` (red box on a copy), `mask` (binary mask for the API), `stack`
(composite layers) and `grid` (contact sheet).

## Nano Banana 3 guides

| Guide | Content |
|---|---|
| [`capabilities.md`](skills/nano-banana-3/references/capabilities.md) | the 12 capabilities (create, edit, extract, export) with commands, prompt wording and what is tested on the web |
| [`prompting.md`](skills/nano-banana-3/references/prompting.md) | Google's six best practices, generation and editing templates, transparency wording, review checklist |
| [`sizes.md`](skills/nano-banana-3/references/sizes.md) | what /image returns per ratio, the full 1K-8K resolution table, model list, API parameters |
| [`web-protocol.md`](skills/nano-banana-3/references/web-protocol.md) | how the /image request is built, field by field, and how to repair it |

Source for the capability guides: Google AI Studio's
[image generation docs](https://aistudio.google.com/docs/image-generation), read 2026-12-09.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| exit `2`, "Authentication failed" or the sign-in page | expired or incomplete cookies | `--browser firefox`, or export the full cookie set again |
| exit `3` | missing dependency | `pip install -r requirements.txt` |
| exit `4`, `LIMIT_REACHED` | daily credits are gone | wait for the reset time it prints |
| exit `5` or hangs | limit over, or Google is slow | `--quota`, retry later |
| exit `1`, "No image generated" | refusal or text-only answer | read the printed reply, rephrase |
| worked before, fails now | Google changed the web app | `pip install -U gemini-webapi`, try `--surface app`, see `web-protocol.md` |

## Layout

```text
skills/nano-banana-3/
  SKILL.md                  instructions for the agent
  scripts/nanobanana.py     generate and edit through gemini.google.com/image
  scripts/imgtools.py       local post-processing helpers (Pillow)
  references/               Nano Banana 3 guides and protocol notes
examples/
  prompts/                  JSON prompt specs
  workflow/                 images from the tested runs
```

## Credits

Inspired by [gustavo-henriq/nano-banana-pro-skill](https://github.com/gustavo-henriq/nano-banana-pro-skill),
which pioneered driving Gemini web from an agent. This repository is a separate rewrite; no code or
images from it are included. Built on [`gemini-webapi`](https://github.com/HanaokaYuzu/Gemini-API).

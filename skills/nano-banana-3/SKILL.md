---
name: nano-banana-3
description: Generate and edit images with Nano Banana 3 through the user's own Gemini web session, sent the way the image studio at gemini.google.com/image sends them (native aspect ratios, transparent PNGs, follow-up edits, cutouts from a reference). Use it when the user asks to create, generate, edit, recolor, restyle, cut out, or make a sticker, icon, poster, product shot, mockup, banner or any other visual asset that code or SVG cannot produce, and for short videos with --video. The agent writes the prompt, runs the script, looks at the result and iterates.
---

# Nano Banana 3 (gemini.google.com/image, driven by an agent)

You are the **art director**. Turn the request into a strong prompt, run the script, **look at the
result**, and decide whether to redo it. Every request is sent the way the Gemini image studio
(`gemini.google.com/image`) sends it: Images mode on, the aspect-ratio button set, and `/image` as
the origin.

Scripts live in this skill's base directory:

- `scripts/nanobanana.py` generates and edits (spends daily credits).
- `scripts/imgtools.py` provides local helpers: info, preview on a checkerboard, trim, mark, mask,
  stack, grid (free, needs Pillow).

Run them yourself from the shell, with `python -I`. Do not hand them to a sub-agent.

## Workflow

1. **Clarify only what changes the result**: final use, aspect ratio, style, exact text in the
   image, references, transparency. Each image costs about 20 to 30 credits of the daily meter.
2. **Write the prompt in English**, specific: subject, medium/style, composition and camera,
   lighting, palette (hex if the project has one), the purpose of the image, and what it should
   look like instead of "no X" (semantic negatives). Put text to render in double quotes.
   Templates are in `references/prompting.md`.
3. **Run it**:
   ```bash
   python -I "<skill-dir>/scripts/nanobanana.py" "<prompt>" -o assets/name.png --aspect 16:9
   python -I "<skill-dir>/scripts/nanobanana.py" --prompt-file spec.json -o assets/name.png --aspect 3:4 --ref pose.png --ref face.png
   ```
4. **Look at the result.** Open the `SAVED` path with your image-reading tool. Check composition,
   text spelling, hands and faces, reference fidelity, and edges on cutouts
   (`imgtools.py preview`). Tell the user plainly what is wrong.
5. **Iterate 2 or 3 times at most.** For a small fix, continue the conversation with `--session`
   ("Keep everything the same, but ..."), or pass the image with `--ref`. Then show the user.
6. Save assets inside the project (`assets/`, `public/`, `docs/`), never loose in the root. Use the
   `SAVED` path, because the script corrects the extension (photos are `.jpg`, transparent images `.png`).

## Options

| Option | Use |
|---|---|
| `--aspect` | `1:1`, `9:16`, `3:4`, `4:3`, `16:9` are native buttons on /image and come back at the 2K tier (e.g. 16:9 -> 2720x1530). `2:3 3:2 4:5 5:4 21:9 1:4 4:1 1:8 8:1` are only requested in the prompt. |
| `--ref img` | Reference or image to edit, repeatable, up to 14. Say what each one is for. |
| `--transparent` | Real RGBA PNG (sticker, icon, cutout). `INFO ... alpha=yes` confirms it. |
| `--session NAME` | Continue the same Gemini conversation (multi-turn edits). One image per turn. |
| `--count N` | N variations, sent as N separate requests (N times the credits). |
| `--model` | Default is the /image default (`gemini-4-hydrogen`, "Everyday help"). `--models` lists what the account has; `auto` lets Gemini pick. |
| `--surface app` | Send as a plain chat at /app instead of /image (fallback if image mode breaks). |
| `--video` | Short Veo clip (`.mp4` + `.jpg` thumbnail). Look at the thumbnail and tell the user you could only check that. Slower; retries on "high traffic". |
| `--quota` | Remaining daily credits; generates nothing. Run it before batches of more than about 6 images. |

## What Nano Banana 3 can do, and how to ask

Full guide with commands and prompt wording: **`references/capabilities.md`**. In short:

| Capability | On the web with this skill |
|---|---|
| Text to image | prompt (tested) |
| Reference mixing, up to 14 images (10 objects + 4 characters) | `--ref` repeated |
| Readable text in posters and ads | quote the text, describe the type |
| Follow-up edits | `--session` (tested) |
| Masked editing | no mask input on the web: name the single element to change, or send a marked copy (`imgtools.py mark`) |
| Native transparency | `--transparent` (tested, RGBA PNG) |
| Object cutouts | `--ref photo --transparent` + "segment and extract only the X" (tested) |
| Raster layers, depth maps | prompt only, one layer per request, untested |
| Layered SVG, 8K output, direct upscale | official API only; the web returns 2K. Say so instead of pretending. |

Tested recipe (product shot -> recolor -> cutout):
```bash
S="python -I <skill-dir>/scripts/nanobanana.py"
$S "Studio product photo of a ceramic mug with a hand-painted banana pattern, wooden table, soft window light" -o out/mug.png --aspect 3:4 --session mug
$S "Keep everything exactly the same, but change the glaze to glossy cobalt blue." -o out/mug_blue.png --session mug
$S "Segment and extract only the mug onto a transparent background, centered with even margins." -o out/mug_cut.png --ref out/mug_blue.jpg --transparent
python -I <skill-dir>/scripts/imgtools.py trim out/mug_cut.png -o assets/mug.png --pad 24
```

## Reading the output

| Line | Meaning | Do |
|---|---|---|
| `SURFACE image` | sent as the /image studio | - |
| `MODEL <name>` | model used | mention it if the user compares models |
| `SAVED <path>` | file written (real extension) | open it and review |
| `INFO <path> WxH FMT alpha=yes/no` | size, format, transparency | check the aspect ratio and alpha |
| `SESSION <name>` | conversation saved | reuse with `--session <name>` |
| `THUMB <path>` | video thumbnail | open it |
| `QUOTA n% left ...` | crossed 50/25/10/5% | tell the user in one sentence, continue |
| `LIMIT_REACHED ...` | daily credits are gone (exit 4) | stop; give the reset time; do not retry |
| `WARN ... no transparency` (stderr) | asked for alpha, got none | rephrase or do a cutout pass |

Exit codes: `0` ok, `1` no image or refused (read the reply it prints and rephrase), `2`
authentication, `3` missing dependency, `4` limit reached, `5` timeout (often the limit: run
`--quota`), `6` bad arguments. On `2` or `3`, bring the problem to the user; do not loop.

## Setup and credentials

```bash
pip install -r requirements.txt   # gemini-webapi, browser-cookie3, pillow
```

Authentication, first match wins:
1. `GEMINI_1PSID` / `GEMINI_1PSIDTS` environment variables.
2. `--browser firefox` (or chrome, edge, brave): reads the full Google cookie set of a profile
   signed in to gemini.google.com. Firefox is the most reliable.
3. `~/.nano-banana-pro/cookies.json` (or `$NANO_BANANA_HOME/cookies.json`): a full Cookie-Editor
   JSON export (needs `SID`, `HSID`, `APISID`, ...), or the two `__Secure-1PSID*` values.

Gemini now wants the **full** Google cookie set; the two `__Secure-1PSID*` cookies alone usually
get redirected to sign-in. "QUOTA unavailable" or a "you're signed out" reply means the session is
not authenticated.

**Never print, read aloud, log or commit cookie values**, and do not open the cookies file to look
at it. The script locks `~/.nano-banana-pro` to the current user.

## Limits and care

- This drives the **unofficial** web interface through `gemini-webapi`, not the Gemini API. It can
  break when Google changes the site (see `references/web-protocol.md` for how to fix it) and it
  spends the user's plan credits. No loops or large batches.
- Output is the 2K tier of the aspect ratio; 4K/8K and true upscaling are API-only.
- For vector logos, simple icons and diagrams, SVG or code is usually the better tool.
- Do not generate real people from photos without their consent, and respect Google's terms.

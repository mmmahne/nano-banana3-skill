# Nano Banana 3: the 12 capabilities, and how to get each one from the web

Source: Google AI Studio image-generation docs (`aistudio.google.com/docs/image-generation`,
read 2026-12-09), mapped onto what this skill can do through `gemini.google.com/image`.

Status legend for the web route (this skill):

- **Tested**: run end to end with `nanobanana.py` on 2026-12-09.
- **Prompt**: no switch for it on the web; you get it by asking in the prompt. Results vary.
- **API only**: the docs expose it as an API parameter that the web page does not send.
  Approximate it as described, or use the official API.

`S` below is `python -I "<skill-dir>/scripts/nanobanana.py"` and `T` is
`python -I "<skill-dir>/scripts/imgtools.py"`.

| # | Capability | Web status | How |
|---|---|---|---|
| 1 | Text to image | Tested | plain prompt |
| 2 | Reference mixing (up to 14 images) | Tested with 1 ref; 14 per docs | `--ref` repeated |
| 3 | Text rendering | Prompt | quote the text in the prompt |
| 4 | Follow-up edits | Tested | `--session NAME` |
| 5 | Masked editing | API only (web: semantic or marked copy) | describe the region, or `T mark` |
| 6 | Native transparency | Tested (RGBA PNG) | `--transparent` |
| 7 | Object cutouts | Tested | `--ref photo --transparent` + "segment and extract" |
| 8 | Raster layers (3-6 PNGs) | Prompt (untested) | ask for registered layers; API returns them natively |
| 9 | Depth maps | Prompt (untested) | depth-colour prompt below; API for metric decoding |
| 10 | Layered SVG | API only | ask for SVG code as text, or use the API |
| 11 | 8K output | API only (web returns the 2K tier) | API `image_size: "8K"` |
| 12 | Direct upscale | API only | API `image_config.task: "upscale"` |

---

## Create

### 1. Text to image

Turn a prompt into a new image. On the web the result comes back at the 2K tier of the chosen
aspect ratio (see `sizes.md`); with no `--aspect` the model picks one (it chose 4:3 in testing).

```bash
S "Photorealistic close-up of a ripe banana on a white ceramic plate, soft north-window daylight, top-down, 50mm" -o out/banana.png --aspect 1:1
```

Docs example prompt: *"Create a picture of a nano banana dish in a fancy restaurant with a Gemini theme"*.
The image page needs no "create an image of" prefix: the Images mode is already on.

### 2. Reference mixing (up to 14 images)

Combine objects, characters and a style from several images. Limits from the docs:

| Model | Objects | Characters | Style refs | Total |
|---|---|---|---|---|
| Nano Banana 3 | up to 10 | up to 4 | n/a | 14 |
| Nano Banana Pro (gemini-3-pro-image) | up to 6 | up to 5 | up to 3 | 14 |

```bash
S "An office group photo of these people, they are making funny faces. Image 1-4 are the people; keep their faces exactly." \
  -o out/group.png --aspect 4:3 --ref p1.jpg --ref p2.jpg --ref p3.jpg --ref p4.jpg
```

Tips:
- Say what every image is for: "image 1 is the pose only, do not copy the person; image 2 is the face".
- Give each generation only the references it needs. Extra references bleed into the result.
- The script refuses more than 14 references.

### 3. Text rendering

Readable headlines inside posters, ads, labels and logos. Docs template:

> Create a [image type] for [brand/concept] with the text "[text to render]" in a [font style].
> The design should be [style], with a [color scheme].

```bash
S 'A modern, minimalist logo for a coffee shop called "The Daily Grind". Clean, bold sans-serif text, black and white, inside a circle, with a coffee bean worked cleverly into the design.' -o out/logo.png --aspect 1:1
```

Tips:
- Put the exact text in double quotes and keep it short. Spell out casing.
- Describe the type ("condensed bold sans-serif", "hand-lettered script") instead of naming a font.
- For long copy, write the text first, then ask for the image that contains it (docs advice).
- Check every letter when you review the result; text errors are the most common defect.

---

## Edit

### 4. Follow-up edits (multi-turn)

Refine the same image across several prompts. The docs call multi-turn editing *the recommended
way to iterate*. `--session NAME` keeps the Gemini conversation and continues it on the next run.

```bash
S "A ceramic mug with a hand-painted banana pattern on a wooden cafe table, morning window light" -o out/mug.png --aspect 3:4 --session mug
S "Keep everything exactly the same, but change the glaze to glossy cobalt blue. The banana pattern stays." -o out/mug_blue.png --session mug
```

Tested: the second image kept the framing, table, spoon and light and only changed the glaze
(`examples/workflow/1-generate.webp` -> `2-follow-up-edit.webp`).

Tips:
- One small change per turn. Start with "Keep everything the same, but ...".
- Sessions live in `~/.nano-banana-pro/sessions/NAME.json`; a new name starts a new conversation.
- For a fix without history, pass the image with `--ref` and ask only for the change.

### 5. Masked editing

Docs: change only the area you mark. The API takes a base image plus a white-on-black PNG mask
(`reference_type: "mask"`), edits only white pixels, needs PNG, the same size as the
EXIF-corrected base, at least one white pixel, base between 512x512 and the 2K budget, and an
aspect ratio of at most 8:1.

The web page has no mask input. Two ways to get close:

1. **Semantic mask** (prompt only): name the one element to change and say that everything else
   stays identical: *"Change only the mug on the left into matte terracotta; keep every other
   pixel, the lighting and the framing exactly the same."*
2. **Marked copy** (two references): draw a box on a copy and send both.
   ```bash
   T mark photo.jpg -o marked.png --box 820,640,400,380
   S "Image 1 is the clean photo. Image 2 is the same photo with a red box. Replace only the object inside the red box with a matte terracotta mug with a carved leaf pattern, matching the lighting. Return image 1 edited, with no red box." \
     -o out/edit.png --ref photo.jpg --ref marked.png
   ```
For API users, `T mask photo.jpg -o mask.png --box x,y,w,h` writes a valid binary mask.

### 6. Native transparency

Generate PNGs with a real alpha channel. **Tested on the web:** a sticker prompt returned a
2048x2048 RGBA PNG with alpha from 0 to 255. `--transparent` adds the right wording and reports
`alpha=yes|no` on the `INFO` line.

```bash
S "A glossy cartoon banana sticker with a thick clean outline, isolated on a transparent background" -o out/sticker.png --aspect 1:1 --transparent
T preview out/sticker.png -o out/sticker_check.jpg   # look at it on a checkerboard
```

Prompt rules from the docs:
- Say "isolated on a transparent background". Never mention "checkerboard".
- Avoid "white background", "black background" or "solid background": mixed cues leave fringes.
- Ask for "zero white outline, zero outer glow, zero drop shadow" when you want clean edges.
- For glass, smoke or soft shadows, describe the material and its partial transparency.
- Treat alpha below 16 as empty when trimming or slicing (`T trim` does this).

API: `response_format.background` = `"transparent"` (forces RGBA PNG; JPEG is a 400 error),
`"opaque"`, or `"auto"`.

---

## Extract

### 7. Object cutouts (segmentation)

Isolate a subject on a transparent canvas, keeping hair, fur, foliage and glass edges.
**Tested on the web** with a reference photo:

```bash
S "Segment and extract only the mug from this photo onto a transparent background. Center it with even transparent margins and keep every fine detail of the painted pattern." \
  -o out/mug_cutout.png --ref out/mug_blue.jpg --transparent
T trim out/mug_cutout.png -o out/mug_cutout_trim.png --pad 24
```

Placement variants from the docs:
- *Canvas-aligned* (to composite back onto the original): "keep the object at its original canvas
  position, scale, lighting and edge detail".
- *Centered* (catalog, icons): "center the isolated object on the canvas with even transparent
  margins and preserve all fine details".
- *Several objects*: name each one; the API returns one cutout per object, in order. On the web,
  ask for one object per request.
- *Crowded scene*: send the clean photo and a marked copy (`T mark`), and ask for the marked
  object from image 1 without the markup. This keeps red pixels off the edges.

### 8. Raster layers (layer decomposition)

API: one request returns 3 to 6 full-canvas RGBA PNG layers. Layer 0 is the background with the
foreground removed and filled in; layers 1..N are the named elements at their original position.

On the web there is no layer switch. One request returns one image, so ask for one layer per run
(untested; results vary):

```bash
S "From this image, output only the background with the person and the bicycle removed and the area filled in naturally. Same framing and size." -o out/layer0.png --ref scene.jpg
S "From this image, output only the person on a full-canvas transparent layer at their exact original position and scale." -o out/layer1.png --ref scene.jpg --transparent
T stack out/layer0.png out/layer1.png -o out/recomposed.png
```

Tips from the docs: name every foreground element instead of "split into layers"; match the source
aspect ratio; layer 0 is regenerated, so pixels outside the subjects can shift; keep editable text
out of the layers and add it as vector or HTML on top.

### 9. Depth maps

API: per-pixel metric depth as a colour gradient, black at 0 m to white at infinity, returned as a
lossless PNG and decoded to metres with the Gemini cookbook code. The docs prompt uses this scale:

| m | 0 | 0.38 | 0.80 | 1.28 | 1.83 | 2.47 | 3.23 | 4.14 | 5.28 | 6.73 | 8.71 | 11.6 | 16.5 | 27.4 | 50 | inf |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| colour | black | dark red | red | orange | yellow | yellow-green | green | aquamarine | cyan | sky blue | blue | violet | magenta | pink | pale pink | white |

Web (prompt, untested; treat it as a visual depth map, not a measurement):

```bash
S "Convert this photo into a monocular metric depth map. Encode distance as a smooth rainbow gradient: 0 m black, 0.8 m red, 1.8 m yellow, 3.2 m green, 5.3 m cyan, 8.7 m blue, 16.5 m magenta, 50 m pale pink, infinity white. No original colours, textures or shadows. Ignore glass and show the depth behind it." \
  -o out/depth.png --ref room.jpg
```

---

## Export

### 10. Layered SVG

API only: `generation_config.image_config.task = "svg_layering"` returns a self-contained SVG with
`<text>` and `<g>` groups plus a PNG preview (single turn, no tools). The web image page does not
offer it. Options: ask Gemini chat to write SVG code (a different, text-model result), or use the
API. For logos and icons, hand-written SVG is often the better tool anyway.

### 11. 8K generation

API: `response_format.image_size` = `"1K"`, `"2K"`, `"4K"` or `"8K"` (uppercase K; 8K is Nano
Banana 3 only, v1beta, timeout 300 s or more). **The web page returns the 2K tier** (tested:
16:9 -> 2720x1530, 9:16 -> 1530x2720, 3:4 -> 1752x2336, 1:1 -> 2048x2048). See `sizes.md`.

### 12. Direct upscale

API: `image_config.task = "upscale"` enlarges 1 to 14 images while keeping the composition. Rules:
image only (any text is a 400), no `aspect_ratio`, each side 16 to 16,384 px, at most 8192x8192
total, ratio between 1:8 and 8:1; 8K needs a 2K-tier input, so upscale small images to 2K first.
The web page has no upscale task. A prompt such as "upscale this image, keep the composition" with
`--ref` produces a new 2K render, not a faithful upscale.

---

## Recipe from the tweet: product shot -> recolor -> cutout

```bash
S "Studio product photo of a ceramic mug with a hand-painted banana pattern on a wooden table, soft window light" -o out/mug.png --aspect 3:4 --session mug
S "Keep everything exactly the same, but change the glaze to glossy cobalt blue." -o out/mug_blue.png --session mug
S "Segment and extract only the mug onto a transparent background, centered with even margins." -o out/mug_cutout.png --ref out/mug_blue.jpg --transparent
T trim out/mug_cutout.png -o assets/mug.png --pad 24
```

Tested end to end on 2026-12-09. The results are in `examples/workflow/`. Use `SAVED` for the real
file names: the script corrects extensions, and photos come back as `.jpg`.

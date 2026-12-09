# Aspect ratios and output sizes

## What the web image page gives you

`gemini.google.com/image` has five aspect-ratio buttons, and `--aspect` sends the same choice:

| `--aspect` | Web result (tested 2026-12-09) |
|---|---|
| 1:1 | 2048x2048 |
| 9:16 | 1530x2720 |
| 3:4 | 1752x2336 |
| 4:3 | 2336x1752 (also what the model picked with no `--aspect`) |
| 16:9 | 2720x1530 |

These match the 2K tier of Nano Banana 3 below. Photos come back as JPEG and transparent images
as PNG, and the script names the file after its real format.

Other ratios (1:4, 1:8, 2:3, 3:2, 4:1, 4:5, 5:4, 8:1, 21:9) have no button. The script adds them
to the prompt, so the output may not follow them exactly.

## Nano Banana 3 resolution table (API, from the docs)

`image_size` is `"1K"`, `"2K"`, `"4K"` or `"8K"` (uppercase K). Resolution tiers are defined by
pixel area, not by UHD names. Tokens per image: 1120 (1K), 1680 (2K), 3780 (4K), 11340 (8K).

| Ratio | 1K | 2K | 4K | 8K |
|---|---|---|---|---|
| 1:1 | 1024x1024 | 2048x2048 | 4096x4096 | 8192x8192 |
| 1:4 | 512x2048 | 1024x4096 | 2048x8192 | 4096x16384 |
| 1:8 | 352x2816 | 704x5632 | 1408x11264 | 2816x22528 |
| 2:3 | 832x1248 | 1664x2496 | 3328x4992 | 6656x9984 |
| 3:2 | 1248x832 | 2496x1664 | 4992x3328 | 9984x6656 |
| 3:4 | 864x1152 | 1752x2336 | 3504x4672 | 7008x9344 |
| 4:1 | 2048x512 | 4096x1024 | 8192x2048 | 16384x4096 |
| 4:3 | 1152x864 | 2336x1752 | 4672x3504 | 9344x7008 |
| 4:5 | 895x1120 | 1817x2272 | 3634x4544 | 7268x9088 |
| 5:4 | 1120x895 | 2272x1817 | 4544x3634 | 9088x7268 |
| 8:1 | 2816x352 | 5632x704 | 11264x1408 | 22528x2816 |
| 9:16 | 756x1344 | 1530x2720 | 3060x5440 | 6120x10880 |
| 16:9 | 1344x756 | 2720x1530 | 5440x3060 | 10880x6120 |
| 21:9 | 1493x640 | 3061x1312 | 6122x2624 | 12244x5248 |

Defaults (API): the output matches the input image's size, or 1:1 when there is no input.

## Other models (API)

| Model id | Name | Sizes | Notes |
|---|---|---|---|
| `gemini-nano-banana-3` | Nano Banana 3 | 1K, 2K, 4K, 8K | alpha, layers, segmentation, depth, SVG, upscale; thinking minimal/medium/high |
| `gemini-nano-banana-2.1` | Nano Banana 2.1 | 1K, 2K, 4K | Flash-level speed and cost; 1:4, 4:1, 1:8, 8:1 |
| `gemini-3.1-flash-lite-image` | Nano Banana 2 Lite | | fastest and cheapest; weak at multi-reference and multi-turn |
| `gemini-3.1-flash-image` | Nano Banana 2 | 0.5K, 1K, 2K, 4K | only model with 512px |
| `gemini-3-pro-image` | Nano Banana Pro | 1K, 2K, 4K | thinking, brand consistency, text; 3 style references |
| `gemini-2.5-flash-image` | Nano Banana (legacy) | 1K | migrate to Nano Banana 2 Lite |

## API parameters, for reference

```jsonc
{
  "model": "gemini-nano-banana-3",
  "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": "16:9",
                      "image_size": "4K", "background": "transparent"},
  "generation_config": {"thinking_level": "high", "image_config": {"task": "upscale"}}
}
```

- `background`: `auto` (default), `transparent` (RGBA PNG only), `opaque`.
- `thinking_level` on Nano Banana 3: `minimal`, `medium` (default), `high`. Use high for dense
  layouts, multi-object segmentation and layer splits.
- `image_config.task`: `upscale` or `svg_layering`.
- Do not set `max_output_tokens`; `temperature` and `top_p` are deprecated on Nano Banana 3.
- Long jobs (4K/8K, layers at high thinking) can take minutes: use a timeout of 300 s or more.

# How the script talks to gemini.google.com/image (maintenance notes)

Read this when the script breaks after a Gemini web update. Everything here was reverse-engineered
from the web bundle of build `boq_gemini-web-uiserver_20261208.07_p0` and checked with live requests
on 2026-12-09. Nothing in it is a public contract.

## The page

`/image` and `/images` serve the same single-page app as `/app`. The client-side route opens the
image studio: a template gallery (Featured, Restyle, Design, Visualize, Creators, Animate), the
composer with the **Images** chip selected, a model picker (Auto / Hydrogen "Everyday help" /
Neon "Deeper analysis", plus a thinking-level submenu), and two option menus: **Aspect ratio**
(1:1, 9:16, 3:4, 4:3, 16:9) and **Format** (Image, GIF).

Headless Chromium can open the page but cannot send prompts (the send click is dropped), so the
script talks HTTP through `gemini-webapi` instead of driving a browser.

## The request

Generation uses the same RPC as chat: `POST /_/BardChatUi/data/assistant.lamda.BardFrontendService/StreamGenerate`
(rpc id `RxAFq`, request message `assistant.lamda` `_.pz`). The form field `f.req` is
`[null, "<json of the inner request list>"]`. JSPB field N is at index N-1 of the list.

What the image page sets, and what `SurfacePatch.shape()` writes:

| Where (index) | Field | Value | Meaning |
|---|---|---|---|
| `inner[49]` | 50 | `14` | `FeatureMode.FEATURE_MODE_IMAGE_GENERATION` (Deep Research is `1`, video `11`, music `21`) |
| `inner[55]` | 56 | `[[aspect_option, 65]]` | composer option ids (below) |
| `inner[0][9][6][1]` | message 10 -> 7 -> 2 | `[null, "16:9", 2, 1]` | image options: aspect string, format enum, count |
| header `Referer` | | `https://gemini.google.com/image` | origin page |

The session is also opened from `/image` (the `INIT` GET) instead of `/app`.

Composer option ids (the `GCe`, `HCe` and `ICe` maps in the bundle):

| Option | Id | Enum written into the message |
|---|---|---|
| Aspect 9:16 / 3:4 / 1:1 / 4:3 / 16:9 | 59 / 60 / 61 / 62 / 63 | the ratio string |
| Format GIF | 64 | 1 |
| Format Image | 65 | 2 |
| Count 1..10 | 70..79 | 1..10 (the server still returned one image) |

Observed behaviour:

- `format = 1` makes Gemini answer "Your GIF is ready!" with an animation that `gemini-webapi` does
  not parse. The script always sends `2` (Image).
- Feature mode 14 combined with the GIF format made the model claim it had no image tool. With
  format 2 everything worked.
- The count option did not produce more images, so `--count` sends separate requests.
- Replies carry `_1132 <StyleElicitation />`-style placeholders in the text. The script strips
  them when it prints a refusal.

## Credits

The account reported 2400 daily credits (Pro). Nine generation requests during testing used about
236 credits, roughly 25 per image. `--quota` reads the meter without generating anything.

## When it breaks

1. `pip install -U gemini-webapi`, then try `--surface app`. If chat works but image mode does not,
   the image fields moved.
2. Open `gemini.google.com/image` in a normal browser with DevTools > Network, send a prompt, and
   copy the `StreamGenerate` request's `f.req`. Compare index 49, index 55 and `inner[0][9]`
   with the table above, then update the constants at the top of `nanobanana.py`.
3. In the JS bundle, search for `FEATURE_MODE_IMAGE_GENERATION`, `"9:16"` (the aspect map) and
   `BardFrontendService/StreamGenerate` to find the current values.

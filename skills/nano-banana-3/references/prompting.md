# Prompting Nano Banana 3

Distilled from the Google AI Studio image-generation docs ("Best practices" and "Prompting guide"),
plus what held up in testing through the web app.

## Six rules from the docs

1. **Be hyper-specific.** Name materials, finishes, details and features instead of generic words.
   "Ornate elven plate armor etched with silver leaf" beats "fantasy armor".
2. **Give context and intent.** Say what the image is for ("hero image for a minimalist skincare
   landing page"). The model adjusts style and composition to the purpose.
3. **Iterate and refine.** Make small conversational changes (`--session`) instead of rewriting.
4. **Use step-by-step instructions** for complex scenes: background first, then the subject, then
   the details.
5. **Use semantic negative prompts.** Describe the wanted scene positively: "an empty, deserted
   street with no signs of traffic" works better than "no cars".
6. **Control the camera.** Use shot and lens language: wide-angle, macro, low-angle, 85mm portrait,
   Dutch angle, top-down.

## What also helped through the web app

- **Numbers beat adjectives for framing**: "lens about 30 cm from the face", "12mm fisheye",
  "the product fills 60 percent of the frame height".
- **JSON specs** for busy scenes (format, camera, subject, wardrobe, background, lighting,
  negative). Save them to a file and pass `--prompt-file`. The script wraps JSON with an
  instruction to return only the image.
- **One job per reference**, said out loud: "image 1 is the pose only; image 2 is the face".
- **Pass a pose as an image.** Describing a pose in words is weak.
- **Keep it focused.** Very long prompts sometimes come back as text instead of an image.
- **Hex colours work** when the project has a palette ("background #1F3A5F").

## Templates

### Generation

| Goal | Template |
|---|---|
| Photorealistic scene | A photorealistic [shot type] of [subject], [action or expression], set in [environment]. Lit by [lighting], creating a [mood] atmosphere. Shot on [camera/lens], emphasizing [textures/details]. |
| Sticker / illustration | A [style] sticker of a [subject], featuring [key traits] and a [colour palette]. [Line style] and [shading style]. Isolated on a transparent background. (`--transparent`) |
| Text in an image | Create a [image type] for [brand/concept] with the text "[text]" in a [font style]. The design should be [style], with a [colour scheme]. |
| Product mockup | A high-resolution, studio-lit product photograph of a [product] on a [surface/background]. Lighting: [setup, e.g. three-point softbox] to [purpose]. Camera angle: [angle] to showcase [feature]. Ultra-realistic, sharp focus on [detail]. |
| Minimalist / negative space | A minimalist composition featuring a single [subject] positioned in the [bottom-right/top-left] of the frame. The background is a vast, empty [colour] canvas, leaving significant negative space for text. Soft, subtle lighting. |
| Sequential art | Make a 3 panel comic in a [style]. Put the character in a [type of scene]. |

### Editing (pass the image with `--ref`, or continue with `--session`)

| Goal | Template |
|---|---|
| Add / remove / modify | Using the provided image of [subject], please [add/remove/modify] [element] to/from the scene. Ensure the change is [how it should integrate]. |
| Semantic inpainting | Using the provided image, change only the [specific element] to [new element/description]. Keep everything else exactly the same, preserving the original style, lighting and composition. |
| Style transfer | Transform the provided photograph of [subject] into the artistic style of [artist/art style]. Preserve the original composition but render it with [stylistic elements]. |
| Multi-image composition | Create a new image by combining the elements from the provided images. Take the [element from image 1] and place it with/on the [element from image 2]. The final image should be a [description]. |
| Detail preservation | Using the provided images, place [element from image 2] onto [element from image 1]. Keep the features of [element from image 1] completely unchanged. The added element should [integration]. |
| Sketch to photo | Turn this rough [medium] sketch of a [subject] into a [style] photo. Keep the [features] from the sketch but add [details/materials]. |
| Character consistency | A studio portrait of [person] against [background], [looking forward / in profile]. (Repeat with earlier results as references for 360-degree views.) |

## Transparency wording

- Say "isolated on a transparent background"; never mention a checkerboard.
- Do not combine it with "white background" or "solid background".
- Add "zero white outline, zero outer glow, zero drop shadow" for crisp sticker and icon edges.
- For glass and smoke, describe the partial transparency of the material.

## Review checklist (look at every result)

- Does it answer the request: subject, framing, aspect ratio, style?
- Text: every letter correct, nothing extra?
- Hands, fingers, faces, eyes: anatomy and symmetry?
- References: right face, right product details, nothing leaked from the wrong reference?
- Cutouts: open `imgtools.py preview` and check the edges for fringes and holes.
- Watermark: every image carries an invisible SynthID watermark (docs); that is expected.

## Limits worth knowing (docs)

- Best languages: EN, ar-EG, de-DE, es-MX, fr-FR, hi-IN, id-ID, it-IT, ja-JP, ko-KR, pt-BR, ru-RU,
  ua-UA, vi-VN, zh-CN. English prompts are the safest.
- The model may not return exactly the number of images you ask for.
- Search grounding does not use real-world images of people from the web.

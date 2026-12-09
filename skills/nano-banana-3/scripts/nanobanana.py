#!/usr/bin/env python3
"""Nano Banana 3 from the Gemini web app's image studio (gemini.google.com/image).

Drives your own logged-in Gemini web session through the unofficial `gemini-webapi`
library. It is NOT the official Gemini API and it spends your plan's daily credits.

Every generation is sent the way the /image page sends it: Images feature mode,
native aspect-ratio and image-count options, and the /image page as the origin.
Use `--surface app` to fall back to a plain chat request (gemini.google.com/app).

Usage:
  nanobanana.py "<prompt>" -o out/name.png [--aspect 16:9] [--count 2] [--ref a.png ...]
  nanobanana.py --prompt-file spec.json -o out/name.png --aspect 3:4 --ref pose.png
  nanobanana.py "<edit>" -o out/v2.png --session hero          # follow-up edit of the last turn
  nanobanana.py "<prompt>" -o out/clip.mp4 --video             # short Veo clip (chat surface)
  nanobanana.py --quota | --models

Credentials (first match wins):
  1. GEMINI_1PSID / GEMINI_1PSIDTS environment variables
  2. --browser firefox|chrome|edge|brave   (full Google cookie set via browser-cookie3)
  3. $NANO_BANANA_HOME/cookies.json, default ~/.nano-banana-pro/cookies.json
     (a Cookie-Editor JSON export, or {"__Secure-1PSID": "...", "__Secure-1PSIDTS": "..."})

Stdout, one item per line:
  SURFACE <image|app>       where the request was sent from
  MODEL <name>              model that answered
  SAVED <path>              one line per file; the extension matches the real format
  INFO <path> <W>x<H> <FMT> alpha=<yes|no>
  THUMB <path>              video thumbnail (only with --video)
  SESSION <name>            conversation saved for --session follow-ups
  QUOTA <text>              when 50/25/10/5 percent of the daily credits is crossed
  LIMIT_REACHED <text>      daily limit is over (exit 4)

Exit codes: 0 ok, 1 no image / refused, 2 authentication, 3 missing dependency,
            4 usage limit reached, 5 timeout, 6 bad arguments.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import struct
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

HOME_DIR = Path(os.environ.get("NANO_BANANA_HOME", Path.home() / ".nano-banana-pro")).expanduser()
COOKIE_FILE = HOME_DIR / "cookies.json"
STATE_FILE = HOME_DIR / "quota_state.json"
SESSIONS_DIR = HOME_DIR / "sessions"
# gemini-webapi caches refreshed cookies; keep that cache in our private folder, not in /tmp.
os.environ.setdefault("GEMINI_COOKIE_PATH", str(HOME_DIR / "cache"))

SURFACES = {
    "image": "https://gemini.google.com/image",
    "app": "https://gemini.google.com/app",
}

# --- How the /image page builds its StreamGenerate request (Gemini web build 2026-12-08) ---
# Request field 50 (index 49) is the FeatureMode enum; FEATURE_MODE_IMAGE_GENERATION = 14.
FEATURE_MODE_IMAGES = 14
# Request field 56 (index 55) carries the composer option ids the user picked.
ASPECT_OPTION = {"1:1": 61, "9:16": 59, "3:4": 60, "4:3": 62, "16:9": 63}
FORMAT_OPTION = {"gif": (64, 1), "image": (65, 2)}  # option id, enum value (1 returns a GIF)
# The same choices are also written into the message: message[9][6][1] = [None, aspect, format, 1].
# The web bundle also knows count options (70..79) but the server still returns one image per
# request (tested 2026-12-09), so --count sends separate requests instead.
NATIVE_ASPECTS = tuple(ASPECT_OPTION)
# Ratios the model knows (from the Nano Banana 3 docs) but the web composer has no button for.
PROMPT_ONLY_ASPECTS = ("1:4", "1:8", "2:3", "3:2", "4:1", "4:5", "5:4", "8:1", "21:9")

THRESHOLDS = (50, 25, 10, 5)
PRO_ACTION, FLASH_ACTION = 4, 11
PREFERRED_MODELS = ("hydrogen",)  # the /image page's default picker entry ("Everyday help")
VIDEO_FALLBACK_MODEL_HINTS = ("flash-lite", "flash", "hydrogen")

EXIT_OK, EXIT_NO_IMAGE, EXIT_AUTH, EXIT_DEP, EXIT_LIMIT, EXIT_TIMEOUT, EXIT_ARGS = 0, 1, 2, 3, 4, 5, 6


def fail(code: int, message: str) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


# --------------------------------------------------------------------------- private folder
def harden_home() -> None:
    """Restrict ~/.nano-banana-pro to the current user once (cookies live there)."""
    marker = HOME_DIR / ".hardened"
    try:
        (HOME_DIR / "cache").mkdir(parents=True, exist_ok=True)
        if marker.exists():
            return
        if os.name == "nt":
            user = os.environ.get("USERNAME")
            if user:
                subprocess.run(["icacls", str(HOME_DIR), "/inheritance:r", "/grant:r", f"{user}:(OI)(CI)F"],
                               capture_output=True, check=True, timeout=30)
                for child in HOME_DIR.iterdir():
                    subprocess.run(["icacls", str(child), "/reset", "/T", "/C"],
                                   capture_output=True, check=True, timeout=30)
        else:
            for p in [HOME_DIR, *HOME_DIR.rglob("*")]:
                os.chmod(p, 0o700 if p.is_dir() else 0o600)
        marker.write_text("permissions restricted to the current user\n", encoding="utf-8")
    except Exception as e:  # never block a generation because of this
        print(f"Warning: could not restrict {HOME_DIR} ({type(e).__name__}); "
              "do it yourself (chmod -R go-rwx).", file=sys.stderr)


# --------------------------------------------------------------------------- credentials
class Credentials:
    def __init__(self) -> None:
        self.psid: str | None = None
        self.psidts: str | None = None
        self.full: list[tuple[str, str, str]] = []  # (domain, name, value)

    def keep(self, domain: str | None, name: str | None, value: str | None) -> None:
        if domain and "google.com" in domain and name and value is not None:
            self.full.append((domain, name, value))


def load_credentials(browser: str | None) -> Credentials:
    creds = Credentials()
    if os.environ.get("GEMINI_1PSID"):
        creds.psid, creds.psidts = os.environ["GEMINI_1PSID"], os.environ.get("GEMINI_1PSIDTS")
        return creds

    if browser:
        try:
            import browser_cookie3
        except ImportError:
            fail(EXIT_DEP, "browser-cookie3 is missing: pip install browser-cookie3")
        loader = getattr(browser_cookie3, browser, None)
        if loader is None:
            fail(EXIT_ARGS, f"Unknown browser: {browser}")
        try:
            jar = list(loader(domain_name="google.com"))
        except Exception as e:
            fail(EXIT_AUTH, f"Could not read {browser} cookies ({type(e).__name__}). "
                            "Use a cookies file or environment variables.")
        for c in jar:
            creds.keep(c.domain, c.name, c.value)
        names = {c.name: c.value for c in jar}
        if names.get("__Secure-1PSID"):
            creds.psid, creds.psidts = names["__Secure-1PSID"], names.get("__Secure-1PSIDTS")
            return creds
        creds.full.clear()
        print(f"No Google session in {browser}: sign in to gemini.google.com there first.", file=sys.stderr)

    if COOKIE_FILE.exists():
        data = json.loads(COOKIE_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(data, list):  # Cookie-Editor export
            for c in data:
                creds.keep(c.get("domain"), c.get("name"), c.get("value"))
            data = {n: v for _, n, v in creds.full}
        if data.get("__Secure-1PSID"):
            creds.psid, creds.psidts = data["__Secure-1PSID"], data.get("__Secure-1PSIDTS")
            if len(creds.full) < 3:
                print("Warning: only __Secure-1PSID/1PSIDTS found. Gemini now wants the full Google "
                      "cookie set (SID, HSID, APISID, ...): use --browser firefox or a full "
                      "Cookie-Editor export.", file=sys.stderr)
            return creds

    fail(EXIT_AUTH, f"No credentials. Set GEMINI_1PSID/GEMINI_1PSIDTS, create {COOKIE_FILE}, "
                    "or pass --browser firefox.")
    return creds  # unreachable


# --------------------------------------------------------------------------- /image request shaping
class SurfacePatch:
    """Rewrites gemini-webapi's StreamGenerate request so it matches the chosen web surface."""

    def __init__(self) -> None:
        self.surface = "image"
        self.aspect: str | None = None
        self.active = False

    def install(self, gemini_webapi_module) -> None:
        import orjson
        from curl_cffi.requests import AsyncSession
        import importlib
        gat = importlib.import_module("gemini_webapi.utils.get_access_token")

        patch = self
        surface_url = SURFACES[self.surface]

        # 1) Open the session from the surface page instead of /app.
        class _Endpoint:
            pass
        for member in gat.Endpoint:
            setattr(_Endpoint, member.name, member.value)
        _Endpoint.INIT = surface_url
        gat.Endpoint = _Endpoint

        # 2) Shape every StreamGenerate call while a generation is active.
        if getattr(AsyncSession, "_nb3_patched", False):
            return
        original_stream = AsyncSession.stream

        def stream(self, method, url, *args, **kwargs):
            if patch.active and "StreamGenerate" in str(url):
                headers = dict(kwargs.get("headers") or {})
                headers["Referer"] = surface_url
                kwargs["headers"] = headers
                if patch.surface == "image":
                    data = dict(kwargs.get("data") or {})
                    outer = orjson.loads(data["f.req"])
                    inner = orjson.loads(outer[1])
                    patch.shape(inner)
                    outer[1] = orjson.dumps(inner).decode()
                    data["f.req"] = orjson.dumps(outer).decode()
                    kwargs["data"] = data
            return original_stream(self, method, url, *args, **kwargs)

        AsyncSession.stream = stream
        AsyncSession._nb3_patched = True

    def shape(self, inner: list) -> None:
        while len(inner) < 56:
            inner.append(None)
        inner[49] = FEATURE_MODE_IMAGES
        fmt_option, fmt_value = FORMAT_OPTION["image"]
        options = [fmt_option]
        if self.aspect in ASPECT_OPTION:
            options.insert(0, ASPECT_OPTION[self.aspect])
        inner[55] = [options]
        message = inner[0]
        while len(message) < 10:
            message.append(None)
        extras = message[9] if isinstance(message[9], list) else []
        while len(extras) < 7:
            extras.append(None)
        native_aspect = self.aspect if self.aspect in ASPECT_OPTION else None
        extras[6] = [None, [None, native_aspect, fmt_value, 1]]
        message[9] = extras


PATCH = SurfacePatch()


# --------------------------------------------------------------------------- prompt
def read_text(path: str) -> str:
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig").strip()
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace").strip()


def build_prompt(args) -> str:
    if args.prompt_file:
        prompt = read_text(args.prompt_file)
    elif args.prompt:
        prompt = args.prompt
    else:
        fail(EXIT_ARGS, "Give a prompt or --prompt-file.")
    kind = "video" if args.video else "image"
    if prompt.lstrip().startswith(("{", "[")):
        prompt = (f"Generate the {kind} now. Return only the finished {kind}: no text, no explanation, "
                  f"no rewritten prompt. Follow this JSON specification exactly:\n{prompt}")
    elif args.video and not re.match(r"(?i)\s*(create|generate|make)\b", prompt):
        prompt = f"Create a video of: {prompt}"
    elif args.surface == "app" and not args.video and not re.match(r"(?i)\s*(create|generate|make|edit|change|turn|remove|add|replace)\b", prompt):
        prompt = f"Create an image of: {prompt}"
    if args.transparent:
        prompt += ("\nOutput a PNG with a real alpha channel: the subject isolated on a transparent "
                   "background. No checkerboard, no white or solid backdrop, no outer glow.")
    if args.aspect and (args.surface == "app" or args.video or args.aspect not in ASPECT_OPTION):
        prompt += f"\nAspect ratio: {args.aspect}."
    return prompt


# --------------------------------------------------------------------------- files
def sniff(path: Path) -> tuple[str, int | None, int | None, bool | None]:
    """Return (format, width, height, has_alpha) from the file header, without Pillow."""
    b = path.read_bytes()
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        color_type = b[25]
        alpha = color_type in (4, 6) or b"tRNS" in b[:4096]
        if alpha:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    if "A" in im.getbands():
                        alpha = im.getchannel("A").getextrema()[0] < 255
            except Exception:
                pass
        return "png", w, h, alpha
    if b[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return "jpg", w, h, False
            seg = struct.unpack(">H", b[i + 2:i + 4])[0]
            i += 2 + seg
        return "jpg", None, None, False
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp", None, None, None
    if b[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", b[6:10])
        return "gif", w, h, None
    if b[4:8] == b"ftyp":
        return "mp4", None, None, None
    return path.suffix.lstrip(".") or "bin", None, None, None


def fix_extension(saved: Path) -> Path:
    fmt = sniff(saved)[0]
    want = {"jpg": {".jpg", ".jpeg"}, "png": {".png"}, "webp": {".webp"}, "gif": {".gif"}, "mp4": {".mp4"}}
    if fmt in want and saved.suffix.lower() not in want[fmt]:
        target = saved.with_suffix("." + fmt)
        saved.replace(target)
        return target
    return saved


def report(path: Path) -> None:
    fmt, w, h, alpha = sniff(path)
    size = f"{w}x{h}" if w else "?x?"
    a = "?" if alpha is None else ("yes" if alpha else "no")
    print(f"INFO {path} {size} {fmt.upper()} alpha={a}")


# --------------------------------------------------------------------------- quota
def _buckets(client) -> list[dict]:
    out = []
    for key, q in (getattr(client, "quotas", None) or {}).items():
        if key in ("extra", "usage_info") or not isinstance(q, dict):
            continue
        total, remaining = q.get("total"), q.get("remaining")
        if isinstance(total, (int, float)) and total > 0 and isinstance(remaining, (int, float)):
            out.append(q)
    return out


def pick_bucket(client, model: str | None) -> dict | None:
    buckets = _buckets(client)
    if not buckets:
        return None
    want = FLASH_ACTION if "flash" in (model or "") else PRO_ACTION
    for b in buckets:
        if b.get("action_id") == want:
            return b
    return min(buckets, key=lambda b: b["remaining"] / b["total"])


def describe(bucket: dict) -> tuple[float, str]:
    pct = bucket["remaining"] / bucket["total"] * 100
    text = f"{pct:.0f}% left ({int(bucket['remaining'])}/{int(bucket['total'])} credits)"
    reset = bucket.get("reset_time")
    if reset:
        try:
            text += f", resets at {datetime.fromtimestamp(reset).strftime('%H:%M')}"
        except (OverflowError, OSError, ValueError):
            pass
    return pct, text


def announce_quota(client, model: str | None, force: bool = False) -> None:
    bucket = pick_bucket(client, model)
    if not bucket:
        if force:
            print("QUOTA unavailable (the account reported no credits; the session may be signed out)")
        return
    pct, text = describe(bucket)
    if force:
        print(f"QUOTA {text}")
        return
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    except Exception:
        state = {}
    if state.get("reset_key") != bucket.get("reset_time"):
        state = {"reset_key": bucket.get("reset_time"), "announced": []}
    due = [t for t in THRESHOLDS if pct <= t and t not in state["announced"]]
    if due:
        hit = min(due)
        state["announced"] = sorted(set(state["announced"]) | {t for t in THRESHOLDS if t >= hit})
        print(f"QUOTA {text}  (crossed the {hit}% mark)")
    try:
        STATE_FILE.write_text(json.dumps(state), encoding="utf-8")
    except OSError:
        pass


# --------------------------------------------------------------------------- client
async def open_client(args):
    try:
        import gemini_webapi
        from gemini_webapi import GeminiClient, set_log_level
    except ImportError:
        fail(EXIT_DEP, "gemini-webapi is missing: pip install -r requirements.txt")
    set_log_level("CRITICAL")
    harden_home()
    creds = load_credentials(args.browser)
    PATCH.surface = "app" if (args.surface == "app" or args.video) else "image"
    PATCH.install(gemini_webapi)

    client = GeminiClient(creds.psid, creds.psidts)
    if creds.full:
        from curl_cffi.requests import Cookies
        jar = Cookies()
        for domain, name, value in creds.full:
            jar.set(name, value, domain=domain, path="/", secure=True)
        client._cookies = jar
    try:
        await asyncio.wait_for(client.init(timeout=90, auto_refresh=True), 60)
    except asyncio.TimeoutError:
        fail(EXIT_AUTH, "Authentication failed: Gemini did not answer within 60s "
                        "(usually incomplete or expired cookies).")
    except Exception as e:
        fail(EXIT_AUTH, f"Authentication failed ({type(e).__name__}): {e}")
    if "identityfrontend" in (getattr(client, "build_label", "") or ""):
        fail(EXIT_AUTH, "Authentication failed: Google sent the sign-in page (cookies incomplete or expired).")
    return client


def available_models(client) -> list:
    try:
        return list(client.list_models() or [])
    except Exception:
        return []


def choose_model(client, requested: str | None) -> str | None:
    if requested:
        return None if requested == "auto" else requested
    names = [getattr(m, "model_name", "") for m in available_models(client)
             if getattr(m, "is_available", True)]
    for hint in PREFERRED_MODELS:
        for name in names:
            if hint in name:
                return name
    return None  # let Gemini pick (same as the "Auto" entry)


# --------------------------------------------------------------------------- sessions
def session_path(name: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    return SESSIONS_DIR / f"{safe}.json"


def load_session(name: str) -> list | None:
    p = session_path(name)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("metadata")
        except Exception:
            return None
    return None


def save_session(name: str, metadata: list) -> None:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    p = session_path(name)
    p.write_text(json.dumps({"metadata": metadata, "updated": int(time.time())}), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


# --------------------------------------------------------------------------- run
async def request_one(client, chat, prompt, files, model, args, gex):
    """Send one generation (retrying videos) and return (first media item, model used)."""
    limit_error = getattr(gex, "UsageLimitExceededError", ())
    attempts = 1 + (max(args.retries, 0) if args.video else 0)
    response, message = None, ""
    for attempt in range(attempts):
        if attempt:
            print(f"RETRY {attempt}/{attempts - 1} (no video returned)", file=sys.stderr)
            if not args.model:
                names = [getattr(m, "model_name", "") for m in available_models(client)]
                model = next((n for h in VIDEO_FALLBACK_MODEL_HINTS for n in names
                              if h in n and n != model), model)
            await asyncio.sleep(10)
        PATCH.active = True
        try:
            if chat is not None:
                call = chat.send_message(prompt, files=files or None)
            else:
                call = client.generate_content(prompt, files=files or None, model=model)
            response = await asyncio.wait_for(call, args.timeout)
        except asyncio.TimeoutError:
            fail(EXIT_TIMEOUT, f"Timed out after {args.timeout}s. Often the daily limit is over: run --quota.")
        except limit_error as e:
            print(f"LIMIT_REACHED {e}")
            sys.exit(EXIT_LIMIT)
        finally:
            PATCH.active = False

        media = list(response.videos if args.video else response.images)
        if media:
            return media[0], model
        message = re.sub(r"\s+", " ", re.sub(r"_\d+|<[^>]+/>", " ", response.text or "")).strip()
        if "limit" in message.lower() and "reset" in message.lower():
            print(f"LIMIT_REACHED {message}")
            sys.exit(EXIT_LIMIT)

    hint = ""
    if not args.video and response is not None and response.videos:
        hint = " (the model returned a VIDEO: rerun with --video)"
    fail(EXIT_NO_IMAGE, f"No {'video' if args.video else 'image'} generated{hint}. "
                        f"Model replied: {message[:600] or '(empty)'}")


async def generate(args) -> None:
    import gemini_webapi.exceptions as gex

    client = await open_client(args)
    try:
        if args.models:
            for m in available_models(client):
                flag = "" if getattr(m, "is_available", True) else "  (unavailable)"
                print(f"MODEL {getattr(m, 'model_name', m)}  {getattr(m, 'display_name', '')}{flag}")
            return
        model = choose_model(client, args.model)
        if args.quota:
            announce_quota(client, model, force=True)
            return

        prompt = build_prompt(args)
        files = [str(Path(r)) for r in (args.ref or [])]
        PATCH.aspect = args.aspect

        chat = None
        if args.session:
            chat = client.start_chat(metadata=load_session(args.session), model=model)

        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        started = time.time()
        print(f"SURFACE {PATCH.surface}")
        for i in range(args.count):
            name = out.name if i == 0 else f"{out.stem}_{i + 1}{out.suffix}"
            item, model = await request_one(client, chat, prompt, files, model, args, gex)
            if args.video:
                saved = await asyncio.wait_for(
                    item.save(path=str(out.parent), filename=name, verbose=False), args.timeout)
                print(f"MODEL {model or 'auto'}")
                print(f"SAVED {fix_extension(Path(saved['video']))}")
                if saved.get("video_thumbnail"):
                    print(f"THUMB {saved['video_thumbnail']}")
                continue
            saved = fix_extension(Path(await item.save(path=str(out.parent), filename=name, verbose=False)))
            print(f"MODEL {model or 'auto'}")
            print(f"SAVED {saved}")
            report(saved)
            if args.transparent and not sniff(saved)[3]:
                print("WARN the image has no transparency; rephrase (\"isolated on a transparent "
                      "background\") or ask for a cutout of the subject", file=sys.stderr)

        if chat is not None:
            save_session(args.session, list(chat.metadata))
            print(f"SESSION {args.session}")

        try:
            await client._fetch_quota()
        except Exception:
            pass
        announce_quota(client, model)
        if args.verbose:
            print(f"TIME {time.time() - started:.0f}s")
    finally:
        try:
            await client.close()
        except Exception:
            pass


class Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 6, so a bad flag is never mistaken for an auth failure (2)
        self.print_usage(sys.stderr)
        fail(EXIT_ARGS, f"{self.prog}: error: {message}")


def main() -> None:
    p = Parser(description="Nano Banana 3 through gemini.google.com/image")
    p.add_argument("prompt", nargs="?", help="Prompt (English works best)")
    p.add_argument("--prompt-file", help="Read the prompt from a file (JSON specs, long prompts)")
    p.add_argument("-o", "--out", help="Output path; the extension is corrected to the real format")
    p.add_argument("--aspect", help="1:1, 9:16, 3:4, 4:3, 16:9 are native on /image; "
                                     "other ratios are passed in the prompt")
    p.add_argument("--count", "-n", type=int, default=1,
                   help="How many images (1-10). Each one is a separate request and spends credits")
    p.add_argument("--ref", action="append", help="Reference or edit image (repeatable, up to 14)")
    p.add_argument("--transparent", action="store_true",
                   help="Ask for a real alpha channel and report whether the PNG has one")
    p.add_argument("--session", help="Name of a conversation to continue (multi-turn editing)")
    p.add_argument("--model", help="Model name from --models, or 'auto'. Default: the /image default (hydrogen)")
    p.add_argument("--surface", choices=tuple(SURFACES), default="image",
                   help="image (default, gemini.google.com/image) or app (plain chat)")
    p.add_argument("--video", action="store_true", help="Generate a short Veo clip (.mp4 + .jpg thumbnail)")
    p.add_argument("--retries", type=int, default=2, help="Video only: extra attempts when no video comes back")
    p.add_argument("--browser", help="firefox | chrome | edge | brave: read the Google session from a browser")
    p.add_argument("--timeout", type=int, help="Seconds to wait (default 300, 600 with --video)")
    p.add_argument("--quota", action="store_true", help="Print the remaining daily credits and exit")
    p.add_argument("--models", action="store_true", help="List the models this account can use and exit")
    p.add_argument("--verbose", action="store_true", help="Print the elapsed time")
    args = p.parse_args()

    if args.timeout is None:
        args.timeout = 600 if args.video else 300
    if not (args.quota or args.models) and not args.out:
        p.error("-o/--out is required unless --quota or --models is used")
    if not 1 <= args.count <= 10:
        p.error("--count must be between 1 and 10")
    if args.session and args.count > 1:
        p.error("--session edits one image per turn: use --count 1")
    if args.aspect and args.aspect not in NATIVE_ASPECTS + PROMPT_ONLY_ASPECTS:
        p.error(f"--aspect must be one of {', '.join(NATIVE_ASPECTS + PROMPT_ONLY_ASPECTS)}")
    if args.aspect in PROMPT_ONLY_ASPECTS and not args.video:
        print(f"Note: {args.aspect} has no button on gemini.google.com/image; it is requested in the "
              "prompt, so the result may not match exactly.", file=sys.stderr)
    if args.ref and len(args.ref) > 14:
        p.error("Nano Banana 3 takes at most 14 reference images per request")
    for r in args.ref or []:
        if not Path(r).is_file():
            p.error(f"reference not found: {r}")
    asyncio.run(generate(args))


if __name__ == "__main__":
    main()

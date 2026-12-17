"""One 1-2 minute Roblox story Short per run ("In this world, ..." format, modeled on ItsGuestCap / playit hits):
pick a theme (test & learn), write the story, make 8-12 meta.ai clips that look like real 3D Roblox footage, fast Microsoft
Edge narration + 2-4 word captions + SFX + music, upload to YouTube through Maton, log for learning.

Run (Actions):  python make.py            env: META_COOKIES, MATON_API_KEY, MATON_YT_MONKEY_CONNECTION
Local test:     python make.py --script test/script.json --clips test/clips --no-upload
"""
import argparse, asyncio, datetime as dt, json, math, os, random, re, shutil, subprocess, sys, time, wave
from pathlib import Path

import numpy as np
import requests

D = Path(__file__).parent
STATE = D / "state"
FF = os.environ.get("FFMPEG", "ffmpeg")
FP = os.environ.get("FFPROBE", "ffprobe")
VOICES = {  # name: (edge voice, rate, pitch, pitch-shift factor applied by ffmpeg)
    "guy_high": ("en-US-GuyNeural", "+30%", "+40Hz", 1.0),                    # matches the reference narrator (F0 ~190 Hz, bright)
    "christopher_hard": ("en-US-ChristopherNeural", "+40%", "-6Hz", 1.0),      # deep, hard-hitting narrator (default)
    "guy_hard": ("en-US-GuyNeural", "+40%", "-8Hz", 1.0),
    "brian_fast": ("en-US-BrianMultilingualNeural", "+45%", "+0Hz", 1.0),       # ~220 wpm like the reference narrators
    "andrew_fast": ("en-US-AndrewMultilingualNeural", "+55%", "+0Hz", 1.0),
    "andrew_chipmunk": ("en-US-AndrewMultilingualNeural", "+10%", "+0Hz", 1.35),
    "guy_squeaky": ("en-US-GuyNeural", "+12%", "+20Hz", 1.25),
    "andrew_story": ("en-US-AndrewMultilingualNeural", "+18%", "+0Hz", 1.0),    # natural warm storyteller, normal pitch (anime look)
    "ana_kid": ("en-US-AnaNeural", "+10%", "+0Hz", 1.0),
    "ana_squeak": ("en-US-AnaNeural", "+8%", "+10Hz", 1.15),
}
_LOOK0 = os.environ.get("LOOK", "roblox").strip().lower()
VOICE, RATE, PITCH, SHIFT = VOICES[os.environ.get("VOICE_PRESET") or ("andrew_story" if _LOOK0 == "anime" else "guy_high")]
EDGE_SR = 24000  # edge-tts mp3 sample rate
CHANNEL_ID = "UCczRwdCgEiEsXG-6Ji2mWew"  # Lil Bro Chaos (monkey connection); abort if Maton points elsewhere
GW = "https://gateway.maton.ai/youtube"
FONT = os.environ.get("FONT_NAME", "Archivo Black")

STYLE = ("Classic 2D TV cartoon animated on twos at 12 frames per second, like an old-school hand-drawn Saturday-morning "
         "cartoon: thick uniform black outlines, flat cel colors, painted backgrounds, snappy limited animation with held poses. "
         "All characters are ROBLOX avatars drawn as 2D cartoons: blocky square heads, rectangular blocky bodies and limbs, "
         "simple Roblox faces, Roblox hair and outfits. Not 3D, not CGI. No channel logos, no watermark.")
# LOOK=anime: retro Japanese TV anime with ordinary human characters (no Roblox anywhere in prompts, tags or captions)
LOOK = os.environ.get("LOOK", "roblox").strip().lower() or "roblox"
if LOOK == "anime":
    STYLE = ("Retro Japanese TV anime from the late 1980s / early 1990s, hand-drawn cel animation on twos at 12 frames per "
             "second, like a vintage anime episode broadcast on TV and recorded on VHS: soft film grain, slightly faded warm "
             "colors, hand-painted watercolor backgrounds, thin clean ink lines, cel shading with one hard shadow tone, big "
             "expressive anime eyes with highlights, realistic human proportions, speed lines and dramatic held frames on big "
             "moments. All characters are ordinary human people drawn in that retro anime style (not Roblox, not blocky, not "
             "chibi, not modern anime). Not 3D, not CGI. No channel logos, no watermark, no subtitles. Look and feel: muted natural "
             "palette, soft daylight or warm lamplight, grounded everyday places (streets, classrooms, trains, small apartments, "
             "hospitals, seaside towns), quiet cinematic framing: medium shots and close-ups of one to three characters, simple "
             "uncluttered backgrounds. NO glitter, sparkles, neon, glossy highlights, fireworks, confetti, giant props, or crowds "
             "filling the frame (extras only as soft background figures). NO readable signs, banners, checks or writing. "
             "Every character keeps exactly the listed hair and outfit in every shot; never add hats, caps or accessories that are "
             "not listed. Stay in the location the shot names.")
CAP_ALIGN, CAP_MARGIN = (8, 330) if LOOK == "anime" else (2, 700)   # anime: captions at the top (below Shorts' top UI)
_ANIME_SUBS = [  # applied to every LLM prompt in anime mode, longest phrases first
    ("told over real 3D ROBLOX gameplay footage", "told as a retro 1990s Japanese TV anime episode"),
    ("kids and teens (8-16) who play Roblox", "teens and young adults (13-30) who love anime"),
    ("what is SEEN in this 10 s as Roblox footage", "what is SEEN in this 10 s as retro anime"),
    ("a FIXED look as Roblox avatar", "a FIXED look as an ordinary human drawn in retro 1990s anime style"),
    ("11-year-old Roblox boy, messy black hair", "16-year-old Japanese high-school boy, messy black hair"),
    ("#roblox #shorts #robloxstory #robloxanimation", "#anime #shorts #animestory #retroanime"),
    ('(no "In this world" filler, no stock moral', '(the "In this world" opener is the channel format and fine; no stock moral'),
    ("viral Roblox story Shorts", "viral animated story Shorts"),
    ("Roblox story videos", "retro anime story videos"),
    ("Roblox story Short", "anime story Short"),
    ("a 12-year-old", "a teenager"),
    ("Kids 8-16", "Viewers"),
    ("Roblox", "anime"),
]


def look_prompt(text):
    if LOOK != "anime":
        return text
    for a, b in _ANIME_SUBS:
        text = text.replace(a, b)
    return text
SFXLIB = D / "assets" / "sfxlib"
CATALOG = jload_early = json.loads((SFXLIB / "catalog.json").read_text(encoding="utf-8")) if (SFXLIB / "catalog.json").exists() else []
CATALOG += [{"id": f.stem, "cat": "meme", "dur": 1, "file": str(f)} for f in sorted((D / "assets" / "sfx").glob("*.wav"))]
SFX_CATS = sorted({c["cat"] for c in CATALOG} - {"whoosh"})


def sfx_menu(k=10):
    rnd = random.Random(7)
    out = []
    for cat in SFX_CATS:
        ids = [c["id"] for c in CATALOG if c["cat"] == cat]
        out.append(f"{cat}: " + ", ".join(rnd.sample(ids, min(k, len(ids)))))
    return "\n".join(out)


def sfx_file(name):
    """exact id -> that file; category -> random file of it; else fuzzy contains; else a pop."""
    name = (name or "").strip().lower()
    hit = [c for c in CATALOG if c["id"] == name] or [c for c in CATALOG if c["cat"] == name] or \
          [c for c in CATALOG if name and (name in c["id"] or c["id"] in name)] or [c for c in CATALOG if c["cat"] == "pop"]
    c = random.choice(hit)
    p = Path(c["file"])
    return p if p.is_absolute() else SFXLIB / p
CHAN_RULES = """Audience: kids and teens (8-16) who play Roblox. Format = the viral Roblox story Shorts "In this world..." (ItsGuestCap
'In this world everyone can see your lies' 36M views, playit 'Step On A Crack Break Your Moms BACK' 15M views):
- Line 1 states the world's one RULE, and it must be WILD, surreal and never seen before: beyond imagination, not an
  everyday or school/family cliche. Good: "In this world, your shadow is a separate person who can quit", "In this world, the
  moon is a giant egg and tonight it hatches", "In this world, every time you blink, a random city swaps places with yours",
  "In this world, gravity belongs to whoever owns the most cats". Bad (too ordinary, never use): grades, lies, homework,
  siblings swapping, chores, phones, mom rules, superstitions everyone knows. Then 3-5 fast, absurd examples of daily life
  under that rule, each crazier than the last.
- Hook style that goes viral (Tyler 'Every Kid He Takes Home D*ES...' 7.4M): the first line sounds dark, shocking and
  mysterious ("This man adopted ten kids, and not a single one is still alive"), then the story slowly reveals a surprising
  truth that flips it (often heartwarming). Keep the surreal rule, but tell it with this creepy-mystery tension.
- Then a main kid (named, e.g. Dylan) and his situation under the rule; a rival or outsider; a problem/conflict that escalates.
- A twist that flips what we believed (the 'liar' was taking the blame for everyone), and a payoff: emotional or hilarious,
  with a callback to an early joke in the last line. Never reveal the twist early.
- Narration is fast, plain spoken, short sentences, concrete numbers and details, some dialogue in quotes. No moralizing speech."""


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


def dur(p):
    return float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout.strip() or 0)


def jload(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


# ---------------------------------------------------------------- LLM (meta.ai chat; fallback Workers AI via the worker)
# GitHub Models was retired on 2026-07-30 (models.github.ai now answers a bare "OK"), so it is not used any more.
def _parse_json(txt):
    j = json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
    if isinstance(j, dict) and "choices" in j:          # worker passes gpt-oss's raw chat.completion through
        msg = j["choices"][0].get("message") or {}
        c = msg.get("content") or j["choices"][0].get("text") or ""
        return json.loads(c[c.index("{"): c.rindex("}") + 1])
    return j


def _worker_llm(prompt, temp, need, models=("@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"), effort=None):
    url, tok = os.environ.get("WORKER_URL"), os.environ.get("ADMIN_TOKEN")
    last = None
    for model in models:
        if not url or not tok:
            return None, "no worker"
        try:
            r = requests.post(url.rstrip("/") + "/llm", timeout=240, headers={"Authorization": f"Bearer {tok}"},
                              json={"prompt": prompt + "\nReply with ONLY the JSON object.", "model": model, "temperature": min(temp, 1.0),
                                                       **({"effort": effort, "max_tokens": 20000} if effort else {})})
            j = _parse_json(r.json()["text"]) if r.status_code == 200 else None
            if j and (not need or need in j):
                return j, None
            last = f"{model} {r.status_code} {r.text[:160]}"
        except Exception as e:
            last = f"{model} {e}"
        print("LLM worker failed:", last)
    return None, last


def llm_json(prompt, temp=1.0, need=None, writer=False):
    """need: key that must be in the result (e.g. "scenes"); a reply without it counts as a failure and is retried.
    writer=True (script writing/rewriting): try Workers AI gpt-oss-120b first when WRITER=worker (writes tighter scripts than
    meta.ai chat, which kept breaking its own numbers); reviews stay on meta.ai so the editor is a different model."""
    last = None
    prompt = look_prompt(prompt)
    if writer and os.environ.get("WRITER", "worker" if LOOK == "anime" else "meta") == "worker":
        j, last = _worker_llm(prompt, min(temp, 0.8), need, models=("@cf/openai/gpt-oss-120b",), effort="high")
        if j:
            return j
    for attempt in range(2):                      # primary: meta.ai text chat with the same login as the video gen
        pf, of = D / "work" / "llm_prompt.txt", D / "work" / "llm_out.json"
        pf.parent.mkdir(exist_ok=True)
        pf.write_text(prompt + "\nReply with ONLY the JSON object, no markdown, no extra text.", encoding="utf-8")
        of.unlink(missing_ok=True)
        subprocess.run(["node.exe" if os.name == "nt" else "node", str(D / "ask_meta.mjs"), str(pf), str(of)], check=False, timeout=400)
        try:
            j = json.loads(of.read_text(encoding="utf-8"))
            if not need or need in j:
                return j
            last = f"meta.ai reply without '{need}'"
        except Exception as e:
            last = f"meta.ai {e}"
        print("LLM retry:", last)
    url, tok = os.environ.get("WORKER_URL"), os.environ.get("ADMIN_TOKEN")
    for model in ["@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"]:
        if not url or not tok:
            break
        try:
            r = requests.post(url.rstrip("/") + "/llm", timeout=180, headers={"Authorization": f"Bearer {tok}"},
                              json={"prompt": prompt + "\nReply with ONLY the JSON object.", "model": model, "temperature": min(temp, 1.0)})
            j = _parse_json(r.json()["text"]) if r.status_code == 200 else None
            if j and (not need or need in j):
                return j
            last = f"{model} {r.status_code} {r.text[:160]}"
        except Exception as e:
            last = f"{model} {e}"
        print("LLM fallback failed:", last)
    raise RuntimeError("LLM failed: " + str(last))


# ---------------------------------------------------------------- Maton / YouTube
def maton_h():
    return {"Authorization": f"Bearer {os.environ['MATON_API_KEY']}", "Maton-Connection": os.environ["MATON_YT_MONKEY_CONNECTION"]}


def refresh_stats(hist):
    ids = [h["id"] for h in hist if h.get("id")][-50:]
    if not ids:
        return
    try:
        r = requests.get(f"{GW}/youtube/v3/videos", params={"part": "statistics", "id": ",".join(ids)}, headers=maton_h(), timeout=60)
        st = {x["id"]: x["statistics"] for x in r.json().get("items", [])}
    except Exception as e:
        print("stats failed", e); return
    now = time.time()
    for h in hist:
        if h.get("id") in st:
            v = int(st[h["id"]].get("viewCount", 0)); age = (now - h["t"]) / 60
            h["views"] = v; h["likes"] = int(st[h["id"]].get("likeCount", 0)); h["age_min"] = round(age)
            h.setdefault("checks", []).append([round(age), v])
            h["checks"] = h["checks"][-12:]
            for hour in (24, 72):
                if hour * 60 <= age < (hour + 6) * 60:
                    h.setdefault(f"snapshot_{hour}h", {"age_min": round(age), "views": v, "likes": h["likes"]})


def upload(final, s):
    if os.environ.get("GITHUB_WORKFLOW") == "anime-dec17" and time.time() >= 1797526800:
        raise RuntimeError("Bangkok daily batch deadline reached")
    # English-only metadata: the channel targets a worldwide audience, so no Thai (or any other) localization is ever set
    en = lambda x: re.sub(r"\s+", " ", re.sub(r"[^\x00-\u024F\u2010-\u2027]+", "", str(x))).strip()
    desc = re.sub(r"#\s+(?=\w)", "#", en(s.get("description", "")))
    if "#shorts" not in desc.lower():
        desc += look_prompt(" #roblox #shorts #robloxstory #robloxanimation")
    tags = [t for t in (en(t).replace("<", "").replace(">", "")[:30] for t in (s.get("tags") or [])) if t][:15] or \
        (["anime", "retro anime", "anime story", "90s anime", "in this world"] if LOOK == "anime" else
         ["roblox", "roblox story", "roblox animation", "roblox shorts", "in this world"])
    meta = {"snippet": {"title": en(s["title"])[:100], "description": desc[:4900], "tags": tags,
                        "categoryId": "1", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    cr = requests.get(f"{GW}/youtube/v3/channels", params={"part": "id", "mine": "true"}, headers=maton_h(), timeout=60)
    if cr.status_code == 429 or "quota" in cr.text.lower():
        raise UploadLimit(f"maton quota ({cr.status_code}): {cr.text[:160]}")
    ch = cr.json() if cr.headers.get("content-type", "").startswith("application/json") else {}
    cid = (ch.get("items") or [{}])[0].get("id")
    if cid is None:
        raise RuntimeError(f"channel check failed {cr.status_code} {cr.text[:200]}")
    if cid != CHANNEL_ID:
        raise SystemExit(f"wrong channel {cid}, refusing to upload")
    bd = "mtn" + os.urandom(12).hex()
    body = (f"--{bd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n--{bd}\r\n"
            f"Content-Type: video/mp4\r\n\r\n").encode() + Path(final).read_bytes() + f"\r\n--{bd}--\r\n".encode()
    r = requests.post(f"{GW}/upload/youtube/v3/videos?uploadType=multipart&part=snippet,status", data=body, timeout=600,
                      headers={**maton_h(), "Content-Type": f"multipart/related; boundary={bd}"})
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if "uploadLimitExceeded" in r.text or (r.status_code == 429 and "quota" in r.text.lower()):
        raise UploadLimit(f"upload limited ({r.status_code}): {r.text[:160]}")
    if not j.get("id"):
        raise RuntimeError(f"upload failed {r.status_code} {r.text[:400]}")
    return j["id"]


UPLOAD_COST = 100            # Maton units per YouTube upload (daily budget 3000)
META_PAUSE_H = 8             # meta.ai video quota exhausted: wait for it to refill
LIMIT_PAUSE_H = 4            # after a limit (YouTube upload cap, or 2 failed runs in a row) pause uploads and new clips this long


def maton_budget():
    """(units left today, seconds until reset) from Maton's RateLimit header; (None, None) if unknown."""
    try:
        r = requests.get(f"{GW}/youtube/v3/channels", params={"part": "id", "mine": "true"}, headers=maton_h(), timeout=60)
        if r.status_code == 429:
            m = re.search(r"in (\d+)h", r.text)
            return 0, (int(m.group(1)) + 1) * 3600 if m else 3600
        m = re.search(r"r=(\d+);t=(\d+)", r.headers.get("ratelimit", ""))
        return (int(m.group(1)), int(m.group(2))) if m else (None, None)
    except Exception as e:
        print("maton budget check failed", e); return None, None


def mark_limited(reason, hours=None):
    (STATE / "limit.json").write_text(json.dumps({"until": time.time() + (hours or LIMIT_PAUSE_H) * 3600, "reason": reason[:200]}), encoding="utf-8")


DAILY_MAX = int(os.environ.get("DAILY_MAX", "10"))        # user: 10 clips a day
MIN_GAP_MIN = int(os.environ.get("MIN_GAP_MIN", "110"))   # spread them over the day (cron fires hourly)


def pace_reason(hist=None):
    """cheap local check (no API): daily cap reached or the last upload was too recent."""
    hist = jload(STATE / "history.json", []) if hist is None else hist
    ts = sorted(h["t"] for h in hist if h.get("id") and h.get("t"))
    now = time.time()
    n24 = sum(1 for t in ts if now - t < 86400)
    if n24 >= DAILY_MAX:
        return f"daily cap: {n24} uploads in the last 24 h (max {DAILY_MAX})"
    if ts and (now - ts[-1]) / 60 < MIN_GAP_MIN:
        return f"last upload {round((now - ts[-1]) / 60)} min ago (min gap {MIN_GAP_MIN})"
    lim = jload(STATE / "limit.json", {})
    if lim.get("until", 0) > now:
        return f"YouTube upload limit, paused {round((lim['until'] - now) / 3600, 1)}h more"
    return None


def stop_reason():
    """why this run must not upload or make a new clip, or None. Never spend effort on clips that cannot go out."""
    pr = pace_reason()
    if pr:
        return pr
    lim = jload(STATE / "limit.json", {})
    if lim.get("until", 0) > time.time():
        return f"YouTube upload limit, paused {round((lim['until'] - time.time()) / 3600, 1)}h more ({lim.get('reason', '')[:80]})"
    left, reset = maton_budget()
    if left is not None:
        print(f"Maton remaining {left} units, resets in {reset}s")
    if left is not None and left < UPLOAD_COST + 20:
        return f"Maton quota low: {left} units left, resets in {round(reset / 3600, 1)}h"
    return None


class MetaQuota(Exception):
    """meta.ai said 'Video generation quota exhausted': pause, never park the script (it is fine)"""


class UploadLimit(Exception):
    pass


# ---------------------------------------------------------------- upload queue (GitHub releases "q-*")
REPO = os.environ.get("GITHUB_REPOSITORY", "watcharaponthod-code/lilbro-shorts")


def gh(*a, **k):
    return subprocess.run(["gh", *map(str, a), "-R", REPO], capture_output=True, text=True, encoding="utf-8", **k)


def queued():
    r = gh("release", "list", "--limit", "50", "--json", "tagName")
    return sorted(x["tagName"] for x in json.loads(r.stdout or "[]") if x["tagName"].startswith("q-"))


def enqueue(final, s, why, stamp):
    tag = f"q-{stamp}"
    meta = Path(final).parent / "queue_meta.json"
    meta.write_text(json.dumps({"script": s, "why": why}, ensure_ascii=False), encoding="utf-8")
    r = gh("release", "create", tag, str(final), str(meta), "--title", tag, "--notes", s["title"], "--prerelease")
    print("queued", tag, r.returncode, r.stderr[:200])
    if r.returncode:
        raise RuntimeError(f"failed to preserve rendered video in release {tag}: {r.stderr[:200]}")


def drain_queue(hist):
    """upload queued videos oldest first; returns True if YouTube is still limiting uploads."""
    for tag in queued():
        d = D / "work" / tag; d.mkdir(parents=True, exist_ok=True)
        gh("release", "download", tag, "-D", str(d), "--clobber")
        m = jload(d / "queue_meta.json", None)
        if not m or not (d / "final.mp4").exists():
            raise RuntimeError("Could not retrieve queued video " + tag)
        if any(h.get("title") == m["script"]["title"] for h in hist):
            print("Already published, skipping", tag)
            continue
        try:
            vid = upload(d / "final.mp4", m["script"])
        except UploadLimit as e:
            mark_limited(str(e)); print("still limited; queue:", tag); return True
        print("UPLOADED from queue", vid, m["script"]["title"])
        hist.append({"id": vid, "t": time.time(), "format": m["script"]["format"], "title": m["script"]["title"],
                     "why": m.get("why", "") + "+queued",
                     "cast": list(m["script"].get("characters", {})),
                     "dialogue": m["script"]["scenes"][0]["say"]})
        gh("release", "delete", tag, "--yes", "--cleanup-tag")
        return True        # one upload per run is enough; keeps the hourly pace
    return False


# ---------------------------------------------------------------- format choice (test & learn)
def score(h):
    """views per hour, judged at the latest check (penalise very young videos less: use age >= 20 min)."""
    if not h.get("views") and h.get("views") != 0:
        return None
    age = max(h.get("age_min", 0), 20) / 60
    return h["views"] / age


def pick_format(formats, hist):
    stats = {}
    for h in hist:
        sc = score(h)
        if sc is not None and h.get("age_min", 0) >= 20:
            stats.setdefault(h["format"], []).append(sc)
    active = [f for f in formats if not f.get("retired")]
    untried = [f for f in active if f["id"] not in stats]
    # retire formats that had >=3 tries and are in the bottom half
    if len(stats) >= 4:
        med = sorted(np.mean(v) for v in stats.values())[len(stats) // 2]
        for f in active:
            v = stats.get(f["id"], [])
            if len(v) >= 3 and np.mean(v) < 0.5 * med:
                f["retired"] = True; print("retire format", f["id"])
    r = random.random()
    # clear winner (>= 5x the median theme): exploit it 70% of the time, uploads are scarce
    if len(stats) >= 3:
        means = {k: np.mean(sorted(v)[-5:]) for k, v in stats.items()}
        med = sorted(means.values())[len(means) // 2]
        lead = max((f for f in active if f["id"] in means), key=lambda f: means[f["id"]], default=None)
        if lead and means[lead["id"]] >= 5 * max(med, 0.5) and r < 0.7:
            return lead, "exploit-winner"
        r = random.random()
    if untried and (r < 0.6 or not stats):
        return random.choice(untried), "explore-untried"
    if r < 0.2 or not stats:
        return None, "invent"            # caller invents a brand-new format
    best = max((f for f in active if f["id"] in stats and not f.get("retired")),
               key=lambda f: np.mean(sorted(stats[f["id"]])[-5:]), default=None)
    return (best, "exploit") if best else (random.choice(active), "random")


def invent_format(formats, hist):
    top = sorted([h for h in hist if h.get("views") is not None], key=lambda h: -h["views"])[:5]
    j = llm_json(f"""You run a YouTube Shorts channel of Roblox story videos. {CHAN_RULES}
Existing formats (id: idea): {json.dumps({f['id']: f['idea'] for f in formats})}
Our best videos so far: {json.dumps([{k: h.get(k) for k in ('title', 'format', 'views', 'age_min')} for h in top])}
Invent ONE new THEME family of "In this world..." rules, different from the existing ones: surreal, mind-bending,
beyond imagination (cosmic, impossible physics, living objects, monsters, time, dreams, giant creatures), never ordinary
school/family/phone topics. Kids 8-16 must think "WHAT?" in the first second.
Return JSON {{"id": "snake_case_id", "idea": "one sentence describing the kind of rule and story, with an example rule", "title_pattern": "example title"}}""")
    j["id"] = re.sub(r"[^a-z0-9_]", "", j["id"].lower())[:40] or f"fmt{len(formats)}"
    j["invented"] = dt.datetime.utcnow().isoformat()[:16]
    return j


ORIGINAL_RULES = """Audience: kids and teens (8-16) who play Roblox. This is the channel's OWN series, not a copy of any
other channel's format: never open with "In this world", never use "Noob vs Pro vs Hacker", "POV:", or any known template.
- Told in FIRST PERSON by the narrator named in the theme, like a kid telling a friend what just happened. Plain, fast, funny.
- Line 1 is the whole premise in one concrete sentence with a number in it, so a viewer gets it in 2 seconds.
- Everything is built on real Roblox things kids know: respawn, admin commands, Robux, obbies, lag, servers, lobbies, NPCs,
  game passes, the void, leaderboards. Use them literally, as if they are real life.
- One problem that gets worse three times, each step bigger and sillier than the last, with exact numbers.
- Last scene: a twist that flips the story, then a final line that calls back to line 1. No moral, no lesson.
- Recurring cast (keep these exact looks whenever they appear): Lil Bro = 6-year-old tiny Roblox avatar, round yellow head,
  huge red hoodie down to his knees, one missing front tooth, always holding a half-eaten cookie. Dylan = his 11-year-old
  big brother, messy black hair, white puffer jacket, blue jeans."""


BEAST_RULES = """Audience: teens and young adults worldwide. Format = a MrBeast-style challenge / giveaway Short set in a WILD
FANTASY world, never ordinary real life: e.g. last one to stay on a sleeping dragon's back wins a castle, $1 vs $1,000,000
wizard school, 100 people must survive one night in a living labyrinth, a giveaway of a real wish, a race across clouds,
an auction where the prize is a year of someone's time. Magic, monsters, floating islands, spirits, time and gravity games.
Every person is a retro 1990s anime character, told by an off-screen narrator in third person.
- Line 1 is the whole stake in one sentence with a huge exact number and the fantasy hook: "100 strangers, one sleeping
  dragon, the last one still on its back wins its castle." The viewer must know the game and the prize in 2 seconds.
- A host character runs the challenge (new name and look each episode, can be a wizard, spirit, dragon keeper).
- Fast escalation: eliminations caused by the magic itself, a countdown, a temptation offer, stakes rise every scene.
- One twist that uses the fantasy rule set up earlier (never breaks it), then a last line that loops back to line 1.
- Visually: the fantasy is shown through few characters and clear moments (one dragon, one floating island, one glowing door),
  framed like a 90s anime film; no crowds filling the frame, no game-show stage, no signs, scoreboards or written numbers."""


EXAMPLE_WORLD = '{"title": "In This World Every Lie Becomes A Paper Crane", "says": ["In this world, every lie becomes a paper crane. It follows you forever. Most people carry three or four. Mika carries one thousand, and nobody will sit with her.", "So the whole school calls her the biggest liar alive. Kids whisper behind her. Teachers grade her homework twice. The bus driver makes her walk, because her cranes won\'t fit.", "But Kenji, the new kid, notices something weird. Every single crane appears at exactly 7:15 in the evening. Every night. For three years straight. So he follows her.", "She walks into a hospital. At 7:15 she sits beside Grandma\'s bed, smiles, and says, \'Mom is coming tomorrow, I promise.\' And right above her head, a brand-new crane unfolds.", "Her mom left three years ago and never came back. Grandma asks every night. So every night Mika tells the same lie, just so Grandma can fall asleep happy.", "The next morning, Kenji sits right next to her. One small crane floats above his head. \'I told your grandma I\'m your boyfriend,\' he says. In this world, that\'s two lies."]}'
EXAMPLE_BEAST = '{"title": "Last To Let Go Of The Train Wins $500,000", "says": ["100 people, one old train, and whoever keeps a hand on it longest wins $500,000. But the host, Mr. Hoshino, warns them: every hour, he will pay you to quit.", "Hour one, he offers $1,000, and 31 people run. Hour five, $10,000. A dad named Taro lets go to pay his daughter\'s hospital bill. So now only 12 are left.", "Day two, it pours rain. Hoshino offers $50,000 and a hot bowl of ramen. Seven more quit. Five remain, and one of them, Yuki, has not slept in 30 hours.", "At hour 40 he doubles it: $100,000 to the next person who leaves. Three let go at once. Now it is Yuki against Ren, a guy who says he needs nothing.", "Hour 52, Ren\'s hand starts slipping. But Yuki grabs his wrist and holds it to the train. \'If you fall, I quit too,\' she says. Hoshino stares for ten seconds.", "So he breaks his own rule: both win $500,000. Yuki gives half to Taro, the dad from hour five. And Hoshino taps the train: \'Next year, 100 people.\'"]}'

TRUE_RULES = """Audience: teens and adults worldwide. Format = a TRUE story from the real world, retold as a quiet retro 1990s anime
drama by an off-screen narrator. Only real, verifiable facts: real names, dates, places and numbers; never invent events.
- Line 1 is the most shocking true fact in one sentence ("In 1983, one man ignored five missiles and saved the world.").
- Tell it in order with 'so' / 'but' causality, concrete numbers, one human detail per scene.
- End on a final true fact that recasts the story, and a last line that echoes line 1.
- The description must name the real source (Wikipedia article or news outlet)."""


def write_script(fmt, hist):
    recent = [h["title"] for h in hist[-40:]]
    own = fmt.get("style") == "original"
    beast = fmt.get("style") == "beast"
    true_ = fmt.get("style") == "true"
    n = random.choice(fmt.get("scenes") or [6, 7])      # ~10 s per scene, 60-70 s max
    rules = ORIGINAL_RULES if own else BEAST_RULES if beast else TRUE_RULES if true_ else CHAN_RULES
    opener = ("Scene 1 opens with the premise line in first person (never \"In this world\")." if own else
              "Scene 1 opens with the challenge and the prize in one sentence with the exact number (never \"In this world\")." if beast else
              "Scene 1 opens with the most shocking true fact of the story in one sentence (never \"In this world\")." if true_ else
              "Scene 1 opens with the shocking mysterious hook line (start it with \"In this world,\" and state the rule in the first sentence).")
    title_rule = (f"Title Case title in first person that states the premise plainly, max 60 chars, like '{fmt.get('title_pattern', '')}'; never starts with 'In This World'; no emoji, no ellipsis, never the word AI"
                  if own else
                  f"MrBeast-style Title Case title with the challenge and a big exact number, max 60 chars, like '{fmt.get('title_pattern', '')}'; never starts with 'In This World'; no emoji, no ellipsis, never the word AI"
                  if beast else
                  f"Title Case title that states the true story's shocking fact plainly, max 60 chars, like '{fmt.get('title_pattern', '')}'; no emoji, no ellipsis, never the word AI"
                  if true_ else
                  "Title Case title that starts with 'In This World' and states the strange rule plainly, max 70 chars, like 'In This World Every Sneeze Hatches A Kaiju' or 'In This World Siblings Swap Bodies When They Fight'; no emoji, no ellipsis, never the word AI")
    if LOOK == "anime":                  # a brand-new cast every episode
        used = sorted({c for h in hist[-60:] for c in (h.get("cast") or [])})
        rules += ("\n- Invent a completely NEW cast for this episode: new names, faces, hair, outfits and ages (vary gender, age and "
                  "setting: high school, office, countryside, city, seaside, old people, kids). Never reuse a character or name"
                  + (f" from earlier episodes: {', '.join(used)}." if used else "."))
        rules += ("\n- Numbers must add up: if you give a count, every later count equals it minus every drop you stated; never let "
                  "people vanish off-screen. Every rule-break or reward in the ending must be set up in an earlier scene.")
        if beast:                         # numbers come from code so the count can never break
            start = random.choice([50, 100, 100, 200, 1000])
            left, ladder = start, [start]
            for k in range(n - 2):
                left = max(2, round(left * random.uniform(0.35, 0.6))); ladder.append(left)
            ladder.append(1)
            rules += (f"\n- If this format eliminates people, use EXACTLY this head count at the START of scenes 1..{n}: {ladder} "
                      "(say each drop with its exact number and a visible reason). If the format has no eliminations, ignore the counts "
                      "but keep every money amount consistent.")
        rules += ("\n- BEFORE the scenes, fill \"plan\": premise (one line), setup (the object/person/fact shown in scene 2 or 3 that the "
                  "twist depends on), twist (one line, it must NOT break the stated rules of the game or world), callback (how the "
                  "last line echoes line 1). Then write scenes that follow the plan exactly. Re-read your counts and money before replying.")
        ex = EXAMPLE_BEAST if beast else EXAMPLE_WORLD
        rules += ("\nHere is the narration of a script that scored 8+ with our editor. Match its craft exactly (premise and stake in "
                  "line 1, every scene caused by the last with 'so/but', concrete numbers, a twist that was set up earlier, a last line "
                  "that echoes line 1), but write a completely different story, setting and cast. The example only shows craft; YOUR format is: "
                  + fmt["idea"] + " Example: " + ex)
    j = llm_json(f"""Write a {n * 10}-second YouTube Short story told over real 3D ROBLOX gameplay footage. Theme: {fmt['idea']}
{rules}
Exactly {n} scenes. Each scene = ~10 seconds of video and the narration spoken over it.
- "say": the narrator text for this scene, 22-34 words (spoken fast, ~220 words per minute). {opener}
  The FIRST sentence of scene 1 is at most 10 words and contains the whole premise; nothing comes before it.
  All scenes together must read as one continuous story.
  Craft rules the script is judged on: every object or power used in the ending must be shown earlier (set up, then pay off);
  each scene follows from the last ("so", "but", never "and then"); the twist flips the premise and is funny, never a reward
  or a lesson; the final line calls back to the first line so the Short loops (the last words lead straight into the first sentence and
  make people rewatch); narration and "video" show the same thing in the same order.
- "video": what is SEEN in this 10 s as Roblox footage: location, which characters (by name), the action in order, and
  2-3 camera cuts written as [0-4s] ... [4-7s] ... [7-10s] .... Show the rule visually (e.g. floating numbers above heads).
  No speech bubbles, no captions.
- "sfx": 0-2 sound effects for big funny/dramatic moments, as [{{"name": "...", "at": seconds 0-10}}]; exact name or category from:
{sfx_menu(6)}
"characters": every named character with a FIXED look as Roblox avatar (age, hair, clothes, colors), so each separately generated
scene keeps them identical.
Do NOT reuse these recent titles/ideas: {json.dumps(recent)}
Return JSON: {{"title": "{title_rule}",
"description": "1 line hook + 1 question for viewers, then: #roblox #shorts #robloxstory #robloxanimation",
"music_mood": "the background music that fits the WHOLE story's tone: funny (light comedy), mystery (curious/suspense), dramatic (tension, conflict), emotional (sad/heartfelt twist), epic (big competition/climax)",
"tags": ["15 search tags"], "characters": {{"Dylan": "11-year-old Roblox boy, messy black hair, white puffer jacket, blue jeans"}},
"plan": {{"premise": "...", "setup": "...", "twist": "...", "callback": "..."}},
"scenes": [{{"say": "...", "video": "...", "sfx": [{{"name": "shock", "at": 6}}]}}]}}""", need="scenes", writer=True)
    assert len(j["scenes"]) >= min(6, n), f"need {min(6, n)}+ scenes"
    j["title"] = re.sub(r"\bAI\b", "", j["title"])
    j["title"] = re.sub(r"[^\x00-\u024F]+", "", j["title"]).replace("...", " ").strip(" .")
    if own or beast or true_:
        j["title"] = re.sub(r"(?i)^in this world,?\s*", "", j["title"])
    j["title"] = re.sub(r"\s+", " ", j["title"])
    return j


QUALITY_MIN, QUALITY_AVG = 6, 7.5   # (avg Short = 5 on this scale) every criterion >= 6 and average >= 7.5, else the script is rewritten or dropped


def review_script(s):
    return llm_json(f"""You are the harshest Shorts editor at a top kids' YouTube studio. Score this Roblox story Short script.
An average Short on YouTube scores 5. Only a script that would make a 12-year-old watch to the end AND send it to a friend gets 9+.
Criteria (1-10 each):
- hook: line 1 makes the premise instantly clear and makes you need to know what happens (first 2 seconds)
- clarity: a kid follows every beat on first watch, no confusing jumps, the narration matches what is seen
- escalation: each scene is bigger/funnier than the last, with concrete numbers and images
- payoff: the twist is surprising yet makes sense, the last line calls back to line 1 and lands as a joke
- originality: nothing generic or copied (no "In this world" filler, no stock moral, no known meme template)
- visual: every scene describes something funny to SEE, not just to hear
- loop: the ending makes people rewatch
Script: {json.dumps({k: s.get(k) for k in ("title", "scenes")}, ensure_ascii=False)}
Return JSON {{"scores": {{"hook": n, "clarity": n, "escalation": n, "payoff": n, "originality": n, "visual": n, "loop": n}},
"weakest": "the single biggest problem in one sentence", "fixes": ["3-5 concrete rewrite instructions naming the scene"]}}""",
                    temp=0.3, need="scores")


def improve_script(s, rv):
    j = llm_json(f"""Rewrite this Roblox story Short script applying every fix. You may restructure scenes, cut weak beats and change the
ending, but keep the premise, the same number of scenes,
the same JSON shape and the same characters. Each "say" stays 30-36 words; keep "video" and "sfx" fields in the same style.
Fixes: {json.dumps(rv.get("fixes", []))}  Biggest problem: {rv.get("weakest", "")}
Script: {json.dumps(s, ensure_ascii=False)}
Return the full rewritten script JSON.""", need="scenes", writer=True)
    for k in ("characters", "music_mood", "tags", "description"):
        j.setdefault(k, s.get(k))
    j["title"] = re.sub(r"[^\x00-\u024F]+", "", j.get("title") or s["title"]).strip(" .") or s["title"]
    return j


class QualityReject(Exception):
    pass


def quality_script(fmt, hist):
    """write -> harsh review -> rewrite, until the script passes; a weak idea is dropped and a new one written."""
    best = None
    for idea in range(4):                 # up to 4 fresh ideas x 3 review rounds (~12 min of LLM time)
        s = write_script(fmt, hist); s["format_idea"] = idea
        for rnd in range(3):
            rv = review_script(s)
            sc = {k: float(v) for k, v in rv["scores"].items()}
            avg = sum(sc.values()) / len(sc)
            print(f"quality idea{idea + 1} round{rnd + 1}: avg {avg:.1f} min {min(sc.values())} | {rv.get('weakest', '')[:120]}")
            if best is None or avg > best[0]:
                best = (avg, s, rv)
            if min(sc.values()) >= QUALITY_MIN and avg >= QUALITY_AVG:
                s["quality"] = {"avg": round(avg, 2), "scores": sc, "rounds": rnd + 1, "idea": idea + 1}
                return s
            if rnd < 2:                       # always rewrite from the best version so far; reviews are noisy
                b = best if best[1].get("format_idea") == idea else (avg, s, rv)
                s = improve_script(b[1], b[2])
            s["format_idea"] = idea
    raise QualityReject(f"no script reached the bar (best avg {best[0]:.1f}: {best[2].get('weakest', '')[:120]})")


def shot_text(video):
    """Writer models sometimes return the shots as {"[0-4s]": ...} or a list instead of one string."""
    if isinstance(video, dict):
        video = " ".join(f"[{str(k).strip(' []')}] {v}" for k, v in video.items())
    elif isinstance(video, list):
        video = " ".join(str(v) for v in video)
    return video if isinstance(video, str) else ""


def verify_line(line, transcript):
    from difflib import SequenceMatcher
    def words(text):
        return re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", ""))
    expected, heard = words(line), words(transcript)
    ratio = SequenceMatcher(None, expected, heard, autojunk=False).ratio()
    print(f"Native voice match {ratio:.0%}: {transcript}")
    if not heard or ratio < 0.75 or not set(expected[-2:]).intersection(heard[-4:]):
        raise QualityReject("Native speech incomplete or unrelated to reviewed line")


def native_short(source, work, line):
    probe = json.loads(subprocess.check_output([FP, "-v", "error", "-show_streams", "-show_format",
                                                "-of", "json", str(source)]))
    streams = probe["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    seconds = float(probe["format"]["duration"])
    print("Native source:", video["width"], video["height"], seconds, [s["codec_type"] for s in streams])
    if abs(seconds - 10) > 0.05 or video["width"] >= video["height"]:
        raise QualityReject("Need an original vertical ten-second video")
    if not any(s["codec_type"] == "audio" for s in streams):
        raise QualityReject("Missing native voice track")
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny.en", device="cpu", compute_type="int8", cpu_threads=2)
    # Decode only for inspection. Upload bytes are never re-encoded.
    pcm = subprocess.check_output([FF, "-v", "error", "-i", str(source), "-vn",
                                   "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"])
    samples = np.frombuffer(pcm, dtype="<f4").copy()
    segments, _ = model.transcribe(samples, language="en", vad_filter=True, beam_size=3)
    verify_line(line, " ".join(seg.text.strip() for seg in segments))
    final = work / "final.mp4"
    shutil.copyfile(source, final)
    return final, seconds


def video_prompt(sc, chars=None, native=False):
    video = shot_text(sc.get("video"))
    # every scene is generated in a separate chat, so repeat the exact look of each named character it shows
    chars = {str(k).strip(): v for k, v in (chars or {}).items() if str(k).strip()}
    who = [f"{k}: {v}" for k, v in chars.items() if re.search(rf"\b{re.escape(k)}\b", video, re.I)]
    looks = (" Characters (keep these exact looks): " + "; ".join(who) + ".") if who else ""
    if native:
        cast = list(chars)
        beats = sc["say"].split("|")
        if len(cast) != 2 or len(beats) != 3:
            raise QualityReject("Expected two characters trading three lines")
        return (f"Create a 10 second 9:16 portrait anime video WITH spoken English audio. "
                "Modern cinematic Japanese 2D animation. Grounded facial anatomy, confident ink lines, "
                "subtle cel shadows, detailed lived-in setting, natural window light, believable weight. "
                "Keep faces, outfits and screen positions consistent. No text, subtitles, music, effects or narrator. "
                f"Left {cast[0]}: {chars[cast[0]]}. Right {cast[1]}: {chars[cast[1]]}. "
                "Two distinct voices, fast irritated American English banter. Lip-sync ONLY the speaker. "
                f'Left snaps: "{beats[0].strip()}" Right fires back: "{beats[1].strip()}" '
                f'Left retorts: "{beats[2].strip()}" End on a silent reaction. {video}')
    return (f"Create a 10-second vertical 9:16 video. {STYLE}{looks} {video} Animated on twos (12 fps) with the camera "
            f"cuts. No captions, no speech bubbles, no text except numbers or signs that are part of the story. AUDIO: no dialogue, no music.")


# ---------------------------------------------------------------- audio: TTS, SFX, music
async def _tts(text, out):
    import edge_tts
    c = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH, boundary="WordBoundary")
    words, audio = [], bytearray()
    async for ch in c.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            words.append({"w": ch["text"], "s": ch["offset"] / 1e7, "e": (ch["offset"] + ch["duration"]) / 1e7})
    Path(out).write_bytes(bytes(audio))
    return words


def tts_cf(text, out):
    """Cloudflare Workers AI Deepgram Aura-2 'zeus' via the worker's /tts route (the voice the user prefers).
    Aura has no word timings, so caption timing is spread over the words by length."""
    url, tok = os.environ.get("WORKER_URL"), os.environ.get("ADMIN_TOKEN")
    if not url or not tok:
        return None
    for a in range(3):
        try:
            r = requests.post(url.rstrip("/") + "/tts", json={"text": text, "speaker": os.environ.get("AURA_SPEAKER", "zeus")},
                              headers={"Authorization": f"Bearer {tok}"}, timeout=120)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("audio") and len(r.content) > 2000:
                raw = Path(out).with_suffix(".raw.mp3"); raw.write_bytes(r.content)
                # trim leading/trailing silence so scenes flow tightly
                sh(FF, "-v", "error", "-y", "-i", raw, "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                   "silenceremove=start_periods=1:start_threshold=-45dB,areverse", "-ar", "24000", "-ac", "1", out)
                d = dur(out); ws = text.split(); w8 = [len(x) + 2 for x in ws]; tot = sum(w8); t = 0.0; words = []
                for x, k in zip(ws, w8):
                    words.append({"w": x, "s": d * t / tot, "e": d * (t + k) / tot}); t += k
                return words
            print("aura failed", r.status_code, r.text[:150])
        except Exception as e:
            print("aura error", e)
        time.sleep(3)
    return None


def tts(text, out):
    cache = Path(out).with_suffix(".words.json")      # main() pre-renders narration before spending meta.ai clips
    if cache.exists() and Path(out).exists() and Path(out).stat().st_size > 2000:
        c = json.loads(cache.read_text(encoding="utf-8"))
        if c.get("text") == text:
            return c["words"]
    w = _tts_any(text, out)
    cache.write_text(json.dumps({"text": text, "words": w}), encoding="utf-8")
    return w


def _tts_any(text, out):
    if os.environ.get("TTS", "edge") == "cf":
        w = tts_cf(text, out)
        if w is not None:
            return w
        print("Cloudflare TTS unavailable -> Edge fallback")
    for a in range(12):      # Edge has short outages (NoAudioReceived for a few minutes); ~5 min total
        try:
            w = asyncio.run(_tts(text, out))
            if Path(out).stat().st_size > 2000:
                return w
            raise RuntimeError("empty audio")
        except Exception as e:
            print("tts retry", a, type(e).__name__); time.sleep(min(40, 4 * (a + 1)))
    raise RuntimeError("edge tts failed")


def synth_sfx(dirp):
    """whoosh/pop/ding/boom/riser synthesised (no licensing); meme pack wavs come from assets/sfx."""
    sr = 48000; rng = np.random.default_rng(1)
    def save(name, x):
        x = (np.clip(x / (np.abs(x).max() + 1e-9), -1, 1) * 0.9 * 32767).astype(np.int16)
        with wave.open(str(dirp / f"{name}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
    t = np.arange(int(sr * 0.45)) / sr
    n = rng.standard_normal(len(t)); env = np.sin(np.pi * t / t[-1]) ** 2
    k = np.exp(-((np.arange(-200, 201) / 60) ** 2)); save("whoosh", np.convolve(n, k / k.sum(), "same") * env * (1 + 3 * t))
    t = np.arange(int(sr * 0.12)) / sr; save("pop", np.sin(2 * np.pi * (900 - 4000 * t) * t) * np.exp(-t * 40))
    t = np.arange(int(sr * 0.8)) / sr; save("ding", (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 2640 * t)) * np.exp(-t * 5))
    t = np.arange(int(sr * 1.0)) / sr; save("boom", (np.sin(2 * np.pi * (60 * np.exp(-t * 2)) * t) + 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 8)) * np.exp(-t * 3))
    t = np.arange(int(sr * 1.2)) / sr; save("riser", np.convolve(rng.standard_normal(len(t)), np.ones(30) / 30, "same") * (t / t[-1]) ** 2 + 0.3 * np.sin(2 * np.pi * (200 + 600 * t) * t) * t)


def ts(x):
    x = max(0, x); return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


# ---------------------------------------------------------------- assemble
def assemble(s, clips, work):
    work.mkdir(parents=True, exist_ok=True)
    segs, events, speech, sfx, t = [], [], [], [], 0.0
    for i, (sc, clip) in enumerate(zip(s["scenes"], clips)):
        if clip is None:
            continue
        full = min(dur(clip), 10.5)
        mp3 = work / f"vo{i}.mp3"; W = tts(sc["say"], mp3); vd = dur(mp3)
        base = float(os.environ.get("VO_SPEED", "1.15" if os.environ.get("TTS", "edge") == "cf" else "1.0"))   # Aura-2 zeus sped up ~15% (punchy, like the first channel voice)
        micro = s.get("duration_seconds") == 10
        if micro and (len(s["scenes"]) != 1 or full < 7.5 or vd > 12.6):
            raise RuntimeError("A 10-second Short needs one source clip of at least 7.5 seconds and narration that fits")
        tempo = min(1.3, max(base, vd / (9.75 if micro else full * 1.12)))
        sd = vd / tempo
        seg_len = 10.0 if micro else max(3.0, sd + 0.12)
        cd = min(full, seg_len)
        stretch = max(1.0, seg_len / cd)              # slow the clip a little if the line runs past it
        segs.append((clip, cd, stretch))
        st = t + 0.04
        speech.append((st, mp3, tempo, sd))
        sw = sc["say"].split()
        if len(W) != len(sw):
            a, b = (W[0]["s"], W[-1]["e"]) if W else (0.05, vd - 0.05); stp = (b - a) / len(sw)
            W = [{"w": x, "s": a + k * stp, "e": a + (k + 1) * stp} for k, x in enumerate(sw)]
        else:
            W = [{"w": x, "s": y["s"], "e": y["e"]} for x, y in zip(sw, W)]
        keys = {k.upper().strip(".,!?") for kw in sc.get("keywords", []) for k in kw.split()}
        chunks, cur = [], []
        for wd in W:
            cur.append(wd)
            if len(cur) == 4 or wd["w"][-1] in ".,!?" or (len(cur) >= 3 and len(wd["w"]) > 5):
                chunks.append(cur); cur = []
        if cur: chunks.append(cur)
        for k, ch in enumerate(chunks):
            s0 = st + ch[0]["s"] / tempo
            e0 = st + (chunks[k + 1][0]["s"] / tempo if k + 1 < len(chunks) else ch[-1]["e"] / tempo + 0.3)
            words = [x["w"] for x in ch]
            col = ["{\\c&H00E5FF&}", "{\\c&H4CFF4C&}", "{\\c&HCC66FF&}", "{\\c&H3C3CFF&}"][len(events) % 4]
            if len(words) >= 2 and (len(events) % 2 == 0 or words[-1][-1:] in ".!?"):   # key word in CAPS + color, like the reference
                words[-1] = col + words[-1].upper() + "{\\c&HFFFFFF&}"
            if len(words) >= 3:
                txt = " ".join(words[:len(words) // 2]) + "\\N" + " ".join(words[len(words) // 2:])
            else:
                txt = " ".join(words)
            events.append((s0, e0, "Word", txt))
        if i > 0 and random.random() < 0.35:
            sfx.append((max(0, t - 0.25), sfx_file("whoosh"), 0.25))
        cues = sc.get("sfx") or []
        if isinstance(cues, str):
            cues = [{"name": cues, "at": sc.get("sfx_at", 5)}]
        for cue in cues[:3]:
            try:
                at = min(max(float(cue.get("at", 5)), 0.3), cd - 0.4) * stretch
            except Exception:
                at = 5.0
            if at < seg_len - 0.3:
                sfx.append((t + at, sfx_file(cue.get("name")), 0.55))
        t += seg_len
    T = round(t, 3)
    if s.get("hook_text") and os.environ.get("HOOK_TEXT"):
        sfx.append((0.0, sfx_file("pop"), 0.5))
        events.append((0.0, 2.2, "Hook", "{\\fscx130\\fscy130\\t(0,150,\\fscx100\\fscy100)}" + s["hook_text"].upper()))
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{FONT},66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,6,2,{CAP_ALIGN},90,90,{CAP_MARGIN},1
Style: Hook,{FONT},120,&H0000E5FF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,2,0,1,12,6,8,60,60,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(f"Dialogue: 0,{ts(a)},{ts(b)},{st_},,0,0,0,,{x}" for a, b, st_, x in sorted(events)) + "\n"
    (work / "captions.ass").write_text(ass, encoding="utf-8")

    # audio mix: narration on top, sfx, music ducked under speech
    inputs, af, mix = [], [], []
    k = 0
    for st, mp3, tempo, sd in speech:
        ms = int(st * 1000); inputs += ["-i", mp3]
        af.append(f"[{k}:a]asetrate={EDGE_SR * SHIFT:.0f},aresample=48000,atempo={tempo / SHIFT:.4f},acompressor=threshold=-18dB:ratio=3:attack=5:release=80:makeup=2,aformat=channel_layouts=stereo,volume=1.5,adelay={ms}|{ms},apad=whole_dur={T}[a{k}]")
        mix.append(f"[a{k}]"); k += 1
    sfx = [] if os.environ.get("SFX", "0") != "1" else sfx   # user wants music only, no sound effects
    for st, f, g in sfx:
        ms = int(st * 1000); inputs += ["-i", f]
        af.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={g},adelay={ms}|{ms},apad=whole_dur={T}[a{k}]")
        mix.append(f"[a{k}]"); k += 1
    md = D / "assets" / "music"
    moods = json.loads((md / "moods.json").read_text(encoding="utf-8")) if (md / "moods.json").exists() else {}
    pick = moods.get(str(s.get("music_mood", "")).lower()) or [p.stem for p in md.glob("*.mp3")]
    music = [md / f"{n}.mp3" for n in pick if (md / f"{n}.mp3").exists()]
    if music:
        inputs += ["-stream_loop", "-1", "-i", random.choice(music)]
        duck = "+".join(f"between(t,{a - 0.05:.2f},{a + d + 0.1:.2f})" for a, _, _, d in speech) or "0"
        af.append(f"[{k}:a]atrim=0:{T},asetpts=N/SR/TB,aresample=48000,aformat=channel_layouts=stereo,"
                  f"volume='if({duck},0.17,0.34)':eval=frame,afade=t=in:d=0.5,afade=t=out:st={T - 1}:d=1,apad=whole_dur={T}[a{k}]")
        mix.append(f"[a{k}]"); k += 1
    af.append("".join(mix) + f"amix=inputs={len(mix)}:duration=longest:normalize=0,asetpts=N/SR/TB,atrim=duration={T},"
              "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    (work / "agraph.txt").write_text(";".join(af), encoding="utf-8")
    sh(FF, "-v", "error", "-y", *inputs, "-filter_complex_script", work / "agraph.txt", "-map", "[aout]", "-t", T, work / "mix.wav")

    # video: each clip -> 1080x1920, small punch-in zoom at the start of each scene, concat, captions
    vin, vf = [], []
    for i, (clip, cd, stretch) in enumerate(segs):
        vin += ["-i", clip]
        L = cd * stretch
        z = "1.0+0.04*t/" + f"{L:.2f}"                 # slow push-in, no punch (story pacing)
        vf.append(f"[{i}:v]trim=0:{cd:.3f},setpts=(PTS-STARTPTS)*{stretch:.4f},fps=30,"
                  f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                  f"scale=w='1080*({z})':h='1920*({z})':eval=frame,crop=1080:1920,setsar=1,trim=0:{L:.3f}[v{i}]")
    fonts = os.environ.get("FONTS_DIR", str(D / "assets" / "fonts")).replace("\\", "/").replace(":", "\\:")
    subs = str(work / "captions.ass").replace("\\", "/").replace(":", "\\:")
    vf.append("".join(f"[v{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=0,"
              f"subtitles='{subs}':fontsdir='{fonts}',format=yuv420p[vout]")
    (work / "vgraph.txt").write_text(";".join(vf), encoding="utf-8")
    final = work / "final.mp4"
    sh(FF, "-v", "error", "-y", *vin, "-i", work / "mix.wav", "-filter_complex_script", work / "vgraph.txt",
       "-map", "[vout]", "-map", f"{len(segs)}:a", "-t", T, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
       "-r", "30", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final)
    sh(FF, "-v", "error", "-i", final, "-f", "null", "-")
    actual = dur(final)
    if s.get("duration_seconds") == 10 and abs(actual - 10) > 0.05:
        raise RuntimeError(f"Expected a 10-second render, got {actual:.3f}s")
    print("final", final, actual)
    return final, T


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script"); ap.add_argument("--clips"); ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--gate", action="store_true", help="print go/skip for the workflow and exit")
    a = ap.parse_args()
    if a.gate:
        why = pace_reason()
        print("skip: " + why if why else "go")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"go={'false' if why else 'true'}\n")
        return
    STATE.mkdir(exist_ok=True)
    hist = jload(STATE / "history.json", [])
    formats = jload(STATE / "formats.json", [])
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%d-%H%M%S")
    work = D / "work" / stamp
    work.mkdir(parents=True, exist_ok=True)
    result = {"t": time.time(), "stamp": stamp, "production": not a.no_upload}
    try:
        if not a.no_upload:
            why_stop = stop_reason()
            if why_stop:
                result["note"] = "stopped, no new clip: " + why_stop
                print(result["note"]); return
            refresh_stats(hist)
            if drain_queue(hist):
                result["note"] = "uploaded/limited from queue, no new episode this run"
                print(result["note"]); return
        queued = sorted((STATE / "script_queue").glob("*.json")) if LOOK == "anime" and not a.script else []
        used_q = None
        if a.script:
            s = jload(a.script, None); fmt = {"id": s.get("format", "test")}; why = "manual"
        elif queued and not os.environ.get("FORCE_FORMAT", "").strip():
            # Reviewed cloud-maintenance scripts go first; do not burn credits in the rendering loop.
            s = jload(queued[0], None); used_q = queued[0]
            fmt = next((f for f in formats if f["id"] == s.get("format")), {"id": s.get("format", "queued")}); why = "queued-script"
        elif LOOK == "anime" and not os.environ.get("FORCE_FORMAT", "").strip():
            raise QualityReject("script queue empty: cloud-maintenance must replenish state/script_queue before rendering")
        else:
            pool = [f for f in formats if f.get("look") == "anime"] if LOOK == "anime" else [f for f in formats if f.get("look") != "anime"]
            fmt, why = pick_format(pool, hist)
            forced = [f for f in formats if f["id"] == os.environ.get("FORCE_FORMAT", "").strip()]
            if forced:
                fmt, why = forced[0], "forced"
            if fmt is None:
                fmt = invent_format(pool, hist); fmt["look"] = LOOK if LOOK == "anime" else fmt.get("look"); formats.append(fmt)
            s = quality_script(fmt, hist)
        s["format"] = fmt["id"]; s["look"] = LOOK; result["look"] = LOOK
        result.update(format=fmt["id"], why=why, title=s["title"], quality=s.get("quality"))
        print("format", fmt["id"], why, "|", s["title"])
        (work / "script.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        native = LOOK == "anime" and s.get("duration_seconds") == 10
        if native and not a.no_upload and (s.get("mode") != "banter" or not used_q):
            raise QualityReject("Only reviewed modern dialogue can be published")
        if native and any(h.get("title") == s["title"] for h in hist):
            raise QualityReject("Already published")
        if native and len(s["scenes"]) != 1:
            raise QualityReject("One native clip requires one scene")
        for i, sc in enumerate([] if native else s["scenes"]):
            tts(sc["say"], work / f"vo{i}.mp3")
        if a.clips:
            clips = [Path(a.clips) / f"clip{i + 1}.mp4" for i in range(5)]
        else:
            prompts = [video_prompt(sc, s.get("characters"), native=native) for sc in s["scenes"]]
            if native:
                log = STATE / "meta_attempts.json"
                attempts = [t for t in jload(log, []) if time.time() - t < 86400]
                print("Meta requests tracked in past 24h:", len(attempts))
                log.write_text(json.dumps(attempts + [time.time()]), encoding="utf-8")
            (work / "prompts.json").write_text(json.dumps(prompts), encoding="utf-8")
            subprocess.run(["node.exe" if os.name == "nt" else "node", str(D / "gen_meta.mjs"), str(work / "prompts.json"), str(work / "clips")], check=False)
            clips = [work / "clips" / f"clip{i + 1}.mp4" for i in range(len(prompts))]
            micro = s.get("duration_seconds") == 10
            miss = [i for i, c in enumerate(clips) if not (c.exists() and dur(c) >= (7.5 if micro else 3.01))]
            if miss and jload(work / "clips" / "gen_result.json", {}).get("quota"):
                raise MetaQuota(f"meta.ai video quota exhausted ({len(prompts) - len(miss)}/{len(prompts)} clips)")
            if miss and len(miss) <= len(prompts) // 2:          # one retry pass for the scenes that failed
                (work / "retry.json").write_text(json.dumps([prompts[i] for i in miss]), encoding="utf-8")
                subprocess.run(["node.exe" if os.name == "nt" else "node", str(D / "gen_meta.mjs"), str(work / "retry.json"), str(work / "clips_retry")], check=False)
                for k, i in enumerate(miss):
                    r = work / "clips_retry" / f"clip{k + 1}.mp4"
                    if r.exists():
                        shutil.copy(r, clips[i])
        n = len(s["scenes"])
        if a.clips:
            clips = [Path(a.clips) / f"clip{i + 1}.mp4" for i in range(n)]
        micro = s.get("duration_seconds") == 10
        clips = [c if c.exists() and dur(c) >= (7.5 if micro else 3.01) else None for c in clips]
        got = sum(c is not None for c in clips); result["clips"] = got
        if got < (1 if micro else max(5, n - 2)) or clips[0] is None or clips[-1] is None:
            raise RuntimeError(f"only {got}/{n} clips")
        for i, c in enumerate(clips):                            # a missing middle scene reuses its neighbour's footage
            if c is None:
                clips[i] = clips[i - 1] or clips[i + 1]
        if native:
            final, T = native_short(clips[0], work, s["scenes"][0]["say"])
            result["audio"] = "native"
        else:
            final, T = assemble(s, clips, work)
        result["dur"] = T
        if not a.no_upload:
            try:
                vid = upload(final, s)
            except UploadLimit as e:
                mark_limited(str(e)); enqueue(final, s, why, stamp)
                if used_q:
                    used_q.unlink(missing_ok=True)  # safe now: the completed video is durably queued
                result["note"] = "upload limit: queued"; print(result["note"]); return
            result.update(id=vid, url=f"https://youtube.com/shorts/{vid}")
            print("UPLOADED", result["url"])
            hist.append({"id": vid, "t": time.time(), "format": fmt["id"], "title": s["title"], "why": why,
                         "cast": list((s.get("characters") or {}).keys())[:6]})
            if native:
                hist[-1]["dialogue"] = s["scenes"][0]["say"]
            if used_q:
                used_q.unlink(missing_ok=True)
    except QualityReject as e:
        if not a.no_upload and locals().get("used_q") and locals().get("native"):
            # A failed render must not block every subsequent story.
            failed = STATE / "script_failed" / used_q.name
            failed.parent.mkdir(exist_ok=True)
            used_q.rename(failed)
        result["error"] = f"quality reject, nothing made: {e}"; print(result["error"])
    except MetaQuota as e:          # the script stays first in the queue; no new clips until the pause ends
        mark_limited(str(e), hours=META_PAUSE_H); result["note"] = f"paused {META_PAUSE_H}h: {e}"; print(result["note"])
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"; print("ERROR", result["error"])
        # A timeout or expired session is not evidence of a bad script. Keep it for retry;
        # the Codex maintainer can quarantine a specifically refused premise after reviewing diagnostics.
        if not a.no_upload and result.get("error"):   # meta.ai / LLM out of quota usually fails twice in a row: pause instead of burning runs
            prev = [json.loads(l) for l in (STATE / "runs.jsonl").read_text(encoding="utf-8").splitlines()[-1:] if l.strip()] \
                if (STATE / "runs.jsonl").exists() else []
            if prev and prev[-1].get("error") and prev[-1].get("production", True) and result.get("error") and "edge tts" not in result["error"]:   # TTS outages are short: retry next tick, never pause
                mark_limited("2 failed runs in a row: " + result["error"])
    finally:
        (STATE / "history.json").write_text(json.dumps(hist[-500:], ensure_ascii=False, indent=1), encoding="utf-8")
        (STATE / "formats.json").write_text(json.dumps(formats, ensure_ascii=False, indent=1), encoding="utf-8")
        with open(STATE / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
    if result.get("error"):
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Family Secret Santa: draw names, make gift-tag pictures, write the text script.

Usage:
  python3 make_kit.py sample            # make sample.png (fake names, no secret)
  python3 make_kit.py build             # draw (once), make the kit in ~/Downloads/secret-santa-texts
  python3 make_kit.py build --redraw    # throw away the old draw and draw again

This program never prints who drew whom. The pairings are only in the
pictures and in draw.dat (base64, so a quick look does not show them).
"""
import base64, json, os, secrets, shlex, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
PEOPLE = Path(os.environ.get("SANTA_PEOPLE", HERE / "people.json"))
DRAW = HERE / "draw.dat"
KIT = Path.home() / "Downloads" / "secret-santa-texts"

SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
SANS = "/System/Library/Fonts/Avenir Next.ttc"   # index 2 Demi Bold, 8 Heavy
RED, PINE, CREAM, PAPER = "#a3192f", "#1f5c44", "#fbf6f4", "#fffaf0"
MUTE, META = "#6d5f60", "#4a3f40"


def load():
    if not PEOPLE.exists():
        sys.exit(f"{PEOPLE} not found. Copy people.example.json to people.json and fill it in.")
    cfg = json.loads(PEOPLE.read_text())
    ps = []
    for h, hh in enumerate(cfg["households"]):
        for p in hh:
            ps.append({**p, "h": h})
    names = [p["name"].lower() for p in ps]
    if len(set(names)) != len(names):
        sys.exit("Two people have the same name.")
    return cfg, ps


# ---------- the draw ----------
RNG = secrets.SystemRandom()   # OS CSPRNG (getentropy / urandom)


def valid(to, ps, no_swap):
    for g, r in enumerate(to):
        if r == g or ps[r]["h"] == ps[g]["h"]:
            return False
        if no_swap and to[r] == g:
            return False
    return True


def solve(ps, no_swap, max_tries=5_000_000):
    """Rejection sampling: a CSPRNG Fisher-Yates shuffle, kept only if it
    obeys every rule. Every valid draw has exactly the same chance."""
    n = len(ps)
    for tries in range(1, max_tries + 1):
        to = list(range(n))
        RNG.shuffle(to)            # Fisher-Yates with SystemRandom
        if valid(to, ps, no_swap):
            return to, tries
    return None, max_tries


def get_draw(cfg, ps, redraw):
    names = [p["name"] for p in ps]
    if DRAW.exists() and not redraw:
        pairs = json.loads(base64.b64decode(DRAW.read_text()))
        if sorted(pairs) != sorted(names):
            sys.exit("The people list changed since the draw. Run: build --redraw")
        print("Using the saved draw.")
        return pairs
    to, tries = solve(ps, cfg.get("no_swaps", True))
    if not to:
        sys.exit("No valid draw found. Check the households.")
    print(f"Random source: secrets.SystemRandom (OS CSPRNG). "
          f"Shuffles until a valid draw: {tries}.")
    pairs = {ps[i]["name"]: ps[to[i]]["name"] for i in range(len(ps))}
    DRAW.write_text(base64.b64encode(json.dumps(pairs).encode()).decode())
    print("Made a new draw. Nobody has seen it.")
    return pairs


# ---------- the picture ----------
def font(path, size, index=0):
    return ImageFont.truetype(path, size, index=index)


def fit(d, text, path, index, size, max_w):
    while size > 24:
        f = font(path, size, index)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return font(path, size, index)


def pretty(phone):
    d = "".join(c for c in phone if c.isdigit())[-10:]
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else phone


def partners(ps):
    """name -> list of (partner name, partner phone) in the same household"""
    return {p["name"]: [(q["name"], q.get("phone", "")) for q in ps
                        if q["h"] == p["h"] and q["name"] != p["name"]] for p in ps}


def advice(recipient, pmap):
    tips = [(n, ph) for n, ph in pmap.get(recipient, []) if ph]
    return tips[0] if tips else None


def tag_image(giver, recipient, cfg, banner=None):
    W, H = 1080, 1350
    L, R, T, B, cw, ch, hy = 150, 930, 390, 1150, 110, 100, 470
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 240], fill=RED)
    title = cfg.get("event") or "Family Secret Santa"
    d.text((W / 2, 122), title, fill="white", anchor="mm",
           font=fit(d, title, SERIF, 0, 76, W - 120))

    # string from the band to the tag hole
    pts = []
    for i in range(41):
        t = i / 40
        x0, y0, x1, y1, x2, y2, x3, y3 = W / 2, 240, W / 2 - 70, 300, W / 2 + 60, 380, W / 2, hy - 24
        x = (1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t ** 2 * x2 + t ** 3 * x3
        y = (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t ** 2 * y2 + t ** 3 * y3
        pts.append((x, y))

    shape = [(L + cw, T), (R - cw, T), (R, T + ch), (R, B), (L, B), (L, T + ch)]
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([(x, y + 20) for x, y in shape], fill=(60, 10, 20, 60))
    im.paste(shadow.filter(ImageFilter.GaussianBlur(22)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(im)
    d.polygon(shape, fill=PAPER, outline=RED, width=6)
    d.line(pts, fill=RED, width=6, joint="curve")
    d.ellipse([W / 2 - 22, hy - 22, W / 2 + 22, hy + 22], fill=CREAM, outline=RED, width=6)

    lead = f"{giver}, you’re Not-So-Secret Santa for"
    d.text((W / 2, 620), lead, fill=MUTE, anchor="mm", font=fit(d, lead, SANS, 2, 46, R - L - 80))
    d.text((W / 2, 790), recipient, fill=RED, anchor="mm", font=fit(d, recipient, SERIF, 0, 170, R - L - 90))
    meta = "  ·  ".join(x for x in [cfg.get("limit") and "Limit " + cfg["limit"], cfg.get("date")] if x)
    if meta:
        d.text((W / 2, 990), meta, fill=META, anchor="mm", font=fit(d, meta, SANS, 2, 44, R - L - 80))
    if banner:
        d.rectangle([0, 1196, W, 1276], fill="#fff3c4")
        d.text((W / 2, 1236), banner, fill="#4a3b00", anchor="mm", font=font(SANS, 40, 8))
    else:
        d.text((W / 2, 1250), "Merry Christmas!", fill=PINE, anchor="mm", font=font(SERIF, 52))
    return im


def message(giver, cfg, tip=None):
    ev = cfg.get("event") or "Family Secret Santa"
    lim = f" Gift limit is {cfg['limit']}." if cfg.get("limit") else ""
    ask = f" For gift ideas, ask {tip[0]} at {pretty(tip[1])}." if tip else ""
    return f"Hi {giver}! Your {ev} draw is in the picture.{lim}{ask}"


# ---------- the send script ----------
SEND_ONE = r'''send_one() { # phone text image name
  cp "$DIR/$3" "$STAGE/$3" || { echo "  Missing $3"; FAILED=$((FAILED+1)); return; }
  if osascript - "$1" "$2" "$STAGE/$3" "$SERVICE" <<'APPLESCRIPT'
on run argv
  set thePhone to item 1 of argv
  set theText to item 2 of argv
  set theFile to POSIX file (item 3 of argv)
  set svcName to item 4 of argv
  tell application "Messages"
    if svcName is "SMS" then
      set svc to 1st account whose service type = SMS
    else
      set svc to 1st account whose service type = iMessage
    end if
    set theBuddy to participant thePhone of svc
    send theFile to theBuddy
    delay 2
    send theText to theBuddy
  end tell
end run
APPLESCRIPT
  then echo "  Sent to $4"; else echo "  FAILED for $4"; FAILED=$((FAILED+1)); fi
  sleep 3
}'''


def script(rows, skipped):
    q = shlex.quote
    L = ["#!/bin/bash",
         "# Texts each person their Secret Santa picture from Messages on this Mac.",
         "# Made by ~/Projects/secret-santa/make_kit.py. Run: bash send-texts.sh",
         "# Non-iPhone people: SERVICE=SMS bash send-texts.sh (needs Text Message Forwarding)",
         "set -u",
         'DIR="$(cd "$(dirname "$0")" && pwd)"',
         'STAGE="$HOME/Pictures/secret-santa-send"',
         'SERVICE="${SERVICE:-iMessage}"',
         'mkdir -p "$STAGE"',
         "FAILED=0", "", SEND_ONE, "",
         f'echo "REAL DRAW: {len(rows)} texts via $SERVICE:"']
    L += [f"echo {q('  ' + r['name'] + '  ' + r['phone'])}" for r in rows]
    if skipped:
        L.append(f"echo {q('Not texted by this script: ' + ', '.join(skipped))}")
    L += ['read -r -p "Type yes to send: " ok', '[ "$ok" = "yes" ] || { echo "Nothing sent."; exit 0; }']
    L += [f"send_one {q(r['phone'])} {q(r['text'])} {q(r['file'])} {q(r['name'])}" for r in rows]
    L += ["echo",
          'if [ "$FAILED" -gt 0 ]; then echo "$FAILED failed. Check Messages for red Not Delivered marks."; '
          'else echo "All sent. Check Messages for any red Not Delivered marks."; fi', ""]
    return "\n".join(L)


def build(redraw):
    cfg, ps = load()
    pairs = get_draw(cfg, ps, redraw)
    KIT.mkdir(parents=True, exist_ok=True)
    (KIT / "manual").mkdir(exist_ok=True)
    rows, skipped = [], []
    pmap = partners(ps)
    for i, p in enumerate(ps, 1):
        fname = f"{i:02d}-{p['name']}.png"
        tip = advice(pairs[p["name"]], pmap)
        img = tag_image(p["name"], pairs[p["name"]], cfg)
        if p.get("text") and p.get("phone"):
            img.save(KIT / fname)
            rows.append({"name": p["name"], "phone": p["phone"], "file": fname,
                         "text": message(p["name"], cfg, tip)})
        else:
            img.save(KIT / "manual" / fname)
            skipped.append(p["name"])
    out = KIT / "send-texts.sh"
    out.write_text(script(rows, skipped))
    out.chmod(0o755)
    print(f"Kit: {KIT}")
    print(f"Script texts {len(rows)} people:")
    for r in rows:
        print(f"  {r['name']:8} {r['phone']}")
    print(f"Pictures kept back in manual/ (not texted): {', '.join(skipped) or 'none'}")


def sample():
    cfg, _ = load()
    out = HERE / "sample.png"
    tip = ("Their Spouse", "+17145550100")
    tag_image("Alex", "Your Match", cfg, banner="SAMPLE · not the real draw").save(out)
    print(out)
    print("Text that goes with it:", message("Alex", cfg, tip))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "sample":
        sample()
    elif cmd == "build":
        build("--redraw" in sys.argv)
    else:
        sys.exit(__doc__)

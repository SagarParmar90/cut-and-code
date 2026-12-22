"""Eased virtual camera for Cut & Code (push-ins, punch-ins, drifts, focus zooms).

Why: a linear 1.00 -> 1.01 zoom reads as "no move". Pro edits move the frame with
intent: a fast decelerating punch on the hook word, a slow push through an explanation,
a small pull-out before a new thought. Principles from LottieFiles motion-design-skill
and motionmaxxing (landing decelerates, leaving accelerates, overshoot is rare and late,
move starts oversize and settles) are encoded in the ease table below.
Original code, MIT-compatible. No third-party code is copied.
"""
import math

# name -> f(u) on 0..1. Landing eases decelerate; exit eases accelerate.
def _pow_out(p): return lambda u: 1 - (1 - u) ** p
def _pow_in(p): return lambda u: u ** p
def _pow_io(p): return lambda u: 0.5 * (2 * u) ** p if u < .5 else 1 - 0.5 * (2 * (1 - u)) ** p
def _bezier(x1, y1, x2, y2):
    # cubic-bezier(x1,y1,x2,y2) solved for x by bisection
    def f(u):
        if u <= 0: return 0.0
        if u >= 1: return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            t = (lo + hi) / 2
            x = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
            if x < u: lo = t
            else: hi = t
        t = (lo + hi) / 2
        return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t ** 3
    return f
def _late_overshoot(amount):
    # slow lean past the mark then settle (not a fast spring)
    b = _bezier(.22, 1, .36, 1)
    def f(u):
        return b(u) + amount * math.sin(math.pi * min(1, u * 1.25)) * (1 - u) ** 2 * (u > .35)
    return f

EASES = {
    "linear": lambda u: u,
    "softLand": _bezier(.16, 1, .3, 1),        # expo-out style, the default landing
    "snapSettle": _bezier(.05, .9, .1, 1),     # very fast start, long tail (hook punches)
    "silk": _pow_io(2.4),                      # slow push-ins / drifts (in-out)
    "accelExit": _bezier(.55, 0, 1, .45),      # leaving: accelerate
    "leanOver": _late_overshoot(.05),          # <9% overshoot, late
    "easeInOut": _bezier(.65, 0, .35, 1),
    "easeOut": _pow_out(3),
    "easeIn": _pow_in(3),
}

def ease(name, u):
    u = min(1.0, max(0.0, u))
    return EASES.get(name or "softLand", EASES["softLand"])(u)

def compile_moves(moves, dur):
    """moves: list of dicts -> keyframe list [{t,z,fx,fy,px,py,ease}] (seconds).
    A move: {type, amount, at, dur, focus:[x,y], ease, pan:[x,y]}.
    types: push-in, punch-in, pull-out, drift, hold, settle(=punch then creep)"""
    z = float(moves[0].get("from", 1.0)) if moves else 1.0
    keys = [{"t": 0.0, "z": z, "px": 0.0, "py": 0.0}]
    px = py = 0.0
    focus = next((m["focus"] for m in moves if m.get("focus")), None)
    if focus: keys[0]["fx"], keys[0]["fy"] = focus
    for m in moves:
        ty = m.get("type", "push-in")
        at = float(m.get("at", keys[-1]["t"]))
        d = float(m.get("dur", {"punch-in": 0.35, "settle": 0.4}.get(ty, max(0.4, dur - at))))
        d = max(1 / 24, min(d, max(1 / 24, dur - at)))
        amt = float(m.get("amount", {"punch-in": .16, "push-in": .10, "pull-out": .08, "drift": .04, "settle": .14, "hold": 0}.get(ty, .1)))
        if m.get("focus"): focus = m["focus"]
        if at > keys[-1]["t"] + 1e-6:
            keys.append({**keys[-1], "t": at, "ease": "linear"})
        pan = m.get("pan", [0, 0])
        if ty in ("push-in", "punch-in", "settle", "drift"): z2 = z * (1 + amt)
        elif ty == "pull-out": z2 = max(1.0, z / (1 + amt))
        else: z2 = z
        default_ease = {"punch-in": "snapSettle", "settle": "snapSettle", "push-in": "silk", "drift": "silk", "pull-out": "easeInOut", "hold": "linear"}.get(ty, "softLand")
        k = {"t": at + d, "z": min(4.0, z2), "px": px + pan[0], "py": py + pan[1], "ease": m.get("ease", default_ease)}
        if focus: k["fx"], k["fy"] = focus
        keys.append(k)
        z, px, py = k["z"], k["px"], k["py"]
        if ty == "settle":  # after the punch, creep on for the rest of the shot (never dead)
            rest = dur - (at + d)
            if rest > 0.15:
                keys.append({**k, "t": dur, "z": min(4.0, z * 1.035), "ease": "silk"})
                z = keys[-1]["z"]
    if keys[-1]["t"] < dur: keys.append({**keys[-1], "t": dur, "ease": "linear"})
    return keys

def pose(keys, t, W=1080, H=1920):
    """returns (z, fx, fy, px, py) at time t seconds inside the shot"""
    if t <= keys[0]["t"]:
        k = keys[0]; return k["z"], k.get("fx", W / 2), k.get("fy", H / 2), k.get("px", 0), k.get("py", 0)
    for a, b in zip(keys, keys[1:]):
        if t <= b["t"]:
            u = (t - a["t"]) / max(1e-6, b["t"] - a["t"])
            e = ease(b.get("ease"), u)
            lerp = lambda x, y: x + (y - x) * e
            fa = (a.get("fx", W / 2), a.get("fy", H / 2)); fb = (b.get("fx", fa[0]), b.get("fy", fa[1]))
            return lerp(a["z"], b["z"]), lerp(fa[0], fb[0]), lerp(fa[1], fb[1]), lerp(a.get("px", 0), b.get("px", 0)), lerp(a.get("py", 0), b.get("py", 0))
    k = keys[-1]; return k["z"], k.get("fx", W / 2), k.get("fy", H / 2), k.get("px", 0), k.get("py", 0)

def keys_for_shot(s, dur):
    """dur in seconds. Priority: explicit cam keyframes > move list > legacy zoom [a,b]."""
    if s.get("cam"): return s["cam"]
    if s.get("move"):
        mv = s["move"]; return compile_moves(mv if isinstance(mv, list) else [mv], dur)
    return None

def layout_rect(lay, t, dur, W=1080, H=1920):
    """Speaker card: (x, y, w, h, radius, amount) at t. Eases from the full frame into the card and, with `out`, back."""
    x, y, w, h = lay["card"]; din, dout = lay.get("in", .45), lay.get("out", 0)
    u = ease("softLand", t / din) if din else 1.0
    if dout: u *= 1 - ease("silk", (t - (dur - dout)) / dout)
    lerp = lambda a, b: a + (b - a) * u
    return lerp(0, x), lerp(0, y), lerp(W, w), lerp(H, h), lay.get("radius", 48) * u, u

def validate(s):
    ok = True
    if s.get("layout"):
        x, y, w, h = s["layout"]["card"]
        ok &= 0 <= x and 0 <= y and 200 <= w <= 1080 - x and 200 <= h <= 1920 - y
    for m in ([s["move"]] if isinstance(s.get("move"), dict) else s.get("move", [])):
        ok &= m.get("type", "push-in") in ("push-in", "punch-in", "pull-out", "drift", "hold", "settle")
        ok &= 0 <= float(m.get("amount", 0)) <= 1.5
        ok &= m.get("ease", "softLand") in EASES
    return bool(ok)

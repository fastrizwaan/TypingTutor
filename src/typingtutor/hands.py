"""The hands over the fingering chart: where each finger is at any moment, and how to draw it.

Places are in keys, from the top left corner of the first key. A finger goes by its home key; thumbs are "<" and ">"."""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Graphene, Gsk

BELOW = 1.5                                        # how far the hands show below the board
# The left hand on the home row: fingertip, a bend to the side at the middle joint, and knuckle. The arms come from
# the sides, so the hands lean in like / \ and the little finger, the shortest, still gets to its key.
LEFT = {"a": ((2.25, 2.62), -.08, (2.1, 4.4)), "s": ((3.25, 2.58), -.06, (2.9, 4.68)),
        "d": ((4.25, 2.56), -.01, (3.75, 4.77)), "f": ((5.25, 2.6), .05, (4.6, 4.92)),
        "<": ((6.1, 4.6), .15, (4.85, 6.15))}
PALM = [(1.9, 8.1), (2.35, 8.2), (2.85, 8.3), (3.25, 8.35), (3.5, 8.1)]     # where each of them runs to
AXIS = 13.5                                        # the right hand is the left one in a mirror
MIRROR = dict(zip("asdf<", ";lkj>"))
PAD = dict(zip("jkl;>", "456+>"))                  # the right hand moves over to the number pad
PAD_MOVE = (-7.75, -1)
HANDS = "asdf<", ";lkj>", "+654>"                  # from the little finger to the thumb
# How many rows each finger of a hand is lifted, in that order, when one of them goes to the row of figures
LIFTS = (1, .8, .5, 0, .1), (.9, 1, 1, 1, .4), (.8, 1, 1, 1, .4), (.5, .8, .9, 1, .4)

REACH, LATE, PRESS, HOLD, CYCLE, TIMES = .24, .16, .22, 1.5, 2.5, 4          # in seconds, and how often to show it


def fingers(pad=False):
    """Finger -> its fingertip, bend, knuckle and the end of its part of the palm, for a hand at rest."""
    all_of = {}
    for (name, (tip, bend, knuckle)), palm in zip(LEFT.items(), PALM):
        if not pad:
            all_of[name] = tip, bend, knuckle, palm
        dx, dy = PAD_MOVE if pad else (0, 0)
        right = PAD[MIRROR[name]] if pad else MIRROR[name]
        all_of[right] = (*((AXIS - x + dx, y + dy) if i != 1 else -bend for i, (x, y) in
                           enumerate((tip, (0, 0), knuckle, palm))),)
    return all_of


def ease(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def between(a, b, part):
    return a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part


def moment(t):
    """How far the finger has gone to its key after t seconds, from 0 to 1, and how far its press is, or None."""
    last = t >= CYCLE * (TIMES - 1)                # in the end it stays on the key
    t = t - CYCLE * (TIMES - 1) if last else t % CYCLE
    press = (t - REACH) / PRESS
    return ease(t / REACH) * (1 if last else 1 - ease((t - HOLD) / REACH)), press if 0 <= press < 1 else None


def done(t):
    return t > CYCLE * (TIMES - 1) + LATE + REACH + PRESS


def together(rest, goals):
    """The goals, and those of the fingers that go along. For the row of figures the whole hand is lifted, and the
    others hover over the row above their own. Only when the little finger reaches does the first stay, to feel
    for its bump."""
    along = {}
    for name, (_x, y) in goals.items():
        hand = next((h for h in HANDS if name in h), "")
        if y - rest[name][1] > -1.5:
            continue
        for other, lift in zip(hand, LIFTS[hand.index(name)]):
            if other not in goals:
                along[other] = rest[other][0] - .25 * lift, rest[other][1] - lift
    return {**goals, **along}


def place(tips, rest, goals, t):
    """Fingertips after t seconds, when they were at `tips` and those in `goals` have somewhere to go; then the
    presses going on, as finger -> how far. The first goal waits a moment for the second, which is Shift."""
    now, presses, all_goals = {}, {}, together(rest, goals)
    first = next(iter(goals), "")
    waiting = next((h for h in HANDS if first and first in h), "") if len(goals) > 1 else ""
    for name, home in rest.items():
        settled = between(tips[name], home, ease(t / REACH))
        if name not in all_goals:
            now[name] = settled
            continue
        late = LATE if name in waiting else 0
        part, press = moment(max(t - late, 0))
        start = tips[name] if t - late < REACH else home
        now[name] = between(start, all_goals[name], part)
        if press is not None and name in goals:
            presses[name] = press
    return now, presses


def _polygon(b, points):
    """Add a shape with these corners, turning the way circles do, so that together they make one."""
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(points, points[1:] + points[:1])) < 0:
        points = points[::-1]
    b.move_to(*points[0])
    for p in points[1:]:
        b.line_to(*p)
    b.close()


def _taper(b, p, r, q, s):
    """Add a shape from a circle round p to one round q."""
    b.add_circle(Graphene.Point().init(*p), r)
    b.add_circle(Graphene.Point().init(*q), s)
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy)
    if n < 1e-6:
        return
    nx, ny = -dy / n, dx / n
    _polygon(b, [(p[0] - nx * r, p[1] - ny * r), (q[0] - nx * s, q[1] - ny * s),
                 (q[0] + nx * s, q[1] + ny * s), (p[0] + nx * r, p[1] + ny * r)])


def draw(snap, x0, y0, u, tips, rest, active, skin, line, strength):
    """Draw the hands with fingertips at `tips`. Those in `active`, finger -> colour, stand out."""
    at = lambda p: (x0 + p[0] * u, y0 + p[1] * u)
    sides = [names for names in HANDS if all(n in rest for n in names)]
    bones = {}
    for names in sides:
        # a hand is one piece: the knuckles go along with the fingers, as far as those do on average
        dx, dy = (sum(tips[n][i] - rest[n][0][i] for n in names[:4]) / 4 for i in (0, 1))
        follow = lambda p, dx=dx, dy=dy: (p[0] + dx, p[1] + dy)
        for name in names:
            _home, bend, knuckle, palm = rest[name]
            knuckle = follow(knuckle)
            middle = between(knuckle, tips[name], .52)
            bones[name] = tips[name], (middle[0] + bend, middle[1]), knuckle, follow(palm)

    def outline(names, more):
        b, root = Gsk.PathBuilder(), {}
        for name in names:
            tip, middle, knuckle, palm = map(at, bones[name])
            size = u * (1.12 if name in "<>" else .88 if name in "a;+" else 1)
            root[name] = size * (.42 if name in "<>" else .37) + more
            _taper(b, tip, size * .25 + more, middle, size * .3 + more)
            _taper(b, middle, size * .3 + more, knuckle, root[name])
            _taper(b, knuckle, root[name], palm, size * .72 + more)
        for one, other in zip(names, names[1:]):   # skin joins the fingers, and the thumb to the first of them
            _taper(b, at(bones[one][2]), root[one], at(bones[other][2]), root[other])
        _polygon(b, [at(bones[n][2]) for n in names] + [at(bones[n][3]) for n in reversed(names)])      # the palm
        return b.to_path()

    def nail(name):
        tip, middle = at(bones[name][0]), at(bones[name][1])
        snap.save()
        snap.translate(Graphene.Point().init(*tip))
        snap.rotate(math.degrees(math.atan2(tip[1] - middle[1], tip[0] - middle[0])) + 90)
        rect = Gsk.RoundedRect()
        rect.init_from_rect(Graphene.Rect().init(-u * .13, -u * .18, u * .26, u * .3), u * .12)
        snap.push_rounded_clip(rect)
        pale = skin.copy()
        pale.red, pale.green, pale.blue = (v + (1 - v) * .45 for v in (skin.red, skin.green, skin.blue))
        snap.append_color(pale, rect.bounds)
        snap.pop()
        snap.restore()

    def creases(name):
        """Two short lines over the middle joint."""
        tip, middle = at(bones[name][0]), at(bones[name][1])
        n = math.hypot(tip[0] - middle[0], tip[1] - middle[1]) or 1
        dx, dy = (tip[0] - middle[0]) / n * u, (tip[1] - middle[1]) / n * u
        b = Gsk.PathBuilder()
        for along in (-.05, .07):
            x, y = middle[0] + dx * along, middle[1] + dy * along
            b.move_to(x - dy * .13, y + dx * .13)
            b.quad_to(x + dx * .05, y + dy * .05, x + dy * .13, y - dx * .13)
        snap.append_stroke(b.to_path(), Gsk.Stroke.new(max(u * .025, .7)), line)

    fill = Gsk.FillRule.WINDING
    top, bottom = y0 + 5.2 * u, y0 + (rows_below(rest) + BELOW) * u
    area = Graphene.Rect().init(x0 - 3 * u, y0 - 2 * u, 22 * u, bottom - y0 + 2 * u)
    stops = []
    for offset, alpha in ((0, 1), (1, 0)):
        stop = Gsk.ColorStop()
        colour = line.copy()
        colour.alpha = alpha
        stop.offset, stop.color = offset, colour
        stops.append(stop)
    snap.push_mask(Gsk.MaskMode.ALPHA)             # the arms fade away
    snap.append_linear_gradient(area, Graphene.Point().init(0, min(top, bottom - u * 1.5) + u * .4),
                                Graphene.Point().init(0, bottom), stops)
    snap.pop()
    snap.push_opacity(strength)                    # all at once, or overlaps would show
    for names in sides:
        snap.append_fill(outline(names, u * .035), fill, line)
        snap.append_fill(outline(names, 0), fill, skin)
        for name in names:
            creases(name)
            nail(name)
    snap.pop()
    for name, colour in active.items():
        x, y = at(tips[name])
        b = Gsk.PathBuilder()
        b.add_circle(Graphene.Point().init(x, y), u * .2)
        snap.append_fill(b.to_path(), fill, colour)
        snap.append_stroke(b.to_path(), Gsk.Stroke.new(max(u * .04, 1)), line)
    snap.pop()


def rows_below(rest):
    """How many rows of keys the board has."""
    return 4 if "4" in rest else 5

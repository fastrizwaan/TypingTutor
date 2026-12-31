"""PC speaker tunes: one square-wave voice, timed by the 18.2 Hz clock tick.

The Mail Coach's tune is the finale of Rossini's William Tell overture (1829, public domain), set here from
the first violins' part in the full score."""
import array
import threading

CLOCK, TICK = 1193180, 65536 / 1193180
RATE, LEVEL = 22050, 4500
SINK = "autoaudiosink"
MUSIC = ("firecracker", "coach")

# bars of 2/4 in E major, begun by two notes: a plain note is a semiquaver, "-" a short quaver, "=" longer
GALOP = """
    B3 B3 | B3- B3 B3 B3- B3 B3 | E4- F#4- G#4- B3 B3 | B3- B3 B3 E4- G#4 G#4 | F#4- D#4- B3- B3 B3
          | B3- B3 B3 B3- B3 B3 | E4- F#4- G#4- E4 G#4 | B4===== A4 G#4 F#4   | E4- G#4- E4-"""


def score(text, beats, up=0):
    """Notes by name -> [[timer divisor, ticks], ...], at so many crotchets a minute and octaves up."""
    semiquaver, notes = 15 / beats / TICK, []
    for name in text.replace("|", " ").split():
        pitch = name.rstrip("-=")
        key = "C C# D D# E F F# G G# A A# B".split().index(pitch[:-1]) + 12 * (int(pitch[-1]) + up)
        div = round(CLOCK / (440 * 2 ** ((key - 57) / 12)))
        if name.endswith("-"):
            notes += [[div, 1.5 * semiquaver], [0, .5 * semiquaver]]
        else:
            notes.append([div, max(1, name.count("=")) * semiquaver])
    return notes


def fuse():
    """A burning fuse: a tick-tock that climbs and quickens until it goes off."""
    steps, notes = "E3 G3 A3 B3 D4 E4 G4 A4 B4 D5 E5 G5 A5 B5 D6 E6".split(), []
    for i, (tick, tock) in enumerate(zip(steps, steps[1:])):
        notes += score(f"{tick}- {tock}-", 70 + 9 * i)
    return notes


TUNES = {
    "firecracker": fuse(),
    "coach": score(GALOP, 152) + score(GALOP, 152, up=2),
    "landed": score("B3 F3 B2==", 220),                # tumbles down
    "hit": score("E5 B5", 220),                        # hops up
    "miss": score("D#4 A3", 430),                      # a short, low stumble
}


def render(notes):
    """[[timer divisor, ticks], ...] -> 16-bit mono samples."""
    notes = [n for n in notes if n[1]]
    out, at = array.array("h"), 0
    for i, (div, ticks) in enumerate(notes):
        at += ticks
        n = round(at * TICK * RATE) - len(out)
        if not div:
            out.extend([0] * n)
            continue
        # a repeated note needs a breath, or two would sound like one long one
        rest = RATE // 125 if i + 1 < len(notes) and notes[i + 1][0] == div else 0
        step, edge, phase, before = CLOCK / div / RATE, RATE // 1000, 0.0, 0.0
        n -= rest
        for k in range(n):
            phase = (phase + step) % 1
            now = phase if phase < .5 else 1 - phase
            # the average of the square wave over this sample, so high notes don't alias
            out.append(int((now - before) / step * LEVEL * min(1, k / edge, (n - k) / edge)))
            before = now
        out.extend([0] * rest)
    return out


class Speaker:
    """One pipeline kept PLAYING with silence when idle, so short beeps start immediately,
    never clip on sink wake-up, and re-trigger on every held-key repeat."""

    CHUNK = 256                                     # ~11.6 ms at 22050 Hz

    def __init__(self, enabled, bell):
        self.enabled, self.bell = enabled, bell    # enabled() -> is sound switched on?
        self.tunes, self.samples = TUNES, {}
        self.gst = self.pipe = self.src = None
        self.playing = ""
        self.broken = not self.tunes
        self._lock = threading.Lock()
        self._data = None
        self._pos = 0
        self._pts = 0
        # Inaudible ±1 LSB (~-90 dBFS) keep-alive so PipeWire/hardware amps don't auto-mute after ~3s of zeros
        self._silence = array.array("h", (1 if i % 2 else -1 for i in range(self.CHUNK))).tobytes()

    def _open(self):
        if self.pipe or self.broken:
            return
        try:
            import gi
            gi.require_version("Gst", "1.0")
            from gi.repository import GLib, Gst
        except (ImportError, ValueError):
            self.broken = True
            return
        Gst.init(None)
        self.gst = Gst
        try:
            self.pipe = Gst.parse_launch(
                f"appsrc name=src is-live=true format=time block=false max-bytes={self.CHUNK * 8} "
                f"caps=audio/x-raw,format=S16LE,rate={RATE},channels=1,layout=interleaved "
                f"! audioconvert ! audioresample ! {SINK}")
        except GLib.Error:                            # a needed GStreamer plugin is missing
            self.broken = True
            return
        self.src = self.pipe.get_by_name("src")
        self.src.connect("need-data", self._feed)
        bus = self.pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message::error", lambda *_a: self.close())
        self._pts = 0
        self.pipe.set_state(Gst.State.PLAYING)

    def _feed(self, src, _length):
        with self._lock:
            if self._data is not None and self._pos < len(self._data):
                end = self._pos + self.CHUNK
                chunk = self._data[self._pos:end].tobytes()
                self._pos = end
                if self._pos >= len(self._data):
                    self._data = None
                    self._pos = 0
                    self.playing = ""
                if len(chunk) < len(self._silence):
                    chunk += self._silence[len(chunk):]
            else:
                chunk = self._silence
            pts = self._pts
            self._pts += self.CHUNK
        buf = self.gst.Buffer.new_wrapped(chunk)
        buf.pts = pts * self.gst.SECOND // RATE
        buf.duration = self.CHUNK * self.gst.SECOND // RATE
        src.emit("push-buffer", buf)

    def play(self, name):
        if not self.enabled():
            return
        if self.playing in MUSIC and name == "miss":  # not worth breaking off a tune
            return
        self._open()
        if self.broken:
            if name == "miss":
                self.bell()
            return
        if name not in self.samples:
            self.samples[name] = render(self.tunes[name])
        with self._lock:
            self._data = self.samples[name]
            self._pos = 0
            self.playing = name

    def stop(self):
        with self._lock:
            self._data = None
            self._pos = 0
            self.playing = ""

    def hush(self):
        """End the music but let a short effect finish."""
        with self._lock:
            if self.playing in MUSIC:
                self._data = None
                self._pos = 0
                self.playing = ""

    def close(self):
        """Let go of the audio device; the next sound opens it again."""
        self.stop()
        if self.pipe:
            self.pipe.get_bus().remove_signal_watch()
            self.pipe.set_state(self.gst.State.NULL)
            self.pipe = self.src = None

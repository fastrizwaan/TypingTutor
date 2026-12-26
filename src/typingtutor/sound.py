"""PC speaker tunes from Typing Tutor 4: one square-wave voice, timed by the 18.2 Hz clock tick."""
import array
import threading

CLOCK, TICK = 1193180, 65536 / 1193180
RATE, LEVEL = 22050, 4500
SINK = "autoaudiosink"
MUSIC = ("boomlet", "ship")

TUNES = {
    "boomlet": [[603, 2], [0, 0], [639, 2], [0, 0], [677, 2], [0, 0], [718, 2], [0, 0], [760, 2], [0, 0], [806, 2], [0, 0], [854, 2], [0, 0], [898, 2], [0, 0], [958, 2], [0, 0], [1015, 2], [0, 0], [1076, 2], [0, 0], [1140, 2], [0, 0], [1207, 2], [0, 0], [1279, 2], [0, 0], [1355, 2], [0, 0], [1436, 2], [0, 0], [1521, 2], [0, 0], [1612, 2], [0, 0], [1708, 2], [0, 0], [1796, 2], [0, 0], [1917, 2], [0, 0], [2031, 2], [0, 0], [2152, 2], [0, 0], [2280, 2], [0, 0], [2415, 2], [0, 0], [2559, 2], [0, 0], [2711, 2], [0, 0], [2873, 2], [0, 0], [3043, 2], [0, 0], [3224, 2], [0, 0], [3416, 2], [0, 0], [3592, 2], [0, 0], [3835, 2], [0, 0], [4063, 2], [0, 0], [4304, 2], [0, 0], [4560, 2], [0, 0], [4831, 2], [0, 0], [5119, 2], [0, 0], [5423, 2], [0, 0], [5746, 2], [0, 0], [6087, 2], [0, 0], [6449, 2], [0, 0], [6833, 2], [0, 0], [7185, 2], [0, 0], [7670, 2], [0, 0], [8126, 2], [0, 0], [8609, 2], [0, 0], [9121, 2], [0, 0], [9663, 2], [0, 0], [10238, 2], [0, 0], [10847, 2], [0, 0], [11492, 2], [0, 0], [12176, 2], [0, 0], [12900, 2], [0, 0], [13667, 2], [0, 0], [14370, 2], [0, 0], [15340, 2], [0, 0], [16253, 2], [0, 0], [17220, 2], [0, 0], [18244, 2], [0, 0], [19329, 2], [0, 0], [20476, 2], [0, 0], [21694, 2], [0, 0], [22985, 2], [0, 0], [24355, 2], [0, 0], [25804, 2], [0, 0], [27335, 2], [0, 0], [28744, 2], [0, 0], [30680, 2], [0, 0], [32511, 2], [0, 0], [34445, 2], [0, 0], [36488, 2], [0, 0]],
    "ship": [[4831, 1], [0, 0], [4831, 1], [0, 0], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [3619, 2], [0, 1], [3224, 2], [0, 1], [2873, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [3619, 2], [0, 1], [2873, 1], [0, 0], [2873, 1], [0, 0], [3224, 2], [0, 1], [3834, 2], [0, 1], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [4831, 2], [0, 1], [4831, 1], [0, 0], [4831, 1], [0, 0], [3619, 2], [0, 1], [3224, 2], [0, 1], [2873, 2], [0, 1], [3619, 1], [0, 0], [2873, 1], [0, 0], [2415, 5], [0, 0], [2415, 1], [0, 0], [2711, 1], [0, 0], [2873, 1], [0, 0], [3224, 1], [0, 0], [3619, 2], [0, 1], [2873, 2], [0, 1], [3619, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [1207, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [1207, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [898, 2], [0, 1], [806, 2], [0, 1], [718, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [1207, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [898, 2], [0, 1], [718, 1], [0, 0], [718, 1], [0, 0], [806, 2], [0, 1], [958, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [1207, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [1207, 2], [0, 1], [1207, 1], [0, 0], [1207, 1], [0, 0], [898, 2], [0, 1], [806, 2], [0, 1], [718, 2], [0, 1], [898, 1], [0, 0], [718, 1], [0, 0], [603, 5], [0, 0], [603, 1], [0, 0], [677, 1], [0, 0], [718, 1], [0, 0], [806, 1], [0, 0], [898, 2], [0, 1], [718, 2], [0, 1], [898, 2], [0, 1]],
    "landed": [[18241, 1], [0, 0], [16251, 1], [0, 0], [14478, 1], [0, 0]],
    "hit": [[1809, 1], [0, 0], [2031, 1], [0, 0], [2280, 1], [0, 0]],
    "miss": [[1140, 1], [0, 0]],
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

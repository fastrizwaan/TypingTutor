"""Little tunes and noises, made on the spot from written notes."""
import array
import math

RATE, LEVEL = 22050, 7000
SINK = "autoaudiosink"
STEPS = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}

# seconds for one beat, then notes: name, octave and (after a colon) beats; "-" is a rest
TUNES = {
    "slip": (.05, "D3 -:.5"),
    "shoo": (.05, "E5 A5 B5:2"),
    "dark": (.14, "A4 F4 D4 B3:3"),
    "firefly": (.11, "B5 F#6 D6 F#6 -:2 A5 E6 C#6 E6 -:2 G5 D6 B5 D6 -:2 F#5 C#6 E6 A6:4 -:2 "
                     "B5 F#6 D6 F#6 -:2 G5 E6 C#6 A5 -:2 B5:6"),
    "hawkmoth": (.17, "E3:2 B3 G3 B3 -  D3:2 A3 F#3 A3 -  C3:2 G3 E3 G3 -  B2:2 F#3 D#3 F#3 -  "
                      "E3:2 B3 G3 E4 D4  C4:2 A3 F#3 A3 -  G3 F#3 E3 D#3 F#3 B2  E3:5"),
    "morning": (.13, "G4 B4 D5 E5:2 D5 G5:4"),
    "finish": (.16, "D5:2 A4 B4 G4:2 D4:4")}
MUSIC = ("firefly", "hawkmoth")           # may go on for a while; everything else is brief


def pitch(note):
    """"F#4" -> its frequency."""
    name, octave = note[:-1], int(note[-1])
    return 440 * 2 ** ((STEPS[name[0]] + name.count("#")) / 12 + octave - 4)


def render(tune):
    """A tune as 16-bit mono samples: soft plucked notes that ring for as long as they last."""
    beat, notes = tune
    out = array.array("h")
    for item in notes.split():
        name, _, beats = item.partition(":")
        n = round(float(beats or 1) * beat * RATE)
        if name == "-":
            out.extend([0] * n)
            continue
        w = 2 * math.pi * pitch(name) / RATE
        for i in range(n):
            fade = min(1, i / 90, (n - i) / 200) * math.exp(-2.2 * i / n)
            out.append(int(LEVEL * fade * (math.sin(w * i) + .35 * math.sin(2 * w * i) + .15 * math.sin(3 * w * i))))
    return out


class Speaker:
    """Plays one sound at a time. The pipeline rests in READY between sounds, which keeps the audio
    device open so that short ones start promptly."""

    def __init__(self, enabled, bell):
        self.enabled, self.bell = enabled, bell    # enabled() -> is sound switched on?
        self.samples, self.playing = {}, ""
        self.gst = self.pipe = None
        self.broken = False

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
                f"appsrc name=src format=time caps=audio/x-raw,format=S16LE,rate={RATE},channels=1,"
                f"layout=interleaved ! audioconvert ! audioresample ! {SINK}")
        except GLib.Error:                          # a GStreamer plugin is missing
            self.broken = True
            return
        self.src = self.pipe.get_by_name("src")
        self.src.set_property("max-bytes", 0)
        bus = self.pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_a: self.stop())
        bus.connect("message::error", lambda *_a: self.close())
        self.pipe.set_state(Gst.State.READY)

    def play(self, name):
        if not self.enabled():
            return
        if self.playing in MUSIC and name == "slip":
            return                                  # not worth breaking off a tune
        self._open()
        if self.broken:
            if name == "slip":
                self.bell()
            return
        self.stop()
        if name not in self.samples:
            self.samples[name] = render(TUNES[name])
        data = self.samples[name]
        buf = self.gst.Buffer.new_wrapped(data.tobytes())
        buf.pts, buf.duration = 0, len(data) * self.gst.SECOND // RATE
        self.playing = name
        self.pipe.set_state(self.gst.State.PLAYING)
        self.src.emit("push-buffer", buf)
        self.src.emit("end-of-stream")

    def stop(self):
        if self.playing:
            self.playing = ""
            self.pipe.set_state(self.gst.State.READY)
            bus = self.pipe.get_bus()               # forget messages about the sound just ended
            bus.set_flushing(True)
            bus.set_flushing(False)

    def hush(self):
        """End a tune, but let a brief sound finish."""
        if self.playing in MUSIC:
            self.stop()

    def close(self):
        """Let go of the audio device; the next sound opens it again."""
        self.playing = ""
        if self.pipe:
            self.pipe.get_bus().remove_signal_watch()
            self.pipe.set_state(self.gst.State.NULL)
            self.pipe = None

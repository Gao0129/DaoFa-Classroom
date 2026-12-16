"""Generate the classroom chime. No external assets or dependencies."""
import math
import struct
import wave
from pathlib import Path


def make_bell(destination):
    with wave.open(str(destination), "wb") as output:
        output.setparams((1, 2, 22050, 0, "NONE", ""))
        for frequency in (784, 988, 1175):
            frames = bytearray()
            for i in range(10584):
                t = i / 22050
                angle = 2 * math.pi * t * frequency
                envelope = min(1, t / .012) * math.exp(-4 * t) * min(1, (.48 - t) / .06)
                value = int(21800 * envelope * (math.sin(angle) + .18 * math.sin(2 * angle)))
                frames.extend(struct.pack("<h", value))
            output.writeframes(frames)


if __name__ == "__main__":
    make_bell(Path(__file__).with_name("bell.wav"))

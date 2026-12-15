#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Run with the internal PCM idle, before and after deep suspend."""
from pathlib import Path
import subprocess
import sys
import time


def main():
    status = Path("/proc/asound/uConsole/pcm0p/sub0/status")
    if not status.exists() or status.read_text().strip() != "closed":
        sys.exit("Internal PCM missing or busy. Pause playback and let it close.")
    # Discard first-open cost (RP1 unmutes gradually). Bypass the desktop mixer.
    for duration in (1, 4):
        start = time.monotonic()
        subprocess.run(["aplay", "-q", "-D", "hw:uConsole,0", "-t", "raw",
                        "-f", "S16_LE", "-c", "2", "-r", "48000",
                        "--period-size=1024", "--buffer-size=4096",
                        "--fatal-errors", "-d", str(duration), "/dev/zero"],
                       check=True, timeout=duration + 3)
        elapsed = time.monotonic() - start
    print(f"{duration}s of silence in {elapsed:.3f}s (~{48000*duration/elapsed:.0f} frames/s)")
    if abs(elapsed - duration) > 0.15:
        sys.exit("Unexpected RP1 playback speed")


if __name__ == "__main__":
    main()

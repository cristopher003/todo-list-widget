"""Sound playback via freedesktop sound theme."""

import subprocess


def play_sound(sound_name: str = "dialog-information"):
    try:
        subprocess.Popen(
            ["canberra-gtk-play", "-i", sound_name],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass

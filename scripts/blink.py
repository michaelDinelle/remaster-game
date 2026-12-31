#!/usr/bin/env python3
"""Finds flicker that no still picture shows: patches that jump in one picture of a film and jump back in the next.

    blink.py FILM... [--out FOLDER]

Film with the camera creeping, about a tenth of a point per picture, so that two neighbours ought to look the same; at normal
speed the grain of a wall sliding past looks like flicker. Needs ffmpeg, numpy and Pillow. For each film it says how much blinks
and how the worst patch runs over time, and draws NAME-blink.png: the picture, what jumped in it, and where it blinks most.
What is meant to move (a waterfall, fire) is reported too: look at the map before you believe the number."""
import argparse, pathlib, subprocess
import numpy as np
from PIL import Image

W, H, P = 960, 540, 20  # everything is measured at this size, in patches of P x P points


def blink(film, out):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', film, '-vf', f'scale={W}:{H},format=rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)  # ponytail: the whole film in memory, 1.5 MB a picture; read in pieces beyond a minute
    if len(f) < 3:
        return print(f'{film}: too short')
    b = np.stack([x.reshape(H // P, P, W // P, P, 3).mean((1, 3, 4)) for x in f.astype(np.float32)])
    jump, moved = b[1:-1] - (b[:-2] + b[2:]) / 2, np.abs(b[2:] - b[:-2])
    hit = np.where((np.abs(jump) > 4) & (np.abs(jump) > 1.2 * moved), jump, 0)  # out and back again, not a passing edge
    t, y, x = np.unravel_index(np.abs(hit).argmax(), hit.shape)
    print(f'{film}: {len(f)} pictures, {(hit != 0).sum()} blinks in {(hit != 0).any((1, 2)).sum()} of them')
    if not hit.any():
        return
    print(f'  strongest in picture {t + 1} at {x * P},{y * P}; that patch over time:', *b[max(0, t - 7) : t + 10, y, x].round().astype(int))
    a = f[t : t + 3].astype(np.float32)
    heat = np.kron(np.clip(np.abs(hit).sum(0) * 3, 0, 255), np.ones((P, P)))[..., None].repeat(3, 2)
    name = pathlib.Path(out or pathlib.Path(film).parent) / f'{pathlib.Path(film).stem}-blink.png'
    Image.fromarray(np.concatenate([a[1], np.clip(np.abs(a[1] - (a[0] + a[2]) / 2) * 5, 0, 255), heat], 1).astype(np.uint8)).save(name)
    print(f'  {name}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('film', nargs='+')
    p.add_argument('--out')
    o = p.parse_args()
    for film in o.film:
        blink(film, o.out)

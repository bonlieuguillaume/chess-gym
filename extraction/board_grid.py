"""Trouve le cadre de l'échiquier (x, y, taille en pixels) dans une vidéo 640x360."""
import subprocess

import numpy as np


def _profiles(video, duration, samples=15):
    ex, ey = np.zeros(360), np.zeros(360)
    for k in range(1, samples + 1):
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", str(duration * k / (samples + 1)), "-i", video,
             "-frames:v", "1", "-vf", "scale=640:360", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True).stdout
        b = np.frombuffer(raw, np.uint8).reshape(360, 640, 3).astype(int)[:, :360]
        ex[1:] += np.median(np.abs(np.diff(b, axis=1)).sum(2), axis=0)
        ey[1:] += np.median(np.abs(np.diff(b, axis=0)).sum(2), axis=1)
    return ex, ey


def _fit(e):
    """Peigne de 9 lignes régulières ; moyenne des solutions quasi équivalentes."""
    # lissage triangulaire : une ligne nette à ±1 pixel compte presque autant
    e = np.convolve(e, [0.5, 1, 0.5], "same")
    grid = np.arange(360)
    sols = []
    for pitch in np.arange(42.5, 45.3, 0.05):
        for origin in np.arange(0, 12, 0.25):
            xs = origin + pitch * np.arange(9)
            if xs[-1] <= 361:
                sols.append((np.interp(xs[1:-1], grid, e).sum(), origin, pitch))
    top = max(sols)[0]
    good = np.array([(o, p) for s, o, p in sols if s >= 0.99 * top])
    return good.mean(axis=0)


def find_grid(video):
    duration = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
        capture_output=True, text=True).stdout)
    ex, ey = _profiles(video, duration)
    (x, px), (y, py) = _fit(ex), _fit(ey)
    return round(float(x), 2), round(float(y), 2), round(float(px + py) / 2 * 8, 2)

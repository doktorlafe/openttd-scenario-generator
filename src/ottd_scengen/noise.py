"""Vectorised gradient noise, fBm, ridged noise and domain warping (numpy)."""
import numpy as np


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def perlin(x, y, rng_perm):
    """2D Perlin noise at float coordinates x, y (arrays). Returns ~[-1, 1]."""
    p = rng_perm
    xi = np.floor(x).astype(np.int64)
    yi = np.floor(y).astype(np.int64)
    xf = x - xi
    yf = y - yi
    xi &= 255
    yi &= 255
    angles = (p[(p[(xi[..., None] + np.array([0, 1, 0, 1])) & 255] +
                 (yi[..., None] + np.array([0, 0, 1, 1]))) & 255] / 256.0) * 2 * np.pi
    gx, gy = np.cos(angles), np.sin(angles)
    dx = xf[..., None] - np.array([0, 1, 0, 1])
    dy = yf[..., None] - np.array([0, 0, 1, 1])
    dots = gx * dx + gy * dy
    u, v = _fade(xf), _fade(yf)
    a = dots[..., 0] + u * (dots[..., 1] - dots[..., 0])
    b = dots[..., 2] + u * (dots[..., 3] - dots[..., 2])
    return (a + v * (b - a)) * 1.41421356


class Noise:
    def __init__(self, rng: np.random.Generator):
        self.perm = np.tile(rng.permutation(256), 2)
        self.offsets = rng.uniform(0, 1000, size=(32, 2))

    def fbm(self, x, y, octaves=6, lacunarity=2.0, gain=0.5, ridged=False):
        total = np.zeros_like(x, dtype=np.float64)
        amp, freq, norm = 1.0, 1.0, 0.0
        for o in range(octaves):
            ox, oy = self.offsets[o % len(self.offsets)]
            n = perlin(x * freq + ox, y * freq + oy, self.perm)
            if ridged:
                n = 1.0 - np.abs(n)
                n = n * n * 2 - 1
            total += amp * n
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm

    def warped(self, x, y, strength=0.6, **kw):
        wx = self.fbm(x + 5.2, y + 1.3, octaves=4)
        wy = self.fbm(x + 9.7, y + 2.8, octaves=4)
        return self.fbm(x + strength * wx, y + strength * wy, **kw)

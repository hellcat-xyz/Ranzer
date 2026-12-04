"""Font-aware, two-color least-squares renderer for Ranzer."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import os
import shutil
import subprocess
import string

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASCII = ' ' + string.digits + string.ascii_letters + string.punctuation
QUADRANTS = ' ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█'
# Rec. 709 channel weights, softened so saturated color edges remain visible.
WEIGHTS = np.array([.27, .56, .17], np.float32)


def find_font(font=None):
    if font:
        try:
            ImageFont.truetype(font, 48)
        except OSError as exc:
            raise RuntimeError(f'Cannot load font: {font}') from exc
        return font
    candidates = [str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'consola.ttf'),
                  '/System/Library/Fonts/Menlo.ttc',
                  'DejaVuSansMono.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
                  '/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf',
                  '/usr/share/fonts/dejavu/DejaVuSansMono.ttf',
                  'LiberationMono-Regular.ttf', '/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf']
    # Fontconfig resolves distribution-specific paths and installed user fonts.
    if os.name != 'nt' and shutil.which('fc-match'):
        for family in ('DejaVu Sans Mono', 'monospace'):
            try:
                path = subprocess.check_output(['fc-match', '-f', '%{file}', family],
                                               text=True, timeout=3, stderr=subprocess.DEVNULL).strip()
                if path:
                    candidates.append(path)
            except (OSError, subprocess.SubprocessError):
                pass
    for candidate in candidates:
        try:
            loaded = ImageFont.truetype(candidate, 48)
            if abs(loaded.getlength('i') - loaded.getlength('M')) <= 1:
                return candidate
        except OSError:
            continue
    raise RuntimeError('No supported monospace font found. On Fedora install dejavu-sans-mono-fonts and fontconfig; otherwise pass --font with a .ttf or .otf path, or use --mode block.')


@lru_cache(maxsize=12)
def templates(font_path, detail, glyph_set):
    """Rasterize printable ASCII; use idealized masks for geometric Unicode."""
    sw, sh = detail, detail * 2
    font = ImageFont.truetype(font_path, 48)
    ascent, descent = font.getmetrics()
    width, height = max(1, round(font.getlength('M'))), ascent + descent
    if abs(font.getlength('i') - font.getlength('M')) > 1:
        raise RuntimeError('--font must be a monospace font.')
    glyphs, masks = [], []
    for char in ASCII:
        im = Image.new('L', (width, height), 0)
        ImageDraw.Draw(im).text((0, ascent), char, font=font, fill=255, anchor='ls')
        mask = np.asarray(im.resize((sw, sh), Image.Resampling.BOX), dtype=np.float32) / 255
        glyphs.append(char); masks.append(mask)
    if glyph_set != 'ascii':
        for idx, char in enumerate(QUADRANTS[1:], 1):
            mask = np.array([(idx >> j) & 1 for j in range(4)], np.float32).reshape(2, 2)
            masks.append(cv2.resize(mask, (sw, sh), interpolation=cv2.INTER_NEAREST)); glyphs.append(char)
    if glyph_set == 'extended':
        # Braille uses idealized dot coverage, not the selected font's fallback glyphs.
        weights = (1, 8, 2, 16, 4, 32, 64, 128)
        for idx in range(1, 256):
            mask = np.array([bool(idx & v) for v in weights], np.float32).reshape(4, 2)
            masks.append(cv2.resize(mask, (sw, sh), interpolation=cv2.INTER_AREA if sh < 4 else cv2.INTER_NEAREST)); glyphs.append(chr(0x2800 + idx))
    a = np.asarray(masks, dtype=np.float32).reshape(len(masks), -1)
    mean = a.mean(axis=1)
    centered = a - mean[:, None]
    variance = np.einsum('ij,ij->i', centered, centered)
    return ''.join(glyphs), a, mean, centered, variance


class UltraRenderer:
    """Fit foreground and background independently for each candidate glyph.

    Uses batched native OpenCV matrix multiplication and bounded working memory.
    Temporal stabilization penalizes glyph changes, not changes in video colors.
    """
    def __init__(self, font=None, detail=3, glyph_set='hybrid', stability=0.08, sharpen=0.0, contrast=0.0):
        self.font = find_font(font)
        self.detail = detail
        self.glyph_set = glyph_set
        self.stability = stability
        self.sharpen = sharpen
        self.contrast = contrast
        self.previous = None
        self.glyphs, self.masks, self.mean, self.centered, self.variance = templates(self.font, detail, glyph_set)

    def reset(self):
        self.previous = None

    def raster(self, frame, w, h):
        sw, sh = self.detail, self.detail * 2
        interp = cv2.INTER_AREA if w*sw <= frame.shape[1] and h*sh <= frame.shape[0] else cv2.INTER_LINEAR
        rgb = cv2.cvtColor(cv2.resize(frame, (w*sw, h*sh), interpolation=interp), cv2.COLOR_BGR2RGB)
        if self.contrast:
            lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
            local = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lab[..., 0])
            lab[..., 0] = cv2.addWeighted(lab[..., 0], 1-self.contrast, local, self.contrast, 0)
            rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
        if self.sharpen:
            rgb = cv2.addWeighted(rgb, 1+self.sharpen, cv2.GaussianBlur(rgb, (0, 0), .8), -self.sharpen, 0)
        p = rgb.reshape(h, sh, w, sw, 3).transpose(0, 2, 1, 3, 4).reshape(w*h, sw*sh, 3).astype(np.float32) / 255
        n = len(p); k = len(self.glyphs); samples = sw*sh
        chosen = np.empty(n, np.int32); foreground = np.empty((n, 3), np.uint8); background = np.empty_like(foreground)
        old = self.previous.ravel() if self.previous is not None and self.previous.shape == (h, w) else None
        mean = self.mean[None, :, None]; var = self.variance[None, :, None]
        # A small preference for real ASCII only breaks near-ties; it does not dominate reconstruction error.
        penalty = np.array([0 if ord(c) < 128 else .000025 for c in self.glyphs], np.float32)
        for start in range(0, n, 384):
            x = p[start:start+384]; b = len(x)
            avg = x.mean(axis=1)[:, None, :]
            # Covariance of each glyph coverage with each RGB channel.
            cov = cv2.gemm(x.transpose(0, 2, 1).reshape(b*3, samples), self.centered, 1, None, 0, flags=cv2.GEMM_2_T).reshape(b, 3, k).transpose(0, 2, 1)
            slope = cov / np.maximum(var, 1e-8)
            bg = np.clip(avg - mean*slope, 0, 1)
            fg = np.clip(avg + (1-mean)*slope, 0, 1)
            d = fg-bg
            # Squared residual minus the constant input variance. Score the actual clipped colors.
            err = ((samples*(bg + mean*d - avg)**2 + var*d*d - 2*d*cov) * WEIGHTS).sum(axis=2)
            err += samples * penalty
            if old is not None and self.stability:
                # At most a small normalized error advantage for the prior glyph.
                # This encourages stable symbols while colors still follow each new frame.
                err[np.arange(b), old[start:start+b]] -= samples * self.stability * .0025
            best = err.argmin(axis=1); idx = np.arange(b)
            chosen[start:start+b] = best
            foreground[start:start+b] = np.rint(fg[idx,best]*255).astype(np.uint8)
            background[start:start+b] = np.rint(bg[idx,best]*255).astype(np.uint8)
        self.previous = chosen.reshape(h, w).copy()
        return chosen.reshape(h,w), foreground.reshape(h,w,3), background.reshape(h,w,3), self.glyphs

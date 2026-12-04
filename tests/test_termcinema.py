import json
from unittest.mock import patch
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import ranzer as tc
from ranzer_ultra import UltraRenderer, find_font
from ranzer_audio import tempo_filter


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.random.default_rng(4).integers(0, 256, (48, 64, 3), dtype=np.uint8)

    def test_all_modes_and_colors(self):
        for mode in tc.MODES:
            for color in tc.COLORS:
                with self.subTest(mode=mode, color=color):
                    out = tc.render(self.frame, 8, 4, mode, color)
                    self.assertEqual(out.count('\r\n'), 3)
                    self.assertIn(tc.RESET, out)

    def test_solid_colors(self):
        for glyph_set in ('ascii', 'hybrid', 'extended'):
            r = UltraRenderer(glyph_set=glyph_set)
            frame = np.full((48,64,3), [22,90,200], np.uint8)
            chars, fg, bg, glyphs = r.raster(frame, 8, 4)
            self.assertTrue(np.all(bg == [200,90,22]))
            self.assertEqual(chars.shape, (4,8))
            r.reset(); self.assertIsNone(r.previous)

    def test_font_matching(self):
        r = UltraRenderer(detail=4, glyph_set='ascii', stability=0)
        index = r.glyphs.index('X')
        mask = r.masks[index].reshape(8,4,1)
        target = np.rint(mask*np.array([220,200,180]) + (1-mask)*np.array([30,50,70])).astype(np.uint8)
        chars,fg,bg,glyphs = r.raster(target[...,::-1].copy(),1,1)
        fit = r.masks[chars[0,0]].reshape(8,4,1)*fg[0,0] + (1-r.masks[chars[0,0]].reshape(8,4,1))*bg[0,0]
        self.assertLess(np.mean((fit-target)**2), 2.0)

    def test_brand_and_legacy_entry(self):
        import termcinema
        self.assertIs(termcinema.main, tc.main)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as error:
            tc.main(['--version'])
        self.assertEqual(error.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), 'Ranzer 2.0.1')

    def test_fontconfig_fallback(self):
        import ranzer_ultra as ultra
        if __import__('os').name == 'nt':
            self.skipTest('Fontconfig is a Unix fallback')
        from types import SimpleNamespace
        mock_font = SimpleNamespace(getlength=lambda char: 24)
        def load(path, size):
            if path == '/mock/fedora/Mono.ttf':
                return mock_font
            raise OSError('not installed')
        with patch.object(ultra.shutil, 'which', return_value='/usr/bin/fc-match'), patch.object(ultra.subprocess, 'check_output', return_value='/mock/fedora/Mono.ttf'), patch.object(ultra.ImageFont, 'truetype', side_effect=load):
            self.assertEqual(find_font(), '/mock/fedora/Mono.ttf')

    def test_audio_tempo(self):
        self.assertEqual(tempo_filter(.25), 'atempo=0.5,atempo=0.5')
        self.assertEqual(tempo_filter(4), 'atempo=2,atempo=2')

    def test_resize_and_stability(self):
        r=UltraRenderer(detail=2)
        r.raster(self.frame,8,4); r.raster(self.frame,8,4)
        self.assertEqual(r.raster(self.frame,5,3)[0].shape, (3,5))

    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            video=Path(d)/'sample.avi'; cast=Path(d)/'sample.cast'
            writer=cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*'MJPG'),10,(64,48))
            self.assertTrue(writer.isOpened())
            for _ in range(4): writer.write(self.frame)
            writer.release()
            self.assertEqual(tc.main([str(video),'--preset','ultra','--width','8','--height','4','--export',str(cast)]),0)
            rows=[json.loads(x) for x in cast.read_text(encoding='utf-8').splitlines()]
            self.assertEqual(rows[0]['version'],2)
            self.assertEqual(rows[0]['title'], 'Ranzer')
            self.assertEqual(sum(x[2].startswith(tc.HOME) for x in rows[1:]),4)


if __name__ == '__main__': unittest.main()

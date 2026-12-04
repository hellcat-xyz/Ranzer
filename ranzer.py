#!/usr/bin/env python3
"""Ranzer: full-color terminal video renderer and asciicast exporter."""
from __future__ import annotations

import argparse
import contextlib
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ESC = '\x1b['
RESET = ESC + '0m'
HOME = ESC + 'H'
CLEAR = ESC + '2J'
__version__ = '2.0.1'
MODES = ('ascii', 'braille', 'quadrant', 'block', 'adaptive')
PRESETS = {
    'fast': ('block', 2, 'hybrid', 0.0),
    'hd': ('quadrant', 2, 'hybrid', 0.0),
    'ultra': ('adaptive', 3, 'hybrid', 0.08),
    'cinematic': ('adaptive', 4, 'hybrid', 0.16),
    'insane': ('adaptive', 4, 'extended', 0.08),
}
COLORS = ('truecolor', '256', 'mono')
RAMP = ' .,:;irsXA253hMHGS#9B&@'
QUADRANTS = ' ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█'
# xterm palette (the configurable first 16 colors are deliberately excluded).
_LEVELS = np.array([0, 95, 135, 175, 215, 255], dtype=np.int32)
_PALETTE = np.array([(r,g,b) for r in _LEVELS for g in _LEVELS for b in _LEVELS] + [(v,v,v) for v in range(8,239,10)], dtype=np.int32)
_NEAREST_LEVEL = np.abs(np.arange(256)[:,None] - _LEVELS).argmin(axis=1)


def luminance(rgb):
    return rgb[..., 0]*0.2126 + rgb[..., 1]*0.7152 + rgb[..., 2]*0.0722


def color_codes(rgb, mode):
    rgb = np.asarray(rgb, dtype=np.uint8)
    if mode == 'truecolor':
        return (rgb[...,0].astype(np.int32)<<16) | (rgb[...,1].astype(np.int32)<<8) | rgb[...,2].astype(np.int32)
    if mode == 'mono':
        # Keep exact black/white at the endpoints.
        y = luminance(rgb)
        return np.where(y < 4, 16, np.where(y > 246, 231, 232 + np.clip(np.rint((y-8)/10),0,23))).astype(np.int32)
    v = rgb.astype(np.int32)
    q = _NEAREST_LEVEL[v]
    cube = q[...,0]*36 + q[...,1]*6 + q[...,2]
    gray = np.clip(np.rint((v.mean(axis=-1)-8)/10),0,23).astype(np.int32)+216
    dc = ((v-_PALETTE[cube])**2).sum(axis=-1)
    dg = ((v-_PALETTE[gray])**2).sum(axis=-1)
    return np.where(dg<dc,gray,cube)+16


def sgr(code, background, mode):
    prefix = '48' if background else '38'
    if mode == 'truecolor':
        return f'{ESC}{prefix};2;{code>>16};{(code>>8)&255};{code&255}m'
    return f'{ESC}{prefix};5;{code}m'


def fit_size(source_w, source_h, max_w, max_h, cell_aspect=0.5):
    """Fit inside terminal cells; cell_aspect is physical width / height."""
    ratio = source_w / max(source_h, 1) / cell_aspect
    width = min(max_w, max(1, round(max_h*ratio)))
    height = min(max_h, max(1, round(width/ratio)))
    return max(1,width), max(1,height)


def resize_rgb(frame, w, h):
    interpolation = cv2.INTER_AREA if w <= frame.shape[1] and h <= frame.shape[0] else cv2.INTER_LINEAR
    return cv2.cvtColor(cv2.resize(frame,(w,h),interpolation=interpolation), cv2.COLOR_BGR2RGB)


def split_colors(pixels):
    """Approximate each multi-pixel character cell with two RGB colors.

    Split along the RGB channel of greatest contrast, then compute two means.
    This retains differences between similarly bright but differently colored pixels.
    """
    p = pixels.astype(np.float32)
    axis = np.ptp(p, axis=2).argmax(axis=-1)
    values = np.take_along_axis(p, axis[...,None,None], axis=-1)[...,0]
    threshold = (values.max(axis=-1)+values.min(axis=-1))*0.5
    mask = values > threshold[...,None]
    n = mask.sum(axis=-1)[...,None]
    count = p.shape[2]
    fg = (p*mask[...,None]).sum(axis=2)/np.maximum(n,1)
    bg = (p*(~mask)[...,None]).sum(axis=2)/np.maximum(count-n,1)
    # Consistent brighter foreground; invert glyph mask if the colors swap.
    swap = (n[...,0]>0) & (luminance(fg)<luminance(bg))
    fg,bg = np.where(swap[...,None],bg,fg),np.where(swap[...,None],fg,bg)
    mask = np.logical_xor(mask,swap[...,None])
    return mask, np.rint(fg).astype(np.uint8), np.rint(bg).astype(np.uint8)


def raster(frame, w, h, mode, ramp=RAMP, gamma=1.0, ascii_background=False):
    """Return glyph indices, foreground/background arrays and a glyph lookup."""
    if mode == 'ascii':
        rgb = resize_rgb(frame,w,h)
        levels = np.power(luminance(rgb)/255.0, 1.0/gamma)
        chars = np.rint(levels*(len(ramp)-1)).astype(np.int32)
        if ascii_background:
            # A muted backdrop preserves color in the space between glyphs.
            bg = np.rint(rgb.astype(np.float32)*0.32).astype(np.uint8)
        else:
            bg = None
        return chars,rgb,bg,ramp
    if mode == 'block':
        rgb = resize_rgb(frame,w,h*2)
        return np.zeros((h,w),np.int32),rgb[::2],rgb[1::2],'▀'
    rows = 4 if mode=='braille' else 2
    rgb = resize_rgb(frame,w*2,h*rows)
    pixels = rgb.reshape(h,rows,w,2,3).transpose(0,2,1,3,4).reshape(h,w,rows*2,3)
    mask,fg,bg = split_colors(pixels)
    if mode == 'braille':
        weights = np.array([1,8,2,16,4,32,64,128])
        # Use a normal blank for empty cells (font support is more consistent).
        glyphs = ' ' + ''.join(chr(0x2800+i) for i in range(1,256))
    else:
        weights = np.array([1,2,4,8]); glyphs = QUADRANTS
    return (mask*weights).sum(axis=-1),fg,bg,glyphs


def render(frame,w,h,mode,color,ramp=RAMP,gamma=1.0,ascii_background=False):
    if mode == "adaptive":
        from ranzer_ultra import UltraRenderer
        result = UltraRenderer().raster(frame,w,h)
    else:
        result = raster(frame,w,h,mode,ramp,gamma,ascii_background)
    return encode_raster(result,w,h,color)


def encode_raster(result,w,h,color):
    chars,fg,bg,glyphs = result
    f = color_codes(fg,color).tolist()
    b = color_codes(bg,color).tolist() if bg is not None else None
    chars = chars.tolist()
    out = []
    cache = {}
    def set_color(code,background):
        key = (code,background)
        if key not in cache:
            cache[key] = sgr(code,background,color)
        return cache[key]
    for y in range(h):
        out.append(RESET)
        prev_f = prev_b = -1
        for x in range(w):
            char = glyphs[chars[y][x]]
            if b is not None and b[y][x] != prev_b:
                prev_b = b[y][x]; out.append(set_color(prev_b,True))
            if char != ' ' and f[y][x] != prev_f:
                prev_f = f[y][x]; out.append(set_color(prev_f,False))
            out.append(char)
        out.append(RESET)
        if y != h-1: out.append('\r\n')
    return ''.join(out)


def clock(seconds):
    seconds = max(0,int(seconds))
    return f'{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02}' if seconds>=3600 else f'{seconds//60:02}:{seconds%60:02}'


class Keyboard:
    def __enter__(self):
        self.fd = None; self.old = None; self.pending = ''
        if os.name != 'nt' and sys.stdin.isatty():
            import termios, tty
            self.fd = sys.stdin.fileno(); self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
        return self
    def __exit__(self,*exc):
        if self.old is not None:
            import termios
            termios.tcsetattr(self.fd,termios.TCSADRAIN,self.old)
    def poll(self):
        keys=[]
        if os.name=='nt':
            import msvcrt
            while msvcrt.kbhit():
                key=msvcrt.getwch()
                if key in ('\x00','\xe0'):
                    key={'K':'LEFT','M':'RIGHT','H':'UP','P':'DOWN'}.get(msvcrt.getwch(),'')
                keys.append(key)
        elif self.fd is not None:
            import select
            while select.select([self.fd],[],[],0)[0]:
                self.pending += os.read(self.fd,128).decode('utf-8',errors='ignore')
            while self.pending:
                if self.pending.startswith('\x1b'):
                    if len(self.pending)<3 and self.pending in ('\x1b','\x1b['): break
                    key={'\x1b[A':'UP','\x1b[B':'DOWN','\x1b[C':'RIGHT','\x1b[D':'LEFT'}.get(self.pending[:3])
                    if key: keys.append(key); self.pending=self.pending[3:]; continue
                    self.pending=self.pending[1:]; continue
                keys.append(self.pending[0]); self.pending=self.pending[1:]
        return keys


@contextlib.contextmanager
def screen():
    if not sys.stdout.isatty():
        raise RuntimeError('Playback requires an interactive terminal; use --export for a file.')
    old_mode=None; handle=None; kernel=None
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.windll.kernel32
        kernel.GetStdHandle.argtypes=[wintypes.DWORD]; kernel.GetStdHandle.restype=wintypes.HANDLE
        kernel.GetConsoleMode.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        kernel.SetConsoleMode.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        handle=kernel.GetStdHandle(-11 & 0xffffffff); mode=wintypes.DWORD()
        if kernel.GetConsoleMode(handle,ctypes.byref(mode)):
            old_mode=mode.value
            if not kernel.SetConsoleMode(handle,old_mode|0x0004):
                raise RuntimeError('ANSI terminal support could not be enabled. Try Windows Terminal.')
        if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    try:
        sys.stdout.write(ESC+'?1049h'+ESC+'?25l'+RESET+CLEAR+HOME);sys.stdout.flush()
        yield
    finally:
        try:
            sys.stdout.write(RESET+ESC+'?25h'+ESC+'?1049l');sys.stdout.flush()
        finally:
            if old_mode is not None: kernel.SetConsoleMode(handle,old_mode)


def dimensions(args,frame,export=False):
    terminal=shutil.get_terminal_size((101,35))
    mw=args.width or (100 if export else terminal.columns-1)
    mh=args.height or (32 if export else terminal.lines-(1 if args.no_status else 3))
    if not export:
        mw=min(mw,terminal.columns-1); mh=min(mh,terminal.lines-(1 if args.no_status else 3))
    mw,mh=max(1,mw),max(1,mh)
    return (mw,mh) if args.stretch else fit_size(frame.shape[1],frame.shape[0],mw,mh,args.cell_aspect)


def reset_renderer(args):
    if getattr(args, '_renderer', None) is not None:
        args._renderer.reset()


def draw(frame,w,h,args,mode,color):
    if mode == 'adaptive':
        if getattr(args, '_renderer', None) is None:
            from ranzer_ultra import UltraRenderer
            args._renderer = UltraRenderer(args.font, args.detail, args.glyph_set, args.stability, args.sharpen, args.contrast)
        return encode_raster(args._renderer.raster(frame,w,h),w,h,color)
    return render(frame,w,h,mode,color,args.ramp,args.gamma,args.ascii_background)


def play(cap,args,fps,total):
    mode,color=args.mode,args.color; speed=args.speed; paused=False; index=0
    ok,frame=cap.read()
    if not ok: raise RuntimeError('No decodable video frames found.')
    deadline=time.monotonic(); last_size=None; dirty=True; dropped=0
    from ranzer_audio import Audio
    audio_pending=True; quality=next_quality=1.0; slow=0; fast=0; last_cost=0.0
    with Audio(args) as audio, screen(), Keyboard() as kb:
        while True:
            now=time.monotonic()
            for key in kb.poll():
                key=key.lower()
                if key in ('q','\x03'): return
                if key==' ':
                    paused=not paused;deadline=now;dirty=True;audio.stop();audio_pending=not paused
                elif key=='m': mode=MODES[(MODES.index(mode)+1)%len(MODES)];dirty=True;reset_renderer(args)
                elif key=='c': color=COLORS[(COLORS.index(color)+1)%len(COLORS)];dirty=True
                elif key in ('+','=','up','-','down'):
                    speed=max(0.25,min(4.0,speed*(1.25 if key in ('+','=','up') else 0.8)));deadline=now;dirty=True;audio.stop();audio_pending=not paused
                elif key in ('left','right','r'):
                    target=0 if key=='r' else max(0,index+round(fps*5)*(1 if key=='right' else -1))
                    if total: target=min(target,total-1)
                    if cap.set(cv2.CAP_PROP_POS_FRAMES,target):
                        ok,next_frame=cap.read()
                        if ok: frame=next_frame;index=target;deadline=now;dirty=True;reset_renderer(args);audio.stop();audio_pending=not paused
                        else: cap.set(cv2.CAP_PROP_POS_FRAMES,index+1)
            w,h=dimensions(args,frame)
            if args.auto_quality:
                w,h=max(1,round(w*quality)),max(1,round(h*quality))
            size=(w,h,shutil.get_terminal_size((101,35)))
            if size!=last_size:
                sys.stdout.write(CLEAR);last_size=size;dirty=True
            if dirty:
                started=time.monotonic()
                output=HOME+draw(frame,w,h,args,mode,color)
                if not args.no_status:
                    cols=size[2].columns
                    duration=total/fps if total else 0
                    status=f'RANZER | {mode.upper()} / {color} | {w}x{h} | {clock(index/fps)} / {clock(duration) if total else "--:--"} | {speed:.2f}x | {"PAUSED" if paused else "PLAY"} | drop {dropped}'
                    help_text='SPACE pause  M mode  C color  LEFT/RIGHT seek  +/- speed  R restart  Q quit'
                    if h+2<=size[2].lines:
                        output+=f'{ESC}{h+1};1H{ESC}2K{status[:max(0,cols-1)]}{ESC}{h+2};1H{ESC}2K{help_text[:max(0,cols-1)]}'
                sys.stdout.write(output);sys.stdout.flush();dirty=False
                last_cost=time.monotonic()-started
                if audio_pending and not paused:
                    audio.start(index/fps,speed);audio_pending=False;deadline=time.monotonic()
                if args.auto_quality and not paused:
                    budget=1/(fps*speed)
                    slow=slow+1 if last_cost>budget*1.1 else 0
                    fast=fast+1 if last_cost<budget*.45 else 0
                    if slow>=5 and quality>.36:
                        next_quality=max(.35,quality*.85);slow=fast=0
                    elif fast>=60 and quality<1:
                        next_quality=min(1,quality*1.1);slow=fast=0
            if paused:
                time.sleep(0.025);continue
            interval=1/(fps*speed)
            now=time.monotonic()
            if now<deadline+interval:
                time.sleep(min(0.015,deadline+interval-now));continue
            deadline+=interval
            # If rendering or the terminal is too slow, skip stale source frames.
            if not args.no_drop:
                behind=max(0,int((now-deadline)/interval))
                for _ in range(min(behind,120)):
                    if total and index+1>=total-1: break
                    if not cap.grab(): break
                    index+=1;dropped+=1;deadline+=interval
            else:
                # Preserve every frame and avoid accumulating a catch-up burst.
                deadline=max(deadline,now)
            ok,next_frame=cap.read()
            if not ok:
                if args.loop and cap.set(cv2.CAP_PROP_POS_FRAMES,0):
                    ok,next_frame=cap.read()
                    if ok: index=-1;deadline=time.monotonic();reset_renderer(args);audio.stop();audio_pending=True
                if not ok: return
            frame=next_frame;index+=1;dirty=True;quality=next_quality


def export_cast(cap,args,fps):
    path=Path(args.export).expanduser()
    if path.exists() and not args.overwrite: raise RuntimeError(f'{path} already exists; use --overwrite to replace it.')
    if path.resolve()==Path(args.video).expanduser().resolve(): raise RuntimeError('Export cannot overwrite the source video.')
    ok,frame=cap.read()
    if not ok: raise RuntimeError('No decodable video frames found.')
    w,h=dimensions(args,frame,True)
    # Extra column/row prevents auto-wrap and terminal scrolling during replay.
    header={'version':2,'width':w+1,'height':h+1,'timestamp':int(time.time()),'title':'Ranzer','env':{'TERM':'xterm-256color'}}
    frames=0; output_index=0
    target=min(args.export_fps or fps,fps); step=fps/target
    # Write to a temporary sibling; leave existing output untouched on failure.
    import tempfile
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=path.parent,prefix='.ranzer-',delete=False) as f:
            temp=Path(f.name)
            def event(t,data): f.write(json.dumps([round(t,6),'o',data],ensure_ascii=False,separators=(',',':'))+'\n')
            f.write(json.dumps(header,separators=(',',':'))+'\n')
            event(0,ESC+'?25l'+RESET+CLEAR)
            while ok:
                if frames>=round(output_index*step):
                    event(frames/(fps*args.speed),HOME+draw(frame,w,h,args,args.mode,args.color));output_index+=1
                frames+=1
                ok,frame=cap.read()
            event(frames/(fps*args.speed),RESET+ESC+'?25h')
        if path.exists() and not args.overwrite: raise RuntimeError(f'{path} already exists.')
        os.replace(temp,path);temp=None
    finally:
        if temp is not None: temp.unlink(missing_ok=True)
    print(f'Exported {output_index:,} frames at {w}x{h} cells to {path} ({path.stat().st_size/1024/1024:.2f} MiB)')


def positive(value):
    v=float(value)
    if not math.isfinite(v) or v<=0: raise argparse.ArgumentTypeError('must be a finite positive number')
    return v


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument('video',nargs='?',help='Local video file (MP4, MKV, MOV, AVI, WebM, etc.)')
    p.add_argument('--version',action='version',version=f'Ranzer {__version__}')
    p.add_argument('--preset',choices=PRESETS,help='Quality preset (explicit options override it)')
    p.add_argument('--mode',choices=MODES,help='Glyph rendering algorithm (default: ascii)')
    p.add_argument('--font',help='Monospace .ttf/.otf font for adaptive rendering')
    p.add_argument('--detail',type=int,choices=(2,3,4,5,6),help='Adaptive cell sample width; height is twice this')
    p.add_argument('--glyph-set',choices=('ascii','hybrid','extended'),help='Adaptive candidates: ASCII only, +blocks, +Braille')
    p.add_argument('--stability',type=float,help='Adaptive glyph stability, 0–1')
    p.add_argument('--sharpen',type=float,default=0.0,help='Adaptive sharpening, 0–1')
    p.add_argument('--contrast',type=float,default=0.0,help='Adaptive local contrast enhancement, 0–1')
    p.add_argument('--auto-quality',action='store_true',help='Adjust live render grid based on frame processing time')
    p.add_argument('--audio',action='store_true',help='Play audio with external ffplay (best effort)')
    p.add_argument('--color',choices=COLORS,default='truecolor',help='Terminal color depth')
    p.add_argument('--width',type=int,help='Maximum columns')
    p.add_argument('--height',type=int,help='Maximum rows')
    p.add_argument('--cell-aspect',type=positive,default=0.5,help='Physical terminal character width / height')
    p.add_argument('--stretch',action='store_true',help='Fill the entire chosen grid without preserving aspect ratio')
    p.add_argument('--ramp',default=RAMP,help='ASCII glyphs from darkest to brightest (single-cell printable ASCII)')
    p.add_argument('--gamma',type=positive,default=1.0,help='ASCII brightness curve; larger is brighter')
    p.add_argument('--ascii-background',action='store_true',help='Add a muted color backdrop in ASCII mode')
    p.add_argument('--speed',type=positive,default=1.0,help='Playback speed multiplier')
    p.add_argument('--loop',action='store_true',help='Repeat video during live playback')
    p.add_argument('--no-drop',action='store_true',help='Render all frames even when slower than real time')
    p.add_argument('--no-status',action='store_true',help='Hide live status and keyboard hints')
    p.add_argument('--export',metavar='FILE.cast',help='Export a standalone asciinema v2 recording instead of playing')
    p.add_argument('--export-fps',type=positive,help='Limit export frame rate to reduce file size')
    p.add_argument('--overwrite',action='store_true',help='Allow replacing an existing export')
    args=p.parse_args(argv)
    if not args.video:
        if not sys.stdin.isatty(): p.error('video is required in non-interactive mode')
        try:
            import tkinter as tk
            from tkinter import filedialog
            root=tk.Tk();root.withdraw()
            try: args.video=filedialog.askopenfilename(title='Ranzer — choose a video')
            finally: root.destroy()
            if not args.video: return 0
        except Exception:
            # TclError is not importable on systems without tkinter; fall back to text input.
            try: args.video=input('Video file path: ').strip().strip('"')
            except (EOFError, KeyboardInterrupt): return 130
        if not args.video: return 0
        if args.mode is None and args.preset is None:
            try: choice=input('Quality [fast/hd/ultra/cinematic/insane] (ultra): ').strip().lower()
            except (EOFError, KeyboardInterrupt): return 130
            if choice and choice not in PRESETS: p.error('unknown quality preset')
            args.preset=choice or 'ultra'
    preset=PRESETS.get(args.preset, ('ascii',3,'hybrid',0.08))
    args.mode=args.mode or preset[0]; args.detail=args.detail or preset[1]; args.glyph_set=args.glyph_set or preset[2]
    if args.stability is None: args.stability=preset[3]
    if any(not 0<=x<=1 for x in (args.stability,args.sharpen,args.contrast)): p.error('stability, sharpen and contrast must be between 0 and 1')
    if args.audio and (args.export or args.no_drop): p.error('--audio is incompatible with --export and --no-drop')
    if args.auto_quality and args.export: p.error('--auto-quality is for live playback only')
    if any(x is not None and x<1 for x in (args.width,args.height)): p.error('width and height must be positive')
    if len(args.ramp)<2 or any(not 32<=ord(c)<=126 for c in args.ramp): p.error('ramp must have at least two printable ASCII characters')
    if not 0.25<=args.speed<=4: p.error('speed must be between 0.25 and 4')
    if args.export_fps and not args.export: p.error('--export-fps requires --export')
    if not Path(args.video).expanduser().is_file(): p.error('video file not found')
    cap=cv2.VideoCapture(str(Path(args.video).expanduser()))
    try:
        if not cap.isOpened(): raise RuntimeError('Unable to open video. Check the file and codec.')
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps<=0: fps=30.0;print('Warning: missing FPS metadata; assuming 30 FPS.',file=sys.stderr)
        raw_total=cap.get(cv2.CAP_PROP_FRAME_COUNT)
        total=int(raw_total) if math.isfinite(raw_total) and raw_total>0 else 0
        if args.export: export_cast(cap,args,fps)
        else: play(cap,args,fps,total)
    except KeyboardInterrupt: return 130
    except (RuntimeError,OSError,cv2.error) as exc:
        print(f'Ranzer: {exc}',file=sys.stderr);return 1
    finally: cap.release()
    return 0


if __name__=='__main__': raise SystemExit(main())

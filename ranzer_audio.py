"""Optional external ffplay audio transport (best-effort synchronization)."""
import os
import shutil
import subprocess


def tempo_filter(speed):
    parts = []
    while speed < .5:
        parts.append(.5); speed /= .5
    while speed > 2:
        parts.append(2); speed /= 2
    parts.append(speed)
    return ','.join(f'atempo={p:.8g}' for p in parts)


class Audio:
    def __init__(self, args):
        self.enabled = args.audio
        self.path = os.path.abspath(os.path.expanduser(args.video))
        self.process = None
        self.executable = shutil.which('ffplay') if self.enabled else None
        if self.enabled and not self.executable:
            raise RuntimeError('--audio requires ffplay (from FFmpeg) on PATH.')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self.process.kill(); self.process.wait()
            self.process = None

    def start(self, seconds, speed):
        if not self.enabled:
            return
        self.stop()
        self.process = subprocess.Popen([self.executable, '-nodisp', '-autoexit', '-vn', '-sn', '-loglevel', 'error', '-ss', str(seconds), '-af', tempo_filter(speed), '-i', self.path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0)

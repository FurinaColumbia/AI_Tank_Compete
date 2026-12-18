"""Isolated JSON transport. Plain local mode is for trusted practice files only."""
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid

from .protocol import validate, BotFault

DECISION_MS, START_MS = 20, 1000
WALL, START_WALL = .30, 15.


class External:
    def __init__(self, path, image=None, debug=False):
        self.tmp = tempfile.TemporaryDirectory(prefix='prism-bot-')
        self.proc = self.container = None
        folder = Path(self.tmp.name).resolve()
        try:
            shutil.copyfile(path, folder/'bot.py')
            shutil.copyfile(Path(__file__).with_name('worker.py'), folder/'worker.py')
            self.lines = queue.Queue(2)
            self.step_ns = 0
            if image:
                # Only the two files above are exposed. The host repository and credentials
                # never enter the container. Use a preinstalled image ID, never pull.
                self.container = 'prism-'+uuid.uuid4().hex
                folder.chmod(0o755)
                for p in folder.iterdir():
                    p.chmod(0o644)
                command = ['docker', 'run', '--rm', '-i', '--pull=never', '--name', self.container,
                           '--network', 'none', '--read-only', '--cpus', '1', '--memory', '256m',
                           '--memory-swap', '256m', '--pids-limit', '32', '--cap-drop', 'ALL',
                           '--security-opt', 'no-new-privileges', '--user', '65534:65534',
                           '--mount', f'type=bind,source={folder},target=/contest,readonly',
                           '--workdir', '/contest', image, 'python', '-I', '-B', '-u', 'worker.py']
                env = None
            else:
                command = [sys.executable, '-I', '-B', '-u', 'worker.py']
                env = {k: os.environ[k] for k in ('SystemRoot', 'WINDIR', 'PATH', 'LANG', 'TMP', 'TEMP')
                       if k in os.environ}
            self.proc = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=None if debug else subprocess.DEVNULL)
            self.reader = threading.Thread(target=self._read, daemon=True)
            self.reader.start()
        except BaseException:
            self.close()
            raise

    def _read(self):
        try:
            while True:
                line = self.proc.stdout.readline(2049)
                self.lines.put_nowait(line)
                if not line or len(line) > 2048:
                    return
        except (OSError, ValueError, queue.Full):
            return

    def _call(self, msg, start=False):
        p = self.proc
        try:
            p.stdin.write((json.dumps(msg, separators=(',', ':'))+'\n').encode())
            p.stdin.flush()
            line = self.lines.get(timeout=START_WALL if start else WALL)
        except queue.Empty:
            raise BotFault('timeout') from None
        except (BrokenPipeError, OSError):
            raise BotFault('crash') from None
        if not line:
            if self.container and start and p.wait(timeout=5) == 125:
                raise RuntimeError('Docker failed to launch. Check local images and file sharing.')
            raise BotFault('crash')
        if len(line) > 2048:
            raise BotFault('illegal')
        try:
            answer = json.loads(line)
        except (ValueError, RecursionError):
            raise BotFault('illegal') from None
        if answer == ['exception'] or answer == ['illegal']:
            raise BotFault(answer[0])
        if (not isinstance(answer, list) or len(answer) != 3 or answer[0] != 'ok'
                or type(answer[1]) is not int or answer[1] < 0):
            raise BotFault('illegal')
        if answer[1] > (START_MS if start else DECISION_MS)*1_000_000:
            raise BotFault('timeout')
        if not start:
            self.step_ns = answer[1]
            return validate(answer[2])

    def reset(self, cfg, seed):
        self._call(['reset', cfg, seed], True)

    def decide(self, obs):
        return self._call(['step', obs])

    def close(self):
        if self.proc:
            p = self.proc
            try:
                p.stdin.close()
            except OSError:
                pass
            try:
                p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if self.container:
                    subprocess.run(['docker', 'rm', '-f', self.container], timeout=10,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if p.poll() is None:
                    p.kill()
                p.wait(timeout=5)
            self.reader.join(timeout=1)
            if not self.reader.is_alive():
                p.stdout.close()
        self.tmp.cleanup()

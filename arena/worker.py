"""One fresh interpreter per submitted bot per game. Standard library only."""
import contextlib
import json
import os
from pathlib import Path
import types
import sys
import time
import traceback

# stdout is reserved for a bounded JSONL protocol. Ignore ordinary bot prints.
wire = os.fdopen(os.dup(1), 'wb', buffering=0)
os.dup2(2, 1)


def reply(value):
    wire.write(json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode()+b'\n')


def load_bot():
    # Load only after the parent has attached the Windows job and sent reset.
    source = Path(__file__).with_name('bot.py').read_bytes()
    module = types.ModuleType('contestant')
    module.__file__ = 'bot.py'
    sys.modules[module.__name__] = module
    allowed = tuple(os.path.normcase(os.path.abspath(os.path.join(sys.base_prefix, sub)))+os.sep
                    for sub in ('Lib', 'DLLs', os.path.dirname(os.__file__)))
    writes = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

    def policy(event, args):
        # Catch accidental rule violations. Python audit hooks are not a security boundary.
        if event.startswith(('socket.', 'subprocess.', 'ctypes.', 'winreg.', 'os.spawn',
                             'os.exec', 'os.startfile', 'os.system', 'os.fork', 'os.putenv',
                             'os.mkdir', 'os.remove', 'os.rmdir', 'os.rename', 'os.chdir',
                             'os.chmod', 'os.link', 'os.symlink')):
            raise PermissionError('Bot operation unavailable: '+event)
        if event == 'open':
            path, _, flags = args
            if isinstance(path, int) or flags & writes:
                raise PermissionError('Bot file access unavailable')
            name = os.path.normcase(os.path.abspath(os.fsdecode(path)))
            if not name.startswith(allowed) or os.sep+'site-packages'+os.sep in name:
                raise PermissionError('Only standard library files can be read')

    sys.addaudithook(policy)
    exec(compile(source, 'bot.py', 'exec'), module.__dict__)
    return module.__dict__


def main():
    bot = {}
    for line in sys.stdin.buffer:
        req = json.loads(line)
        try:
            start = time.process_time_ns()
            with contextlib.redirect_stdout(sys.stderr):
                if req[0] == 'reset':
                    bot = load_bot()
                    bot['reset'](req[1], req[2])
                    action = None
                else:
                    action = bot['decide'](req[1])
            elapsed = time.process_time_ns()-start
            if req[0] == 'step':
                if type(action) is not dict or set(action) != {'move','turn','shoot'}:
                    reply(['illegal'])
                    return
                if any(type(v) not in (int, bool) or v not in (-1, 0, 1) for v in action.values()):
                    reply(['illegal'])
                    return
            reply(['ok', elapsed, action])
        except BaseException:
            # Full tracebacks are only visible in local debug mode.
            traceback.print_exc()
            reply(['exception'])
            return


if __name__ == '__main__':
    main()

"""One fresh interpreter per submitted bot per game. Standard library only."""
import contextlib
import json
import os
from pathlib import Path
import runpy
import sys
import time

# stdout is reserved for a bounded JSONL protocol. Ignore ordinary bot prints.
wire = os.fdopen(os.dup(1), 'wb', buffering=0)
os.dup2(2, 1)


def reply(value):
    wire.write(json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode()+b'\n')


def main():
    bot = {}
    for line in sys.stdin.buffer:
        req = json.loads(line)
        try:
            start = time.process_time_ns()
            with contextlib.redirect_stdout(sys.stderr):
                if req[0] == 'reset':
                    bot = runpy.run_path(str(Path(__file__).with_name('bot.py')), run_name='contestant')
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
            import traceback
            traceback.print_exc()
            reply(['exception'])
            return


if __name__ == '__main__':
    main()

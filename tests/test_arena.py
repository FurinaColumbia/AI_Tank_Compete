import argparse
import base64
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import compete
from arena.match import play, pair, replay
from arena.protocol import validate, encode, decode, BotFault
from arena.statistics import aggregate, highlights, winner
from engine.rules import family

ROOT = compete.ROOT
TEMPLATE = str(ROOT/'player_kit/bot_template.py')


class League(unittest.TestCase):
    def test_wire_format(self):
        for a in itertools.product([-1,0,1], [-1,0,1], [True, False]):
            self.assertEqual(decode(encode(a)), a)
        for value in (None, {'move': True, 'turn':0, 'shoot':False},
                      {'move':0,'turn':1,'shoot':0}, {'turn':4}):
            with self.assertRaises(BotFault):
                validate(value)
        with self.assertRaises(ValueError):
            decode(18)

    def test_pairing_replay_and_tampering(self):
        a,b = pair((4, ['medium','hard'], 888, False))
        self.assertEqual((a['id'],b['id']), (9,10))
        self.assertEqual(a['size'],b['size'])
        self.assertEqual(replay(a).board, replay(b).board)
        self.assertEqual(replay(a).tick+1,len(replay(a).frames))
        self.assertEqual(a['state'],play(['medium','hard'],888,family(4))['state'])
        self.assertEqual(winner(dict(b, winner=0)), 1)
        self.assertEqual(winner(dict(b, winner=-1)), -1)
        self.assertEqual(sum(aggregate([a,b])['score']),2)
        for key, value in [('trace', base64.b64encode(b'x').decode()), ('ticks',0),
                           ('state','changed'), ('size',[8,8]), ('events',[{}])]:
            with self.assertRaises(ValueError):
                replay(dict(a, **{key:value}))

    def test_levels_and_highlights(self):
        rows = [r for k,level in enumerate(['easy','medium','hard'])
                for r in pair((k, [level, 'medium'], k*123, False))]
        self.assertFalse(any(any(r['faults']) for r in rows))
        self.assertEqual(len(highlights(rows, 12)), 6)
        self.assertEqual(len(highlights(rows, 2)), 2)
        self.assertFalse(highlights([dict(rows[0],reason='technical')], 2))

    def test_public_map_manifest(self):
        seeds = random.Random(3107).sample(range(2**48),10)
        entries = compete.read_json(ROOT/'player_kit/practice_maps.json')
        self.assertEqual(entries, [dict(kind=family(i),seed=s) for i,s in enumerate(seeds)])

    def test_kit_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            compete.package(path/'one.zip')
            compete.package(path/'two.zip')
            self.assertEqual((path/'one.zip').read_bytes(), (path/'two.zip').read_bytes())
            with zipfile.ZipFile(path/'one.zip') as z:
                self.assertFalse(any('hidden' in k or 'private' in k for k in z.namelist()))
                z.extractall(path)
            with patch.object(compete, 'ROOT', path/'workspace'):
                compete.check_kit()
                (path/'workspace/bot.py').write_text('# editable')
                compete.check_kit()
                (path/'workspace/RULES.md').write_text('# changed')
                with self.assertRaises(ValueError):
                    compete.check_kit()

    def test_temporary_commitment(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'test'
            compete.plan(folder)
            self.assertEqual(len(compete.check_plan(folder)['seeds']),100)
            compete.freeze(folder,TEMPLATE,TEMPLATE)
            with self.assertRaises(ValueError):
                compete.freeze(folder,TEMPLATE,TEMPLATE)
            args = argparse.Namespace(folder=folder, trust_local=False)
            with self.assertRaisesRegex(ValueError, 'trust-local'):
                compete.official(args)
            (folder/'sealed/A.py').write_text('# changed')
            with self.assertRaisesRegex(ValueError, 'Seal mismatch'):
                compete.official(args)
            data = compete.read_json(folder/'hidden.json')
            data['seeds'][0] += 1
            (folder/'hidden.json').write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                compete.check_plan(folder)

    def test_report_and_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(out=tmp,jobs=1,highlights=2)
            compete.run_series(['easy','hard'], [1,2], ['</script>', 'B'], 'test', args)
            compete.verify(tmp)
            html = (Path(tmp)/'index.html').read_text(encoding='utf-8')
            self.assertNotIn('/* DATA */',html)
            self.assertEqual(html.count('</script>'),2)
            path = Path(tmp)/'matches.jsonl'
            path.write_bytes(path.read_bytes().splitlines()[0])
            with self.assertRaises(ValueError):
                compete.verify(tmp)


class Submissions(unittest.TestCase):
    def test_explicit_trust(self):
        run = subprocess.run([sys.executable,str(ROOT/'compete.py'),'practice','--a',TEMPLATE],
                             capture_output=True)
        self.assertNotEqual(run.returncode,0)
        self.assertIn(b'--trust-local',run.stderr)

    def test_valid_template(self):
        r = play([TEMPLATE,'medium'], 5, 'mixed')
        self.assertFalse(any(r['faults']))
        replay(r, False)

    def test_worker_restrictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = Path(tmp)/'bot.py'
            bot.write_text("""import random, math, heapq, json
from collections import deque
import socket, os
def reset(config, seed):
    random.seed(seed)
    for f in (lambda: socket.socket(), lambda: open('worker.py'), lambda: open('file','w')):
        try:
            f()
        except PermissionError:
            continue
        raise RuntimeError('expected access restriction')
def decide(observation):
    return dict(move=0, turn=0, shoot=False)
""")
            result = play([str(bot), 'medium'], 5, 'mixed')
            self.assertFalse(any(result['faults']))

    def test_faults(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = Path(tmp)/'bot.py'
            for body,reason in [('return {}','illegal'), ('1/0','exception'),
                                ('import os;os._exit(1)','crash'), ('import time;time.sleep(.6)','timeout')]:
                bot.write_text('def reset(c,s): pass\ndef decide(o): '+body+'\n', encoding='utf-8')
                r = play([str(bot),'medium'], 5, 'maze')
                self.assertEqual((r['faults'], r['winner']), ([reason,None],1))
                replay(r, False)
            bot.write_text('def reset(c,s): raise ValueError()')
            r = play([str(bot)]*2, 5, 'open')
            self.assertEqual((r['winner'],r['reason']),(-1,'technical'))
            replay(r, False)

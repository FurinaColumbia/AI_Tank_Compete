"""Prism Circuit — offline bot arena. See README.md for Windows examples."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import hashlib
import json
from pathlib import Path
import platform
import random
import secrets
import shutil
import subprocess
import sys
from time import perf_counter
import zipfile

from arena.match import LEVELS, compact, digest, pair, replay
from arena.report import write_report
from arena.statistics import aggregate
from engine.rules import family

ROOT = Path(__file__).resolve().parent
TITLES = {'easy': '初级陪练', 'medium': '中级陪练', 'hard': '高级陪练'}
KIT_DOCS = ('README.md', 'RULES.md', 'THIRD_PARTY.md', 'player_kit/API.md',
            'player_kit/PROMPT.md', 'player_kit/bot_template.py', 'player_kit/practice_maps.json')


def now():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')


def files():
    paths = ['compete.py', *KIT_DOCS]
    for directory, suffix in [('engine','py'), ('bots','py'), ('arena','py'),
                              ('web','html'), ('web','js'), ('web','css'), ('licenses','txt')]:
        paths.extend(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).glob('*.'+suffix))
    data = {key: (ROOT/key).read_bytes().replace(b'\r\n', b'\n') for key in sorted(paths)}
    # The extracted kit has its own entry point and does not need organizer documents.
    intro = ROOT/'player_kit/README.md'
    if intro.is_file():
        data['README.md'] = intro.read_bytes().replace(b'\r\n', b'\n')
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def version():
    return digest({k: sha(v) for k,v in files().items()})


def package(target):
    target = Path(target)
    target.parent.mkdir(exist_ok=True, parents=True)
    data = files()
    data['bot.py'] = data['player_kit/bot_template.py']
    hashes = {k: sha(v) for k, v in data.items()}
    data['MANIFEST.json'] = (compact(hashes)+'\n').encode()
    with zipfile.ZipFile(target, 'w') as z:
        for name, raw in sorted(data.items()):
            entry = zipfile.ZipInfo('workspace/'+name, (2026, 1, 1, 0, 0, 0))
            entry.create_system, entry.external_attr = 3, 0o100644 << 16
            z.writestr(entry, raw, compress_type=zipfile.ZIP_STORED)
    print(f'{target}  sha256={sha(target.read_bytes())}')


def check_kit():
    manifest = json.loads((ROOT/'MANIFEST.json').read_text(encoding='utf-8'))
    if set(manifest) != set(files()) | {'bot.py'}:
        raise ValueError('Incomplete manifest')
    for name, data in files().items():
        if sha(data) != manifest[name]:
            raise ValueError('Modified kit file: '+name)
    if not (ROOT/'bot.py').is_file():
        raise ValueError('Missing bot.py')
    print('Kit OK. bot.py may be modified.')


def spec(name):
    if name in LEVELS:
        return name
    path = Path(name).resolve()
    if not path.is_file() or path.suffix != '.py' or path.stat().st_size > 512*1024:
        raise ValueError('Expected easy, medium, hard or a single Python file <= 512 KiB')
    return str(path)


def fingerprint(s):
    return sha((ROOT/'bots/sparring.py').read_bytes()+s.encode()) if s in LEVELS else sha(Path(s).read_bytes())


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as out:
        out.write(compact(data)+'\n')


def plan(folder):
    folder = Path(folder)
    if folder.exists():
        raise ValueError('Choose a new private directory for each tournament')
    # Generated only by the organizer's explicit plan command, never by the demo/CI.
    seeds = [secrets.randbits(63) for _ in range(100)]
    if len(set(seeds)) != 100:
        raise RuntimeError('Duplicate seeds')
    data = dict(version=version(), seeds=seeds, nonce=secrets.token_hex(32))
    write_new(folder/'hidden.json', data)
    write_new(folder/'commitment.json', dict(sha256=digest(data), version=data['version'], maps=100))
    package(folder/'player_kit.zip')
    print(f'Publish only commitment.json before the contest. Commitment {digest(data)}')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check_plan(folder):
    plan_data = read_json(folder/'hidden.json')
    public = read_json(folder/'commitment.json')
    if (digest(plan_data) != public['sha256'] or plan_data['version'] != version()
            or public['version'] != plan_data['version'] or public['maps'] != 100
            or len(set(plan_data['seeds'])) != 100 or len(plan_data['seeds']) != 100):
        raise ValueError('Seed commitment or referee version mismatch')
    return plan_data


def freeze(folder, a, b):
    folder = Path(folder)
    check_plan(folder)
    if (folder/'sealed').exists():
        raise ValueError('Already sealed. Existing submissions cannot be overwritten.')
    content = []
    for name in (a, b):
        if name in LEVELS:
            raise ValueError('Official submissions must be .py files')
        content.append(Path(spec(name)).read_bytes())
    path = folder/'sealed'
    path.mkdir()
    for key, raw in zip(('A','B'), content):
        (path/(key+'.py')).write_bytes(raw)
    sealed = dict(sha256=[sha(raw) for raw in content], version=version(), sealed_utc=now())
    write_new(path/'seal.json', sealed)
    print(compact(sealed))


def official(args):
    folder = Path(args.folder)
    data = check_plan(folder)
    sealed = read_json(folder/'sealed/seal.json')
    specs = [str(folder/'sealed'/p) for p in ('A.py','B.py')]
    if sealed['version'] != version() or sealed['sha256'] != list(map(fingerprint, specs)):
        raise ValueError('Seal mismatch')
    if not shutil.which('docker'):
        raise ValueError('Official mode requires Docker with a local python:3.13.9-slim image')
    image = subprocess.check_output(['docker','image','inspect','python:3.13.9-slim',
                                     '--format','{{.Id}}'], text=True).strip()
    if not image.startswith('sha256:'):
        raise ValueError('Expected a pinned local image')
    # Test the mount, interpreter, worker and protocol before evaluating any submission.
    from arena.external import External
    import engine.simulation as sim
    worker = External(ROOT/'player_kit/bot_template.py', image)
    try:
        game = sim.Game(5)
        worker.reset(game.setup(0), 7)
        worker.decide(game.observe(0))
    finally:
        worker.close()
    meta = dict(commitment=digest(data), seal=sealed, image=image,
                channels=['GPT • 待核实', '阿里云百炼 Token Plan • 用户提供'],
                identity_verified=False)
    out = run_series(specs, data['seeds'], [args.name_a, args.name_b], '正式赛', args, image, meta)
    write_new(out/'reveal.json', data)


def run_series(specs, seeds, titles, label, args, image=None, extra=None):
    path = Path(args.out or ('results/'+now()))
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError('Output directory must be empty. Choose --out with a new path.')
    path.mkdir(parents=True, exist_ok=True)
    signatures = list(map(fingerprint, specs))
    jobs = [(k, specs, seed, image, getattr(args,'debug',False)) for k,seed in enumerate(seeds)]
    start = perf_counter()
    if args.jobs > 1:
        with ProcessPoolExecutor(max_workers=min(len(jobs), args.jobs)) as pool:
            rows = [r for group in pool.map(pair, jobs) for r in group]
    else:
        rows = [r for job in jobs for r in pair(job)]
    seconds = perf_counter()-start
    if signatures != list(map(fingerprint, specs)):
        raise ValueError('Bot changed during run')
    meta = dict(version=version(), python=platform.python_version(), bot_sha256=signatures,
                batch_seconds=round(seconds, 4), workers=args.jobs, **(extra or {}))
    stats, clips = write_report(path, rows, titles, args.highlights, label, meta)
    print(f"{len(rows)} games, {seconds:.3f}s, {len(rows)/seconds:.2f} games/s, "
          f"A wins / draws / B wins = {stats['wins'][0]} / {stats['draws']} / {stats['wins'][1]}")
    print('Technical faults A/B:', [p['faults'] for p in stats['players']])
    print(f"{clips} checked replays: {(path/'index.html').resolve()}")
    return path


def verify(folder):
    folder = Path(folder)
    meta = read_json(folder/'summary.json')
    if version() != meta['version']:
        raise ValueError('Referee or kit files have changed. Use the recorded version.')
    rows = [json.loads(s) for s in (folder/'matches.jsonl').read_text(encoding='utf-8').splitlines()]
    if not rows or len(rows) % 2:
        raise ValueError('Incomplete map pair')
    if 'commitment' in meta:
        reveal = read_json(folder/'reveal.json')
        if (digest(reveal) != meta['commitment'] or reveal['version'] != version()
                or len(rows) != 200 or [r['seed'] for r in rows[::2]] != reveal['seeds']):
            raise ValueError('Published seeds mismatch')
    for i, r in enumerate(rows):
        if (r['id'] != i+1 or r['swap'] != bool(i%2) or r['kind'] != family(i//2)
                or r['seed'] != rows[i//2*2]['seed']):
            raise ValueError('Pair order mismatch')
        replay(r, render=False)
    if aggregate(rows) != meta['results']:
        raise ValueError('Summary mismatch')
    print(f'Verified {len(rows)}/{len(rows)} action traces, events, verdicts and paired scores.')


def positive(text):
    x = int(text)
    if not 1 <= x <= 10000:
        raise argparse.ArgumentTypeError('Choose a value from 1 to 10000')
    return x


def cli():
    p = argparse.ArgumentParser(description='Prism Circuit • Python 3.13 bot tournament')
    sub = p.add_subparsers(dest='command', required=True)
    practice = sub.add_parser('practice', help='Trusted local bots or built-in sparring')
    practice.add_argument('--a', default='hard')
    practice.add_argument('--b', default='medium')
    practice.add_argument('--maps', default=10, type=positive)
    practice.add_argument('--seed', default=3107, type=int)
    practice.add_argument('--debug', action='store_true', help='Show local bot stderr')
    practice.add_argument('--trust-local', action='store_true', help='Allow running local Python files without Docker')
    kit = sub.add_parser('kit', help='Create reproducible player kit')
    kit.add_argument('--out', default='out/player_kit.zip')
    sub.add_parser('check-kit')
    sub.add_parser('verify').add_argument('folder')
    sub.add_parser('plan').add_argument('folder')
    lock = sub.add_parser('seal')
    lock.add_argument('folder')
    lock.add_argument('a')
    lock.add_argument('b')
    off = sub.add_parser('official', help='200 games, Docker required')
    off.add_argument('folder')
    off.add_argument('--name-a', default='GPT 6.2 Sol High')
    off.add_argument('--name-b', default='DeepSeek V4.1 Flash 1214 Max')
    for parser in (practice, off):
        parser.add_argument('--jobs', type=int, choices=range(1, 17), default=1)
        parser.add_argument('--out')
        parser.add_argument('--highlights', type=int, choices=range(1, 21), default=12)
    args = p.parse_args()
    if args.command == 'practice':
        specs = [spec(args.a), spec(args.b)]
        if any(s not in LEVELS for s in specs) and not args.trust_local:
            p.error('Local Python is not sandboxed. Only for your own code: pass --trust-local.')
        rng = random.Random(args.seed)
        seeds = rng.sample(range(2**48), args.maps)
        titles = [TITLES.get(s, Path(s).stem) for s in specs]
        run_series(specs, seeds, titles, '练习赛', args, extra=dict(practice_seed=args.seed))
    elif args.command == 'kit':
        package(args.out)
    elif args.command == 'check-kit':
        check_kit()
    elif args.command == 'verify':
        verify(args.folder)
    elif args.command == 'plan':
        plan(args.folder)
    elif args.command == 'seal':
        freeze(args.folder, args.a, args.b)
    elif args.command == 'official':
        official(args)


if __name__ == '__main__':
    try:
        cli()
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f'Error: {error}')

"""Match runner and input-trace verification. Stats and events are indexed by physical seat."""
import base64
import hashlib
import json
import time

from bots.sparring import Sparring
from engine.rules import IDLE, family
from engine.simulation import Game
from .external import External
from .protocol import BotFault, encode, decode

LEVELS = ('easy', 'medium', 'hard')


def compact(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def digest(data):
    return hashlib.sha256(compact(data).encode()).hexdigest()


def state_hash(g):
    from dataclasses import astuple
    return digest([g.board, g.tick, [astuple(t) for t in g.tanks], [astuple(s) for s in g.shots],
                   g.drops, g.events, g.outcome, g.reason, g.fired, g.ricochets, g.collected])


def play(specs, seed, kind, swap=False, image=None, debug=False):
    g = Game(seed, kind)
    order = specs[::-1] if swap else specs
    bots, faults, trace = [], [None, None], bytearray()
    cpu, calls = [0, 0], [0, 0]
    # Match-local seeds are not the secret map seed. They do not reveal future drops.
    ai_seed = int(hashlib.sha256(f'pilots/1/{seed}'.encode()).hexdigest()[:8], 16)
    try:
        for i, spec in enumerate(order):
            bot = Sparring(spec) if spec in LEVELS else External(spec, image, debug)
            bots.append(bot)
            try:
                bot.reset(g.setup(i), ai_seed)
            except BotFault as err:
                faults[i] = str(err)
        while g.outcome is None and not any(faults):
            # Both bots see the same pre-step snapshot. Never send an opponent's action.
            snapshots = [g.observe(i) if t.alive else None for i, t in enumerate(g.tanks)]
            actions = [IDLE, IDLE]
            for i, bot in enumerate(bots):
                if snapshots[i] is None:
                    continue
                try:
                    start = time.process_time_ns()
                    actions[i] = bot.decide(snapshots[i])
                    cpu[i] += bot.step_ns if isinstance(bot, External) else time.process_time_ns()-start
                    calls[i] += 1
                except BotFault as err:
                    faults[i] = str(err)
            if any(faults):
                break
            trace.extend(encode(a) for a in actions)
            g.advance(actions)
        if any(faults):
            g.outcome = -1 if all(faults) else int(bool(faults[0]))
            g.reason = 'technical'
    finally:
        for bot in bots:
            if isinstance(bot, External):
                bot.close()
    return dict(seed=seed, kind=kind, swap=swap, ticks=g.tick, winner=g.outcome, reason=g.reason,
                size=[g.board['width'], g.board['height']],
                faults=faults, shots=g.fired, pickups=g.collected, bounces=g.ricochets,
                cpu_ns=cpu, calls=calls, events=g.events, state=state_hash(g),
                trace=base64.b64encode(trace).decode('ascii'))


def pair(job):
    index, specs, seed, image, debug = job
    records = []
    for swap in (False, True):
        r = play(specs, seed, family(index), swap, image, debug)
        r['id'] = index*2+1+int(swap)
        records.append(r)
    return records


def replay(record, render=True):
    """Replay saved inputs, including failed-game prefixes, with no bot code."""
    g = Game(record['seed'], record['kind'], record=render)
    raw = base64.b64decode(record['trace'], validate=True)
    if len(raw) % 2:
        raise ValueError('Truncated command trace')
    for k in range(0, len(raw), 2):
        g.advance((decode(raw[k]), decode(raw[k+1])))
    if record['reason'] == 'technical':
        faults = record['faults']
        if not any(faults) or g.outcome is not None:
            raise ValueError('Invalid technical verdict')
        g.reason = 'technical'
        g.outcome = -1 if all(faults) else int(bool(faults[0]))
    if (record['size'] != [g.board['width'], g.board['height']]
            or bool(any(record['faults'])) != (record['reason'] == 'technical')
            or g.tick != record['ticks'] or g.outcome is None or g.outcome != record['winner']
            or g.reason != record['reason'] or g.events != record['events']
            or g.fired != record['shots'] or g.ricochets != record['bounces']
            or g.collected != record['pickups'] or state_hash(g) != record['state']):
        raise ValueError(f"Replay mismatch for game {record.get('id', '?')}")
    return g

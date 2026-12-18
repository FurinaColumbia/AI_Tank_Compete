"""Prism circuit. One authoritative, clock-free, two-seat simulation."""
from dataclasses import dataclass
from math import atan2, cos, hypot, pi, sin, tau
import random

from .geometry import circle_hit, SpatialIndex
from .maze import make_board
from .rules import (HZ, STRIDE, LIMIT, GRACE, RADIUS, SHOT_R, FORWARD, REVERSE, TURN,
                    SPEED, LIFE, COOLDOWN, CAP, POWER_TIME, PICKUP_R, POWERS, IDLE, config)


@dataclass(slots=True)
class Tank:
    x: float
    y: float
    angle: float
    alive: bool = True
    cooldown: int = 0
    power: str = ''
    remaining: int = 0


@dataclass(slots=True)
class Shot:
    owner: int
    x: float
    y: float
    vx: float
    vy: float
    life: int = LIFE
    kind: str = 'basic'
    armed: bool = False
    bounces: int = 0
    uid: int = 0


def drop_plan(seed, width, height, limit=LIMIT):
    """A pre-drawn schedule is independent of all actions and of both bot RNGs."""
    rng = random.Random(f'drops/1/{seed}')
    tick = rng.randint(75, 135)
    plan = {}
    while tick < limit:
        # The first drop is near the center so short rounds also contest a resource.
        col = rng.randrange(width//2-1, width//2+1) if not plan else rng.randrange(width)
        plan[tick] = (col+.5, rng.randrange(height)+.5, rng.choice(POWERS))
        tick += rng.randrange(8*HZ, 12*HZ+1)
    return plan


def move(t, action, index):
    drive, turn, _ = action
    angle = (t.angle + TURN*turn/HZ) % tau
    if not drive:
        return t.x, t.y, angle
    speed = (FORWARD if drive > 0 else -REVERSE) * (1.45 if t.power == 'boost' else 1.)
    dx, dy = cos(angle)*speed/HZ, sin(angle)*speed/HZ
    a, rx, ry = index.sweep(t.x, t.y, dx, dy, RADIUS)
    x, y = t.x+dx*a, t.y+dy*a
    if rx or ry:
        # Slide along the component that didn't hit the wall.
        x -= dx*1e-8 if rx else 0
        y -= dy*1e-8 if ry else 0
        dx, dy = (0 if rx else dx*(1-a)), (0 if ry else dy*(1-a))
        a = index.sweep(x, y, dx, dy, RADIUS)[0]
        x, y = x+dx*a, y+dy*a
    return x, y, angle


class Game:
    def __init__(self, seed, kind='mixed', *, board=None, limit=LIMIT, record=False):
        self.board = board or make_board(seed, kind)
        self.index = SpatialIndex(self.board)
        self.tanks = [Tank(*s) for s in self.board['starts']]
        self.shots = []
        self.drops = []
        self.schedule = drop_plan(seed, self.board['width'], self.board['height'], limit)
        self.tick, self.limit, self.uid = 0, limit, 0
        self.outcome = None  # 0/1 for physical seat, -1 for draw
        self.after, self.reason = None, ''
        self.events = []
        self.frames = [] if record else None
        self.fired, self.collected, self.ricochets = [0, 0], [0, 0], [0, 0]
        if record:
            self._frame()

    def setup(self, side):
        return dict(config(), limit=self.limit, seat=side, width=self.board['width'],
                    height=self.board['height'], walls=[list(w) for w in self.board['walls']])

    def observe(self, side):
        def tank(i):
            t = self.tanks[i]
            return dict(x=t.x, y=t.y, angle=t.angle, alive=t.alive,
                        cooldown=t.cooldown, power=t.power, remaining=t.remaining,
                        slots=CAP-sum(s.owner == i and s.kind != 'shard' for s in self.shots))
        return dict(tick=self.tick, me=tank(side), enemy=tank(1-side),
                    bullets=[dict(x=s.x, y=s.y, vx=s.vx, vy=s.vy, life=s.life, kind=s.kind,
                                  own=s.owner == side, armed=s.armed, id=s.uid) for s in self.shots],
                    pickups=[dict(x=x, y=y, kind=k) for x, y, k in self.drops],
                    survival_left=None if self.after is None else self.after-self.tick)

    def _frame(self):
        self.frames.append([
            [[round(t.x, 4), round(t.y, 4), round(t.angle, 5), int(t.alive),
              t.power, t.remaining, t.cooldown] for t in self.tanks],
            [[s.uid, s.owner, round(s.x, 4), round(s.y, 4), s.kind, s.bounces] for s in self.shots],
            self.drops.copy()
        ])

    def _collect(self):
        if self.tick in self.schedule and len(self.drops) < 2 and self.after is None:
            x, y, kind = self.schedule[self.tick]
            if (all(hypot(t.x-x, t.y-y) > RADIUS+PICKUP_R for t in self.tanks)
                    and all((a, b) != (x, y) for a, b, _ in self.drops)):
                self.drops.append((x, y, kind))
                self.events.append(dict(t=self.tick, op='spawn', x=x, y=y, kind=kind))
        for item in self.drops.copy():
            x, y, kind = item
            ds = [hypot(t.x-x, t.y-y) if t.alive else 1e6 for t in self.tanks]
            if min(ds) > RADIUS+PICKUP_R or abs(ds[0]-ds[1]) < 1e-9:
                continue
            side = int(ds[1] < ds[0])
            t = self.tanks[side]
            t.power, t.remaining = kind, POWER_TIME
            self.drops.remove(item)
            self.collected[side] += 1
            self.events.append(dict(t=self.tick, op='pickup', seat=side, kind=kind))

    def _new(self, owner, x, y, angle, speed, life, kind, armed=False):
        self.uid += 1
        return Shot(owner, x, y, speed*cos(angle), speed*sin(angle), life, kind, armed, 0, self.uid)

    def _fire(self, side):
        t = self.tanks[side]
        power = t.power
        kind = 'basic' if power in ('', 'boost', 'shield') else power
        n = 3 if kind == 'fan' else 1
        if sum(s.owner == side and s.kind != 'shard' for s in self.shots) + n > CAP:
            return
        speed, life = {'rapid': (5.25, 105), 'seek': (3.6, 240),
                       'burst': (4., 46), 'fan': (4.2, 210),
                       'beam': (HZ*12., 1)}.get(kind, (SPEED, LIFE))
        t.cooldown = 9 if kind == 'rapid' else COOLDOWN
        if kind in ('seek', 'burst', 'fan', 'beam'):
            t.power, t.remaining = '', 0
        for offset in ((-.24, 0, .24) if kind == 'fan' else (0,)):
            self.shots.append(self._new(side, t.x, t.y, t.angle+offset, speed, life, kind))
            self.fired[side] += 1

    def _fly(self, s, hits):
        if s.kind == 'seek':
            enemy = self.tanks[1-s.owner]
            if enemy.alive:
                a = atan2(s.vy, s.vx)
                err = (atan2(enemy.y-s.y, enemy.x-s.x)-a+pi) % tau - pi
                a += max(-.043, min(.043, err))
                s.vx, s.vy = cos(a)*3.6, sin(a)*3.6
        left = 1.
        beam = [[s.x, s.y]] if s.kind == 'beam' else None
        spent = False
        for _ in range(8):
            dx, dy = left*s.vx/HZ, left*s.vy/HZ
            f, rx, ry = self.index.sweep(s.x, s.y, dx, dy, SHOT_R)
            owner = self.tanks[s.owner]
            if not s.armed and hypot(s.x-owner.x, s.y-owner.y) > RADIUS+SHOT_R+FORWARD*1.45/HZ:
                s.armed = True
            target, first = None, 2.
            for i, t in enumerate(self.tanks):
                if not t.alive or (i == s.owner and not s.armed):
                    continue
                h = circle_hit(s.x, s.y, dx, dy, t.x, t.y, RADIUS+SHOT_R)
                if h <= f and h < first:
                    target, first = i, h
            travel = first if target is not None else f
            s.x += dx*travel
            s.y += dy*travel
            if beam is not None:
                beam.append([s.x, s.y])
            if target is not None:
                hits.append((1-left+left*first, target, s))
                spent = True
                break
            if not (rx or ry):
                if hypot(s.x-owner.x, s.y-owner.y) > RADIUS+SHOT_R+FORWARD*1.45/HZ:
                    s.armed = True
                break
            # Even a return from a wall at point-blank range can hurt its owner.
            s.armed = True
            s.bounces += 1
            self.ricochets[s.owner] += 1
            if rx:
                s.vx *= -1
                s.x += 1e-8 if s.vx > 0 else -1e-8
            if ry:
                s.vy *= -1
                s.y += 1e-8 if s.vy > 0 else -1e-8
            left *= 1-f
            if beam is not None and s.bounces > 2:
                break
            if left < 1e-9:
                break
        if beam is not None:
            self.events.append(dict(t=self.tick, op='beam', seat=s.owner, path=beam))
        s.life -= 1
        return not spent and s.life > 0

    def _projectiles(self):
        hits, live = [], []
        for s in self.shots:
            if self._fly(s, hits):
                live.append(s)
            elif s.kind == 'burst' and s.life <= 0 and not any(h[2] is s for h in hits):
                self.events.append(dict(t=self.tick, op='split', seat=s.owner, x=s.x, y=s.y))
                for i in range(6):
                    live.append(self._new(s.owner, s.x, s.y, i*tau/6, 3.45, 52, 'shard', True))
        self.shots = live
        # All paths see the same life snapshot. Resolve each target's contacts in time order.
        for _, i, s in sorted(hits, key=lambda h: (h[0], h[1], h[2].uid)):
            tank = self.tanks[i]
            if not tank.alive:
                continue
            shielded = tank.power == 'shield'
            if shielded:
                tank.power, tank.remaining = '', 0
            else:
                tank.alive = False
            self.events.append(dict(t=self.tick, op='block' if shielded else 'hit', seat=i,
                                    by=s.owner, kind=s.kind, bounces=s.bounces, id=s.uid,
                                    x=round(s.x, 5), y=round(s.y, 5)))

    def step(self, actions):
        if self.outcome is not None:
            raise RuntimeError('round already finished')
        self.tick += 1
        old = self.tanks
        proposed = []
        for i, t in enumerate(old):
            if t.cooldown:
                t.cooldown -= 1
            if t.remaining:
                t.remaining -= 1
                if not t.remaining:
                    t.power = ''
            proposed.append(move(t, actions[i] if t.alive else IDLE, self.index))
        blocked = (old[0].alive and old[1].alive and
                   hypot(proposed[0][0]-proposed[1][0], proposed[0][1]-proposed[1][1]) < 2*RADIUS)
        for t, (x, y, angle) in zip(old, proposed):
            if not blocked:
                t.x, t.y = x, y
            t.angle = angle
        if self.drops or self.tick in self.schedule:
            self._collect()
        if self.after is None:
            for side, t in enumerate(old):
                if t.alive and actions[side][2] and not t.cooldown:
                    self._fire(side)
        if self.shots:
            self._projectiles()
        a, b = old
        if not (a.alive or b.alive):
            self.outcome, self.reason = -1, 'double'
        elif not (a.alive and b.alive):
            if self.after is None:
                self.after = self.tick+GRACE
            if self.tick >= self.after:
                self.outcome, self.reason = int(b.alive), 'survived'
        elif self.tick >= self.limit:
            self.outcome, self.reason = -1, 'timeout'
        if self.frames is not None:
            self._frame()

    def advance(self, actions):
        for _ in range(STRIDE):
            self.step(actions)
            if self.outcome is not None:
                break

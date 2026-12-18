"""Three reproducible practice opponents. They only use the public observation."""
from collections import deque
from math import atan2, cos, hypot, pi, sin, tau
import random

from engine.geometry import wall_hit, circle_hit


def delta(target, current):
    return (target-current+pi) % tau-pi


def bearing(a, b):
    return atan2(b['y']-a['y'], b['x']-a['x'])


def distance(a, b):
    return hypot(b['x']-a['x'], b['y']-a['y'])


class Sparring:
    def __init__(self, level):
        self.level = level

    def reset(self, cfg, seed):
        self.rng = random.Random(seed)
        self.cfg = cfg
        self.walls = cfg['walls']
        self.grid = {}
        self.wander = (0, 0)
        self.path = []
        self.destination = None
        if self.level != 'easy':
            w, h = cfg['width'], cfg['height']
            for i in range(w):
                for j in range(h):
                    neighbors = self.grid[i, j] = []
                    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                        if (0 <= i+dx < w and 0 <= j+dy < h and
                                wall_hit(self.walls, i+.5, j+.5, dx, dy, cfg['radius'])[0] == 1):
                            neighbors.append((i+dx, j+dy))

    def _route(self, start, end):
        came = {start: None}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell == end:
                result = []
                while cell != start:
                    result.append(cell)
                    cell = came[cell]
                return result[::-1]
            for neighbor in self.grid[cell]:
                if neighbor not in came:
                    came[neighbor] = cell
                    queue.append(neighbor)
        return []

    def _navigate(self, me, target):
        a = int(me['x']), int(me['y'])
        b = int(target['x']), int(target['y'])
        if not self.path or b != self.destination or a not in (self.origin, self.path[0]):
            self.path, self.origin, self.destination = self._route(a, b), a, b
        if self.path and a == self.path[0]:
            self.origin = self.path.pop(0)
        if not self.path:
            return bearing(me, target)
        x, y = self.path[0]
        dx, dy = x+.5-me['x'], y+.5-me['y']
        # Center at bends instead of cutting through corners.
        if wall_hit(self.walls, me['x'], me['y'], dx, dy, self.cfg['radius']+.01)[0] < 1:
            dx, dy = a[0]+.5-me['x'], a[1]+.5-me['y']
        return atan2(dy, dx)

    def _evade(self, obs):
        me = obs['me']
        x, y = me['x'], me['y']
        r = self.cfg['radius']+self.cfg['shot_radius']
        traces = []
        for s in obs['bullets']:
            if hypot(x-s['x'], y-s['y']) > 3.1:
                continue
            sx, sy = s['x'], s['y']
            vx, vy = s['vx'], s['vy']
            span = min(.44, s['life']/self.cfg['hz'])
            f, rx, ry = wall_hit(self.walls, sx, sy, vx*span, vy*span, self.cfg['shot_radius'])
            if not s['own'] or s['armed']:
                traces.append((sx, sy, vx, vy, 0, span*f))
            if rx or ry:
                traces.append((sx+vx*span*f, sy+vy*span*f, -vx if rx else vx,
                               -vy if ry else vy, span*f, span*(1-f)))
        if not traces:
            return None

        if not any(circle_hit(sx, sy, vx*dt, vy*dt, x, y, r+.05) <= 1
                   for sx, sy, vx, vy, t, dt in traces):
            return None

        # Compare short steering arcs, including backing away from a corner.
        # A stationary or straight heading loses many head-on exchanges.
        def score(cmd):
            drive, turn = cmd
            speed = self.cfg['forward'] if drive == 1 else -self.cfg['reverse']
            if me['power'] == 'boost':
                speed *= 1.45
            tx, ty, a, margin = x, y, me['angle'], 10.
            for step in range(9):
                dt = .05
                a += turn*self.cfg['turn']*dt
                dx, dy = speed*dt*cos(a), speed*dt*sin(a)
                f = wall_hit(self.walls, tx, ty, dx, dy, self.cfg['radius'])[0]
                dx, dy = dx*f, dy*f
                start = step*dt
                for sx, sy, vx, vy, t, span in traces:
                    lo, hi = max(t, start), min(t+span, start+dt)
                    if hi <= lo:
                        continue
                    px = sx+vx*(lo-t)-tx-dx*(lo-start)/dt
                    py = sy+vy*(lo-t)-ty-dy*(lo-start)/dt
                    ux, uy = vx-dx/dt, vy-dy/dt
                    when = min(hi-lo, max(0, -(px*ux+py*uy)/(ux*ux+uy*uy+1e-12)))
                    sep = hypot(px+ux*when, py+uy*when)
                    if sep < r+.015:
                        return lo+when+sep*.1
                    margin = min(margin, sep)
                tx, ty = tx+dx, ty+dy
            return 1+margin

        return max(((m,t) for m in (1,-1) for t in (-1,1,0)), key=score)

    def _bank(self, me, enemy):
        # Test the current heading for a clear one-bank path. No future state access.
        x, y = me['x'], me['y']
        dx, dy = 4*cos(me['angle']), 4*sin(me['angle'])
        radius = self.cfg['shot_radius']
        f, rx, ry = wall_hit(self.walls, x, y, dx, dy, radius)
        if f < .13 or f >= 1:
            return False
        x, y = x+dx*f, y+dy*f
        dx, dy = dx*(-1 if rx else 1), dy*(-1 if ry else 1)
        h = circle_hit(x, y, dx, dy, enemy['x'], enemy['y'], self.cfg['radius']+radius)
        if h > 1 or h >= circle_hit(x, y, dx, dy, me['x'], me['y'], self.cfg['radius']+radius):
            return False
        return h < wall_hit(self.walls, x+dx*1e-7, y+dy*1e-7, dx, dy, radius)[0]

    def decide(self, obs):
        me, enemy = obs['me'], obs['enemy']
        if self.level == 'easy':
            if obs['tick'] % 24 == 0:
                self.wander = self.rng.choice([1, 1, 1, -1]), self.rng.choice([-1, 0, 0, 1])
            near = distance(me, enemy) < 4.5
            fire = self.rng.random() < (.065 if near else .006)
            return (*self.wander, fire and enemy['alive'])
        hard = self.level == 'hard'
        if not enemy['alive']:
            return (*(self._evade(obs) or (0, 0)), False) if hard else (0, 0, False)
        dist = distance(me, enemy)
        aim = bearing(me, enemy)
        clear = wall_hit(self.walls, me['x'], me['y'], enemy['x']-me['x'], enemy['y']-me['y'],
                         self.cfg['shot_radius'])[0] >= 1
        target = enemy
        if hard and not clear and obs['pickups']:
            near = min(obs['pickups'], key=lambda p: distance(me, p))
            if distance(me, near) < min(4.8, dist+1):
                target = near
        desired = aim if clear else self._navigate(me, target)
        err = delta(desired, me['angle'])
        turn = (err > .08)-(err < -.08)
        drive = int(abs(err) < .64 and (not clear or dist > (2.0 if hard else 1.25)))
        if clear and hard and dist < 1.3:
            drive = -1
        fire = clear and abs(err) < (.13 if hard else .17)
        if hard:
            if not fire and not me['cooldown'] and dist < 5:
                fire = self._bank(me, enemy)
            evade = self._evade(obs)
            if evade is not None:
                drive, turn = evade
        return drive, turn, bool(fire)

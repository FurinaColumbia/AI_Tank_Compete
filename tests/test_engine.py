import math
import unittest

from bots.sparring import Sparring
from engine.geometry import circle_hit, wall_hit
from engine.maze import make_board, walls_from_grid
from engine.rules import (FAMILIES, SIZES, HZ, FORWARD, REVERSE, TURN, HALF_WALL,
                          RADIUS, SHOT_R, CAP, GRACE, IDLE, POWER_TIME)
from engine.simulation import Game, Shot, drop_plan

STILL = [IDLE, IDLE]
FIRE = (0, 0, True)


def room(starts=None, limit=3600):
    w, h = 8, 5
    walls = walls_from_grid(w, h, [[False]*(w-1) for _ in range(h)],
                            [[False]*w for _ in range(h-1)])
    return Game(8, board=dict(width=w, height=h, walls=walls, kind='test',
                starts=starts or [(1.5, 2.5, 0.), (6.5, 2.5, math.pi)]), limit=limit)


class Maps(unittest.TestCase):
    def test_connected_varied_and_deterministic(self):
        shapes = set()
        for i in range(100):
            k = FAMILIES[i % 4]
            g = Game(i, k)
            b = g.board
            self.assertEqual(b, make_board(i, k))
            shapes.add((b['width'], b['height']))
            bot = Sparring('medium')
            bot.reset(g.setup(0), 5)
            seen, todo = set(), [(0, 0)]
            while todo:
                pos = todo.pop()
                if pos not in seen:
                    seen.add(pos)
                    todo.extend(bot.grid[pos])
            self.assertEqual(len(seen), b['width']*b['height'])
            a, z = b['starts']
            self.assertGreaterEqual(math.dist(a[:2], z[:2]), max(b['width'], b['height'])-3)
        self.assertEqual(shapes, set(SIZES))
        self.assertTrue({(10, 8), (5, 10), (7, 6), (12, 4)}.issubset(shapes))

    def test_dense_and_sparse(self):
        for seed in range(10):
            def length(kind):
                return sum(max(x1-x0, y1-y0)-2*HALF_WALL
                           for x0,y0,x1,y1 in make_board(seed, kind)['walls'][4:])
            self.assertGreater(length('maze'), length('open'))

    def test_drop_timing(self):
        schedule = drop_plan(73, 5, 10)
        self.assertEqual(schedule, drop_plan(73, 5, 10))
        steps = list(schedule)
        self.assertTrue(75 <= steps[0] <= 135)
        self.assertTrue(all(8*HZ <= b-a <= 12*HZ for a,b in zip(steps, steps[1:])))
        g = room()
        g.schedule = {1: (2.5,2.5,'beam'), 2:(3.5,3.5,'boost'), 3:(4.5,3.5,'shield')}
        g.advance(STILL)
        self.assertEqual(len(g.drops), 2)


class Motion(unittest.TestCase):
    def test_limits(self):
        g = room()
        for _ in range(HZ//2):
            g.step([(1,0,False), (-1,0,False)])
        self.assertAlmostEqual(g.tanks[0].x, 1.5+FORWARD/2)
        self.assertAlmostEqual(g.tanks[1].x, 6.5+REVERSE/2)
        g.step([(0,1,False), IDLE])
        self.assertAlmostEqual(g.tanks[0].angle, TURN/HZ)

    def test_cannot_drive_through_a_wall_or_each_other(self):
        g = room()
        for _ in range(100):
            g.step([(-1,0,False), IDLE])
        self.assertAlmostEqual(g.tanks[0].x, HALF_WALL+RADIUS)
        for _ in range(180):
            g.step([(1,0,False)]*2)
        self.assertGreaterEqual(g.tanks[1].x-g.tanks[0].x, 2*RADIUS)

    def test_corner_and_tunnel(self):
        g = room()
        frac, rx, ry = wall_hit(g.board['walls'], .5,.5,-5.,-5., SHOT_R)
        self.assertTrue(rx and ry)
        self.assertAlmostEqual(frac, (.5-HALF_WALL-SHOT_R)/5)
        self.assertAlmostEqual(circle_hit(0,0,50,0,3,0,.5), .05)
        s = Shot(0, .11, .11, -3., -3.)
        g.shots = [s]
        g.step(STILL)
        self.assertTrue(s.vx>0 and s.vy>0)
        self.assertEqual(s.bounces, 1)
        self.assertGreater(s.x, HALF_WALL+SHOT_R)

    def test_moving_with_shot_does_not_kill(self):
        g = room()
        g.step([(1,0,True), IDLE])
        for _ in range(16):
            g.step([(1,0,False), IDLE])
        self.assertTrue(g.tanks[0].alive and g.shots[0].armed)

    def test_point_blank_self_hit(self):
        g = room([(.27,2.,math.pi), (6.,3.,0.)])
        g.step([FIRE,IDLE])
        for _ in range(6):
            g.step(STILL)
        self.assertFalse(g.tanks[0].alive)
        e = g.events[0]
        self.assertEqual((e['op'], e['by'], e['seat'], e['bounces']), ('hit',0,0,1))

    def test_direct_and_swap(self):
        for i in (0,1):
            g = room()
            moves = STILL.copy()
            moves[i] = FIRE
            g.step(moves)
            while g.after is None and g.outcome is None:
                g.step(STILL)
            self.assertIsNone(g.outcome)
            for _ in range(GRACE-1):
                g.step([FIRE,FIRE])
            self.assertIsNone(g.outcome)
            self.assertEqual(sum(g.fired), 1)
            g.step(STILL)
            self.assertEqual((g.reason,g.outcome), ('survived', i))

    def test_double_order_independent(self):
        for reverse in (False, True):
            g = room()
            g.step([FIRE,FIRE])
            if reverse:
                g.shots.reverse()
            while g.outcome is None:
                g.step(STILL)
            self.assertEqual((g.reason,g.outcome), ('double',-1))
            self.assertEqual(g.events[0]['t'],g.events[1]['t'])

    def test_late_return_during_grace(self):
        g = room()
        g.shots = [Shot(0,6.22,2.5,4,0,armed=True), Shot(1,3,2.5,-4,0,armed=True)]
        g.step(STILL)
        self.assertIsNotNone(g.after)
        while g.outcome is None:
            g.step(STILL)
        self.assertEqual(g.reason, 'double')
        self.assertLess(g.tick, GRACE)

    def test_timeout_and_cap(self):
        g = room(limit=4)
        g.shots = [Shot(0,2,1,1,0) for _ in range(CAP)]
        g.step([FIRE, IDLE])
        self.assertEqual(g.fired,[0,0])
        g.advance(STILL)
        self.assertEqual((g.tick,g.outcome,g.reason), (4,-1,'timeout'))


class Items(unittest.TestCase):
    def test_contention_expiry_boost(self):
        g = room([(1.25,2.,0.),(1.75,2.,0.)])
        g.drops.append((1.5,2.,'boost'))
        g.step(STILL)
        self.assertEqual(g.collected, [0,0])
        g.step([IDLE,(1,0,False)])
        self.assertEqual(g.collected, [1,0])
        g.step([(1,0,False), IDLE])
        self.assertAlmostEqual(g.tanks[0].x, 1.25+FORWARD*1.45/HZ)
        for _ in range(POWER_TIME):
            g.step(STILL)
        self.assertFalse(g.tanks[0].power)

    def test_single_shield(self):
        g = room()
        g.drops.append((1.5,2.5,'shield'))
        g.shots = [Shot(1,1.78,2.5,-4.,0.,armed=True) for _ in range(2)]
        g.step(STILL)
        self.assertEqual([e['op'] for e in g.events], ['pickup','block','hit'])

    def test_fan_rapid_seek_beam_burst(self):
        for kind in ('fan','rapid','seek','beam','burst'):
            with self.subTest(kind=kind):
                g = room()
                g.drops.append((1.5,2.5,kind))
                if kind == 'seek':
                    g.tanks[1].y += 1
                g.step([FIRE, IDLE])
                self.assertEqual(g.fired[0], 3 if kind=='fan' else 1)
                if kind == 'beam':
                    self.assertFalse(g.tanks[1].alive)
                    self.assertTrue(any(e['op']=='beam' for e in g.events))
                elif kind == 'burst':
                    for _ in range(45):
                        g.step(STILL)
                    self.assertEqual([s.kind for s in g.shots], ['shard']*6)
                elif kind == 'rapid':
                    self.assertEqual(g.tanks[0].cooldown,9)
                elif kind == 'seek':
                    self.assertGreater(g.shots[0].vy,0)
                else:
                    self.assertEqual(len({s.vy for s in g.shots}),3)

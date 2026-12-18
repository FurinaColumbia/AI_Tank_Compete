"""Offline sensitivity check for the practice bots. No changes to the competition rules."""
import random
from unittest.mock import patch

from arena.match import play
from arena.statistics import aggregate
from engine.rules import HZ


def main():
    seeds = random.Random(3107).sample(range(2**48), 100)
    print('size  kind  games  seconds  draws  pickups  under_3s')
    for w, h in [(7, 6), (10, 8), (14, 10)]:
        with patch('engine.maze.SIZES', [(w, h)]):
            for family in ('open', 'maze'):
                rows = [play(('hard', 'medium'), seed, family, swap)
                        for seed in seeds for swap in (False, True)]
                stats = aggregate(rows)
                print(f'{w}x{h}', family, len(rows), stats['mean_seconds'], stats['draws'],
                      sum(sum(r['pickups']) for r in rows), sum(r['ticks'] < 3*HZ for r in rows),
                      flush=True)


if __name__ == '__main__':
    main()

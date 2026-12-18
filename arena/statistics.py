"""Map-paired statistics and a deterministic, outcome-diverse highlight selection."""
from collections import defaultdict
import random
from statistics import mean

from engine.rules import HZ


def winner(r):
    return -1 if r['winner'] == -1 else r['winner'] ^ int(r['swap'])


def summary(rows):
    w = [winner(r) for r in rows]
    return dict(games=len(rows), wins=[w.count(0), w.count(1)], draws=w.count(-1),
                score=[w.count(i)+w.count(-1)/2 for i in (0, 1)])


def paired_interval(rows):
    if len(rows) < 4:
        return None
    values = [(sum([1, 0, .5][winner(x)] for x in rows[i:i+2]))/2 for i in range(0, len(rows), 2)]
    rng = random.Random(312)
    sample = sorted(mean(rng.choices(values, k=len(values))) for _ in range(1000))
    return [round(sample[i]*100, 2) for i in (24, 974)]


def aggregate(rows):
    overall = summary(rows)
    by, sizes = defaultdict(list), defaultdict(list)
    totals = [dict(shots=0, self_hits=0, hits=0, bank_hits=0, pickups=0, bounces=0,
                   calls=0, cpu_ns=0, faults=0, timeouts=0, crashes=0, illegal=0) for _ in range(2)]
    for r in rows:
        by[r['kind']].append(r)
        sizes['×'.join(map(str, r['size']))].append(r)
        for i in range(2):
            item = totals[i ^ int(r['swap'])]
            for key in ('shots', 'pickups', 'bounces', 'calls', 'cpu_ns'):
                item[key] += r[key][i]
            fault = r['faults'][i]
            if fault:
                item['faults'] += 1
                item[dict(timeout='timeouts', illegal='illegal', crash='crashes', exception='crashes')[fault]] += 1
        for e in r['events']:
            if e['op'] == 'hit':
                item = totals[e['by'] ^ int(r['swap'])]
                if e['seat'] == e['by']:
                    item['self_hits'] += 1
                else:
                    item['hits'] += 1
                    item['bank_hits'] += int(e['bounces'] > 0)
    for item in totals:
        item['mean_us'] = round(item['cpu_ns']/max(1, item['calls'])/1000, 2)
    return {**overall, 'players': totals, 'maps': {k: summary(v) for k, v in by.items()},
            'sizes': {k: dict(**summary(v), mean_seconds=round(mean(r['ticks'] for r in v)/HZ, 2),
                              pickups=sum(sum(r['pickups']) for r in v)) for k, v in sizes.items()},
            'mean_seconds': round(mean(r['ticks'] for r in rows)/HZ, 2),
            'a_score_interval_pct': paired_interval(rows)}


def tags(r):
    hits = [e for e in r['events'] if e['op'] == 'hit']
    result = []
    if any(e['by'] != e['seat'] and e['bounces'] >= 2 for e in hits):
        result.append('多次反弹')
    if any(e['by'] != e['seat'] and e['bounces'] == 1 for e in hits):
        result.append('反弹命中')
    if any(e['by'] == e['seat'] for e in hits):
        result.append('回弹自伤')
    if any(e['op'] == 'block' for e in r['events']):
        result.append('护盾挡弹')
    if any(e['kind'] != 'basic' for e in hits):
        result.append('道具制胜' if r['winner'] != -1 else '特殊弹命中')
    if r['reason'] == 'double':
        result.append('同归于尽')
    if r['ticks'] >= 55*HZ and r['reason'] == 'survived':
        result.append('压哨决胜')
    if sum(r['pickups']) > 0:
        result.append('争夺补给')
    return result or [dict(survived='正面交锋', timeout='限时平局', technical='技术判定')[r['reason']]]


def highlights(rows, count):
    candidates = [r for r in rows if r['reason'] != 'technical']
    def interest(r):
        hits = [e for e in r['events'] if e['op'] == 'hit']
        return (8*sum(e['by'] != e['seat'] for e in hits)
                + 3*min(5, max([e['bounces'] for e in hits] or [0]))
                + 4*sum(r['pickups']) + min(sum(r['shots']), 10) + min(r['ticks']/HZ, 20)/4)
    candidates.sort(key=interest, reverse=True)
    selected, used = [], set()

    def choose(predicate, unique=True):
        if len(selected) >= count:
            return
        for r in candidates:
            if (not unique or r['seed'] not in used) and r not in selected and predicate(r):
                selected.append(r)
                used.add(r['seed'])
                return

    for i in (0, 1):
        choose(lambda r: winner(r) == i)
    for tag in ['多次反弹', '道具制胜', '护盾挡弹', '回弹自伤', '同归于尽', '压哨决胜', '反弹命中']:
        if not any(tag in tags(r) for r in selected):
            choose(lambda r: tag in tags(r))
    # Fill remaining seats with unrepresented board shapes first.
    for size in dict.fromkeys(tuple(r['size']) for r in candidates):
        if not any(tuple(r['size']) == size for r in selected):
            choose(lambda r: tuple(r['size']) == size)
    for _ in range(count):
        choose(lambda r: True)
    for _ in range(count):
        choose(lambda r: True, unique=False)
    return selected

"""One self-contained HTML report. No scripts or fonts are fetched from the internet."""
import csv
import json
from pathlib import Path

from .match import compact, replay
from .statistics import aggregate, highlights, tags, winner
from engine.rules import HZ

ROOT = Path(__file__).resolve().parents[1]


def write_report(path, rows, names, limit, label, meta):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    stats = aggregate(rows)
    selected = highlights(rows, limit)
    clips = []
    for r in selected:
        game = replay(r)
        clips.append(dict(id=r['id'], swap=r['swap'], winner=winner(r), reason=r['reason'],
                          shots=r['shots'], bounces=r['bounces'], events=r['events'], ticks=r['ticks'],
                          tags=tags(r), board=game.board, frames=game.frames))
    data = dict(label=label, stats=stats, names=names, hz=HZ, clips=clips)
    html = (ROOT/'web/index.html').read_text(encoding='utf-8')
    html = html.replace('/* STYLE */', (ROOT/'web/style.css').read_text(encoding='utf-8'))
    html = html.replace('/* APP */', (ROOT/'web/app.js').read_text(encoding='utf-8'))
    html = html.replace('/* DATA */', compact(data).replace('<', '\\u003c'))
    (path/'index.html').write_text(html, encoding='utf-8')
    (path/'summary.json').write_text(json.dumps(dict(**meta, names=names, label=label, results=stats,
        highlights=[r['id'] for r in selected]), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    with (path/'matches.jsonl').open('w', encoding='utf-8') as out:
        for r in rows:
            out.write(compact(r)+'\n')
    with (path/'scores.csv').open('w', newline='', encoding='utf-8-sig') as out:
        writer = csv.writer(out)
        writer.writerow(['game', 'family', 'width', 'height', 'seed', 'A_seat', 'winner', 'reason', 'ticks',
                         'A_shots', 'B_shots', 'A_pickups', 'B_pickups', 'A_fault', 'B_fault'])
        for r in rows:
            i = int(r['swap'])
            writer.writerow([r['id'], r['kind'], *r['size'], str(r['seed']), i, ('A', 'B', 'draw')[winner(r)],
                             r['reason'], r['ticks'], *[r[key][i ^ j] for key in
                                                      ('shots','pickups','faults') for j in (0,1)]])
    return stats, len(clips)

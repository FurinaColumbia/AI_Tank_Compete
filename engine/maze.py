"""Connected grids and reproducible paired arenas."""
import math
import random

from .rules import SIZES, HALF_WALL, FAMILIES

# Adapted from Ben White-Horne's generate_maze, MIT (licenses/kneasle-MIT.txt).
def generate_maze(size_x, size_y, density, rng, lanes=False):
    """
    Generate a maze of a given size, returning the maze in the form of arrays of 'right walls' and
    'bottom walls'.

    For example, the following maze:
    +---+---+---+
    |       |   |
    +---+   +   +
    |           |
    +   +---+---+
    |           |
    +---+---+---+
    would be represented as:
        right_walls: [
            [f, t],
            [f, f],
            [f, f]
        ]
        bottom_walls: [
            [t, f, f],
            [f, t, t]
        ]

    (where t = True, f = False).
    """

    class Node:
        """ A simple class to hold a single cell in the maze during Kruskal's. """

        def __init__(self, group_id, position):
            self.group_id = group_id
            self.position = position

    class Edge:
        """
        A simple class to hold a single connection between two Nodes, which may or may not have a
        wall added to it.
        """

        def __init__(self, orientation, position, enabled):
            self.orientation = orientation
            self.position = position
            self.enabled = enabled

    nodes = [Node(i + j * size_x, (i, j))
             for j in range(size_y)
             for i in range(size_x)]

    edges = [
        Edge("r", (i, j), True)
        for j in range(size_y)
        for i in range(size_x - 1)
    ] + [
        Edge("b", (i, j), True)
        for j in range(size_y - 1)
        for i in range(size_x)
    ]

    rng.shuffle(edges)
    if lanes:
        # Bias the spanning tree toward long horizontal runs, with breaks.
        edges.sort(key=lambda e: rng.random() + (0.53 if e.orientation == 'b' else 0))

    for edge in edges:
        if edge.orientation == "r":
            parent_nodes = [nodes[edge.position[0] + size_x * edge.position[1]],
                            nodes[edge.position[0] + 1 + size_x * edge.position[1]]]

        else:
            parent_nodes = [nodes[edge.position[0] + size_x * edge.position[1]],
                            nodes[edge.position[0] + size_x * (edge.position[1] + 1)]]

        if parent_nodes[0].group_id != parent_nodes[1].group_id:
            edge.enabled = False

            dead_group_id = parent_nodes[1].group_id

            for node in nodes:
                if node.group_id == dead_group_id:
                    node.group_id = parent_nodes[0].group_id

    enabled_edges = list(filter(lambda edge: edge.enabled, edges))

    rng.shuffle(enabled_edges)

    for i in range(round((size_x - 1) * (size_y - 1) * (1 - density))):
        enabled_edges[i].enabled = False

    right_edges = [[True for i in range(size_x - 1)] for i in range(size_y)]
    bottom_edges = [[True for i in range(size_x)] for i in range(size_y - 1)]

    for edge in edges:
        if edge.orientation == "r":
            right_edges[edge.position[1]][edge.position[0]] = edge.enabled

        if edge.orientation == "b":
            bottom_edges[edge.position[1]][edge.position[0]] = edge.enabled

    return (right_edges, bottom_edges)
# End of adapted routine.


def walls_from_grid(w, h, right, bottom):
    """Merge adjacent panels. A wall is (min_x, min_y, max_x, max_y)."""
    r = HALF_WALL
    walls = [(-r, -r, w+r, r), (-r, h-r, w+r, h+r),
             (-r, -r, r, h+r), (w-r, -r, w+r, h+r)]
    for vertical, rows in ((False, bottom), (True, zip(*right))):
        for k, row in enumerate(rows, 1):
            start = None
            for end, solid in enumerate([*row, False]):
                if solid and start is None:
                    start = end
                elif not solid and start is not None:
                    walls.append((k-r, start-r, k+r, end+r) if vertical else
                                 (start-r, k-r, end+r, k+r))
                    start = None
    return walls


def make_board(seed, kind):
    if kind not in FAMILIES:
        raise ValueError('Unknown map family')
    rng = random.Random(f'board/1/{seed}')
    w, h = random.Random(f"size/1/{seed}").choice(SIZES)
    density = dict(open=.46, mixed=.64, maze=.87, lanes=.78)[kind]
    right, bottom = generate_maze(w, h, density, rng, kind == 'lanes')
    # Separate starts on the longer axis, with independent offsets on the other.
    if w >= h:
        x, u = rng.randrange(2)+.5, w-rng.randrange(2)-.5
        y, v = rng.randrange(h)+.5, rng.randrange(h)+.5
    else:
        y, v = rng.randrange(2)+.5, h-rng.randrange(2)-.5
        x, u = rng.randrange(w)+.5, rng.randrange(w)+.5
    # Each heading faces an open neighboring cell.
    def spawn(x, y):
        i, j = int(x), int(y)
        angles = []
        if i+1 < w and not right[j][i]:
            angles.append(0.)
        if j+1 < h and not bottom[j][i]:
            angles.append(math.pi/2)
        if i and not right[j][i-1]:
            angles.append(math.pi)
        if j and not bottom[j-1][i]:
            angles.append(-math.pi/2)
        return (x, y, rng.choice(angles))
    return dict(width=w, height=h, kind=kind, walls=walls_from_grid(w, h, right, bottom),
                starts=[spawn(x, y), spawn(u, v)])

# Third-party code

* [Ben White-Horne, maze_gen.py](https://github.com/kneasle/tank-trouble/blob/0d0468ec373c522d38c7872d7afefd819a29b8b8/maze_gen.py), [MIT](licenses/kneasle-MIT.txt). The grid generator in engine/maze.py adapts generate_maze with an explicit local RNG. Geometry output, map families and spawn selection are independent.
* [Adam Quinn Snow, leqra src/game.go](https://github.com/nhooyr/leqra/blob/2316dc90ab3aaa0da3c920799f2fed6fea688b30/src/game.go), [MIT](licenses/leqra-MIT.txt). The sweepWall and circleHit math is adapted to Python in engine/geometry.py with ties merged across walls. The surrounding simulation, rules and UI are new.
* Tournament design inspiration: [meow-ai-arena](https://github.com/chen-006/meow-ai-arena/tree/9ec935f4e0b0c40439e2c014278ff46d8bddddec/tank). No source, art, game levels, sound or contestant code from that show is bundled.

Both license texts travel with the practice kit. All arena maps are procedurally generated.

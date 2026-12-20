# extra.py example (from the second test short): a window that breaks on a word. Copy it into a short as extra.py;
# build.py runs it at the end with S (story and cues), W (world), CAM (camera) and cc (the engine).
import numpy as np
HOLE = (['................',
         '................',
         '.......gg.......',
         '......gKKg..g...',
         '..g..gKKKKggg...',
         '...ggKKKKKKKg...',
         '...gKKKKKKKKKg..',
         '..gKKKKKKKKKKg..',
         '...gKKKKKKKKg...',
         '...gKKKKKKKKKg..',
         '....gKKKKKKKg...',
         '...ggKKgKKKg....',
         '..g..gg.gKg.....',
         '.........g......',
         '................',
         '................'], {'K': '#1c1612', 'g': '#e8f6ff'})
CRASH = S.t('1:this') + 0.28
hole = cc.item('hole', HOLE, px=1 / 16)
hole.location = (2.5, 2.965, 2.5)
T = S.times()
for o in [hole] + list(hole.children_recursive):
    if o.type == 'MESH': cc.bake(o, 'hide_render', T < CRASH, constant=True)
cc.burst(S, CRASH, cc.Vector((2.5, 2.85, 2.5)), n=16, cols=('#d8f0ff', '#a9d6ee', '#ffffff'), size=.07, speed=2.6, life=1.4, seed=7)

import unittest
from types import SimpleNamespace
from PySide6.QtCore import QPointF,QRectF
from canvas_layout import arrange


class Card:
    def __init__(self,x,y,w=400,h=240):
        self.pos = QPointF(x,y)
        self.w,self.h = w,h
    def x(self):
        return self.pos.x()
    def y(self):
        return self.pos.y()


def link(a,b):
    return SimpleNamespace(src=a,dst=b,slot=3)


class LayoutTests(unittest.TestCase):
    def check_bounds(self,result):
        bounds = []
        for n,p in result.items():
            rect = QRectF(p.x(),p.y(),n.w,n.h)
            self.assertFalse(any(r.intersects(rect) for r in bounds))
            bounds.append(rect)

    def test_workflows(self):
        a,b,c,d,e,f = [Card(0,0,400+i*50,250+i*40) for i in range(6)]
        edges = [link(a,c),link(b,c),link(c,d),link(e,f)]
        cards = [a,b,c,d,e,f]
        result = arrange(cards,edges)
        self.check_bounds(result)
        for wire in edges:
            self.assertGreater(result[wire.dst].x(),result[wire.src].x()+wire.src.w)
            self.assertEqual(wire.slot,3)
        for n,pos in result.items():
            n.pos = pos
        self.assertEqual(result,arrange(cards,edges))

    def test_selection_respects_fixed(self):
        a,b,z = Card(0,0),Card(10,10),Card(0,0,1200,400)
        result = arrange([a,b],[link(a,b)],[z])
        self.assertNotIn(z,result)
        self.check_bounds({**result,z:z.pos})
        self.assertEqual(z.pos,QPointF())

    def test_cycles_and_free_cards(self):
        cards = [Card(10,10) for _ in range(15)]
        a,b = cards[:2]
        result = arrange(cards,[link(a,b),link(b,a)])
        self.assertEqual(len(result),len(cards))
        self.check_bounds(result)

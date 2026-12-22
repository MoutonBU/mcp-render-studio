from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase
from tempfile import TemporaryDirectory
from PySide6.QtCore import QPointF
from canvas_navigation import align, point_path, read


class NavigationTests(TestCase):
    def test_magnetic_alignment(self):
        node = NS(w=100,h=60)
        other = NS(x=lambda:200,y=lambda:120,w=100,h=60)
        scene = NS(mouseGrabberItem=lambda:node, selectedItems=lambda:[node])
        c = NS(nav=NS(),scene=lambda:scene,nodes=[node,other],transform=lambda:NS(m11=lambda:1))
        self.assertEqual(align(c,node,QPointF(204,300)),[200,None])
        self.assertEqual(c.nav.guides,[(0,200)])
        scene.selectedItems=lambda:[node,other]
        self.assertEqual(align(c,node,QPointF(204,300)),(None,None))
        self.assertFalse(c.nav.guides)

    def test_unreadable_workspace_unchanged(self):
        with TemporaryDirectory() as folder:
            file=Path(folder)/"saved.json"
            file.write_bytes(b"broken")
            self.assertEqual(read(file),{})
            self.assertEqual(file.read_bytes(),b"broken")

    def test_motion_and_cancel(self):
        import cv2
        import numpy as np
        with TemporaryDirectory() as folder:
            path=str(Path(folder)/"motion.mp4")
            writer=cv2.VideoWriter(path,cv2.VideoWriter_fourcc(*"mp4v"),24,(320,200))
            if not writer.isOpened():
                self.skipTest("MPEG-4 encoder unavailable")
            for i in range(25):
                image=np.zeros((200,320,3),np.uint8)
                cv2.rectangle(image,(50+2*i,70+i),(90+2*i,110+i),(255,255,255),-1)
                writer.write(image)
            writer.release()
            rows,lost=point_path(path,(50,70),lambda *_:None,lambda:False)
            self.assertFalse(lost)
            self.assertEqual(len(rows),26)
            _,x,y=rows[-1].split(",")
            self.assertAlmostEqual(float(x),98,delta=.25)
            self.assertAlmostEqual(float(y),94,delta=.25)
            self.assertEqual(point_path(path,(50,70),None,lambda:True),([],False))

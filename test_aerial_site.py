import unittest

from PySide6.QtGui import QImage, QColor
import aerial_site as a


class AerialTests(unittest.TestCase):
    def setUp(self):
        self.grid = ([-50, 0, 50], [[-4, -4, -4], [0, 0, 0], [4, 4, 4]])
        self.site = dict(grid=self.grid, original_bl=[], lat=-34, lon=23, z0=80, bl=[])
        self.cfg = dict(width=100, aspect=.5, centre=[.5, .5], heights=1,
                        traces=[([(.4,.1),(.6,.1),(.6,.3),(.4,.3)], 6)])

    def test_north_and_height(self):
        b = a.buildings(self.site, self.cfg)[0]
        self.assertAlmostEqual(b["loc"][0][0], -10)
        self.assertAlmostEqual(b["loc"][0][1], 20)
        self.assertAlmostEqual(b["ground"],81.2)
        self.assertEqual(b["height"],6)
        self.site["original_bl"] = [b]
        self.assertEqual(len(a.buildings(self.site,self.cfg)),1)

    def test_cutout_registration(self):
        mesh = a.V.terrain_from_grid(self.grid, [[(-5,-5),(5,-5),(5,5),(-5,5)]])
        m = a.drape(mesh, QImage(), 50)
        self.assertEqual(len(m.f),len(m.uv))
        for face,uv in zip(m.f,m.uv):
            for i,(u,v) in zip(face,uv):
                x,y,_ = m.v[i]
                self.assertAlmostEqual(x,100*u-50)
                self.assertAlmostEqual(y,100*v-50)

    def test_plant_mask(self):
        texture = QImage(100,100,QImage.Format.Format_RGB32)
        texture.fill(QColor("#327840"))
        mask = [[(-51,-51),(51,-51),(51,51),(-51,51)]]
        self.assertFalse(a.shrubs(self.site,texture,mask,10).v)
        self.assertTrue(a.shrubs(self.site,texture,[],10).v)

    def test_flight(self):
        cam = a.V.Camera((2,4,3),190,12,50,60)
        start = a.flight(cam,0,150,40,15)
        self.assertEqual((start.dist,start.pitch,start.yaw),(150,40,205))
        self.assertEqual(a.flight(cam,1,150,40,15).eye(),cam.eye())
        self.assertEqual(a.flight(cam,.5,150,40,15).dist,100)

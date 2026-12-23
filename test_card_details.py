import unittest
from types import SimpleNamespace
from PySide6.QtWidgets import (QApplication,QComboBox,QGraphicsScene,QHBoxLayout,QLabel,
                              QPlainTextEdit,QPushButton,QSpinBox,QVBoxLayout,QWidget)
from card_details import install


class CardDetailsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_fold(self):
        scene = QGraphicsScene()
        gw = QWidget()
        c = SimpleNamespace(gw=gw, vbox=QVBoxLayout(gw), row=QHBoxLayout(),
                            prompt=QPlainTextEdit(),model=QComboBox(),run_btn=QPushButton("Generate"),
                            status=QLabel("Ready"),count=QSpinBox(),MIN_W=380,PANEL_H=280,h=550,w=480,
                            canvas=SimpleNamespace(touch=lambda:None))
        c.prompt.setFixedHeight(54)
        c.vbox.addWidget(c.prompt)
        neg = QPlainTextEdit("Keep this")
        neg.setFixedHeight(48)
        c.vbox.addWidget(neg)
        neg.setMinimumWidth(560)
        c.count.setRange(1,8)
        c.row.addWidget(c.model)
        c.row.addWidget(c.count)
        c.row.addWidget(c.run_btn)
        c.vbox.addLayout(c.row)
        hidden = QPushButton("Unsupported")
        hidden.hide()
        c.vbox.addWidget(hidden)
        c.vbox.addWidget(c.status)
        def apply_size(w,h,user):
            c.w,c.h = w,h
        c.apply_size = apply_size
        c.on_resize = lambda: gw.resize(c.w,c.PANEL_H)
        proxy = scene.addWidget(gw)
        install(c)
        self.app.processEvents()
        compact = c.h
        self.assertLess(compact,550)
        self.assertFalse(neg.isVisible())
        self.assertFalse(c.count.isHidden())
        self.assertTrue(all(w.isVisible() for w in (c.prompt,c.model,c.run_btn,c.status)))
        for _ in range(3):
            c.details_btn.click()
            self.app.processEvents()
            self.assertGreater(c.h,compact)
            self.assertGreater(c.w,560)
            self.assertTrue(neg.isVisible() and c.count.isVisible())
            self.assertTrue(hidden.isHidden())
            self.assertEqual(c.h-c.PANEL_H,270)
            c.count.setValue(3)
            c.details_btn.click()
            self.app.processEvents()
            self.assertEqual(c.h,compact)
            self.assertEqual(c.w,480)
            self.assertIn("×3",c.details_btn.text())
            self.assertEqual(neg.toPlainText(),"Keep this")
            self.assertEqual(proxy.size().height(),c.PANEL_H)

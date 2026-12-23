"""Keep the primary generation controls visible while folding optional rows."""
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget


def install(card):
    if hasattr(card,"details_btn"):
        return
    outer = card.vbox
    card.row.removeWidget(card.model)
    card.row.removeWidget(card.run_btn)
    outer.removeWidget(card.prompt)
    outer.removeWidget(card.status)
    panel = card.details_panel = QWidget(card.gw)
    inner = QVBoxLayout(panel)
    inner.setContentsMargins(0,0,0,0)
    inner.setSpacing(outer.spacing())
    # Fold the parent, leaving each model's explicit visibility flags intact.
    while outer.count():
        item = outer.takeAt(0)
        if item.layout() is not None:
            layout = item.layout()
            layout.setParent(None)
            inner.addLayout(layout)
        elif item.widget() is not None:
            inner.addWidget(item.widget())
        else:
            inner.addItem(item)
    panel.hide()
    outer.addWidget(card.prompt)
    primary = QHBoxLayout()
    primary.addWidget(card.model,1)
    button = card.details_btn = QPushButton()
    button.setCheckable(True)
    button.setToolTip("Show or hide settings. Hidden options still apply.")
    primary.addWidget(button)
    primary.addWidget(card.run_btn)
    outer.addLayout(primary)
    outer.addWidget(panel)
    outer.addWidget(card.status)

    def caption(*_):
        count = card.count.value() if hasattr(card,"count") else 1
        suffix = f" · ×{count}" if count>1 else ""
        button.setText(("Less" if button.isChecked() else "Advanced")+suffix)

    compact_minimum = card.MIN_W

    def resize(opened, initial=False):
        panel.setVisible(opened)
        caption()
        inner.invalidate()
        inner.activate()
        outer.invalidate()
        outer.activate()
        height = max(1,outer.minimumSize().height()+4)
        delta = height-card.PANEL_H
        card.PANEL_H = height
        card.MIN_H = height+120
        card.MIN_W = max(compact_minimum,outer.minimumSize().width()+2)
        width = card.w
        if opened:
            card._compact_width = width
            card._expanded_width = max(width,card.MIN_W)
            width = card._expanded_width
        elif not initial and width == card._expanded_width:
            width = card._compact_width
        card.apply_size(max(width,card.MIN_W),card.h+delta,user=False)
        card.on_resize()
        if not initial and not getattr(card.canvas,"_loading",False):
            card.canvas.touch()

    if hasattr(card,"count"):
        card.count.valueChanged.connect(caption)
    button.toggled.connect(resize)
    resize(False,True)

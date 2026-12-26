"""Shared artwork, banner and virtualized article cards."""
from functools import lru_cache
from pathlib import Path
import zlib

from PySide6.QtCore import Qt, QRectF, QRect, QSize, Signal, QTimer, QVariantAnimation, QEasingCurve
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap,
    QLinearGradient, QTextLayout, QTextOption,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QListWidget, QListView, QStyledItemDelegate, QWidget,
    QPushButton, QStyle, QComboBox,
)
from wandroid_api import plain

ROOT = Path(__file__).resolve().parent
ROLE = Qt.ItemDataRole.UserRole
VIOLET = "#6948ed"
INK = "#21233c"
MUTED = "#737892"
WHITE = "#ffffff"
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
NO_PEN = Qt.PenStyle.NoPen


def font(size, bold=False):
    f = QFont("Microsoft YaHei UI")
    f.setPixelSize(size)
    f.setBold(bold)
    return f


def quality(p):
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)


@lru_cache(None)
def asset(name):
    return QPixmap(str(ROOT / "assets" / (name + ".png")))


@lru_cache(None)
def tile(banner, index):
    image = asset("panorama" if banner else "covers")
    columns = 1 if banner else 3
    w, h = image.width() / columns, image.height() / 3
    return image.copy(round(index % columns * w) + 2, round(index // columns * h) + 2,
                      int(w) - 4, int(h) - 4)


@lru_cache(None)
def symbol(name, color=MUTED):
    pix = asset(name).copy()
    with QPainter(pix) as p:
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(pix.rect(), QColor(color))
    return pix


def icon(name, color=MUTED):
    result = QIcon(symbol(name, color))
    result.addPixmap(symbol(name, VIOLET), QIcon.Mode.Normal, QIcon.State.On)
    return result


def rounded(p, rect, radius, fill, edge=None):
    p.setPen(QPen(QColor(edge), 1) if edge else NO_PEN)
    p.setBrush(QColor(fill))
    p.drawRoundedRect(QRectF(rect), radius, radius)


@lru_cache(None)
def logo():
    image = QPixmap(128, 128)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as p:
        quality(p)
        g = QLinearGradient(0, 0, 114, 128)
        g.setColorAt(0, QColor("#9e80ff"))
        g.setColorAt(1, QColor("#5438e7"))
        p.setBrush(g)
        p.setPen(NO_PEN)
        p.drawRoundedRect(0, 0, 128, 128, 38, 38)
        p.setPen(QPen(QColor(WHITE), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(36, 32, 47, 49)
        p.drawLine(92, 32, 81, 49)
        rounded(p, QRect(18, 43, 92, 57), 26, WHITE)
        for x in (42, 76):
            rounded(p, QRect(x, 60, 10, 21), 5, VIOLET)
    return image


def cover(p, box, pix, radius, zoom=1., anchor=.5):
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(box), radius, radius)
    p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
    scale = min(pix.width() / box.width(), pix.height() / box.height()) / zoom
    w, h = box.width() * scale, box.height() * scale
    p.drawPixmap(QRectF(box), pix, QRectF((pix.width() - w) * anchor,
                                         (pix.height() - h) / 2, w, h))
    p.restore()


def label(p, box, title, size, color, bold=False, align=LEFT):
    p.setFont(font(size, bold))
    p.setPen(QColor(color))
    p.drawText(box, align, p.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, box.width()))


def headline(p, box, title, size, color, spacing):
    layout = QTextLayout(title, font(size, True))
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    layout.setTextOption(opt)
    layout.beginLayout()
    first = layout.createLine()
    if not first.isValid():
        layout.endLayout()
        return
    first.setLineWidth(box.width())
    n = len(title.encode("utf-16-le")[:first.textLength() * 2].decode("utf-16-le"))
    layout.endLayout()
    for i, line in enumerate((title[:n].strip(), title[n:].strip())):
        label(p, QRect(box.x(), box.y() + spacing * i, box.width(), spacing), line, size, color, True)


def topic(row):
    name = plain(row.get("title"))
    key = name.lower()
    if row.get("_top"):
        return "置顶", 6
    for words, title, index in (
        (("周刊", "周报", "月刊"), "技术周刊", 8),
        (("kotlin", "协程"), "Kotlin", 2),
        (("flutter", "dart"), "Flutter", 4),
        (("架构", "compose", "viewmodel", "mvvm"), "架构设计", 1),
        (("ai ", "模型", "智能", "agent", "gpt"), "AI", 5),
        (("音频", "视频", "音视频", "播放器"), "音视频", 7),
        (("性能", "优化", "进阶"), "性能优化", 6),
        (("android", "安卓"), "Android", 0),
    ):
        if any(word in key for word in words):
            return title, index
    tag = plain(row.get("chapterName"))
    return (tag if tag and tag != "自助" else "开发实践"), (3, 6, 0, 1)[zlib.crc32(name.encode()) % 4]


def button(text, slot, name="", glyph=None):
    control = QPushButton(text)
    control.setObjectName(name)
    control.setCursor(Qt.CursorShape.PointingHandCursor)
    control.clicked.connect(slot)
    if glyph:
        control.setIcon(icon(glyph))
        control.setIconSize(QSize(19, 19))
    return control


class Selector(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            quality(p)
            p.setPen(QPen(QColor(MUTED), 1.6))
            x, y = self.width() - 17, self.height() // 2
            p.drawLine(x - 4, y - 2, x, y + 2)
            p.drawLine(x, y + 2, x + 4, y - 2)


class Banner(QWidget):
    activated = Signal(str)

    def __init__(self):
        super().__init__()
        self.entries = []
        self.index = self.previous = 0
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("今日推荐")
        self.fade = QVariantAnimation(self)
        self.fade.setDuration(380)
        self.fade.setStartValue(0.)
        self.fade.setEndValue(1.)
        self.fade.valueChanged.connect(lambda _: self.update())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(8500)
        self.arrows = []
        for step, hint in [(-1, "上一条推荐"), (1, "下一条推荐")]:
            b = button("", lambda _, s=step: self.advance(s), "arrow")
            b.setParent(self)
            b.setFixedSize(32, 32)
            b.setToolTip(hint)
            b.setAccessibleName(hint)
            pic = symbol("next", WHITE)
            if step < 0:
                pic = QPixmap.fromImage(pic.toImage().flipped(Qt.Orientation.Horizontal))
            b.setIcon(QIcon(pic))
            self.arrows.append(b)

    def populate(self, entries):
        self.fade.stop()
        self.entries = entries
        self.index = self.previous = 0
        self.timer.start()
        for b in self.arrows:
            b.setVisible(len(entries) > 1)
        self.setVisible(bool(entries))
        self.update()

    def tick(self):
        if self.isVisible() and self.window().isActiveWindow() and not self.underMouse() and not self.hasFocus():
            self.advance(1)

    def advance(self, step):
        if len(self.entries) < 2:
            return
        self.previous = self.index
        self.index = (self.index + step) % len(self.entries)
        self.fade.stop()
        self.fade.start()
        self.timer.start()

    def resizeEvent(self, event):
        for i, b in enumerate(self.arrows):
            b.move(self.width() - 92 + i * 39, self.height() - 49)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.activate()

    def activate(self):
        if self.entries:
            self.activated.emit(self.entries[self.index].get("url") or "")

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Space):
            self.activate()
        elif event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Left):
            self.advance(1 if event.key() == Qt.Key.Key_Right else -1)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        if not self.entries:
            return
        with QPainter(self) as p:
            quality(p)
            w, h = self.width(), self.height()
            if self.fade.state() == QVariantAnimation.State.Running:
                cover(p, self.rect(), tile(True, self.previous % 3), 20, anchor=.83)
                p.setOpacity(self.fade.currentValue())
            cover(p, self.rect(), tile(True, self.index % 3), 20, anchor=.83)
            p.setOpacity(1)
            gradient = QLinearGradient(0, 0, w * .68, 0)
            gradient.setColorAt(0, QColor(36, 10, 89, 180))
            gradient.setColorAt(1, QColor(43, 15, 94, 0))
            p.setPen(NO_PEN)
            p.setBrush(gradient)
            p.drawRoundedRect(self.rect(), 20, 20)
            x = 34 if w > 680 else 22
            y = h // 2
            p.drawPixmap(QRect(x, y-63, 18, 18), symbol("spark-on", "#ffe39a"))
            label(p, QRect(x+25, y-65, 220, 22), "今日推荐", 14, WHITE, True)
            title = plain(self.entries[self.index].get("title"))
            size = min(31, max(20, w // 30))
            label(p, QRect(x, y-42, int(w*.61), 51), title, size, WHITE, True)
            rounded(p, QRect(x, y+23, 120, 36), 18, WHITE)
            label(p, QRect(x+19, y+23, 74, 36), "查看详情", 14, "#5633c8", True)
            p.drawPixmap(QRect(x+87, y+33, 16, 16), symbol("next", VIOLET))
            dx = w // 2 - (len(self.entries) * 13 + 14) // 2
            for i in range(len(self.entries)):
                width = 20 if self.index == i else 6
                rounded(p, QRect(dx, h-21, width, 6), 3, WHITE if width == 20 else "#88ffffff")
                dx += width + 7


class Cards(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().cell

    @staticmethod
    def bookmark(rect, grid):
        return QRect(rect.right() - 53, rect.y() + (23 if grid else 33), 30, 30)

    def paint(self, p, option, index):
        view = self.parent()
        row = index.data(ROLE) or {}
        title = plain(row.get("title")) or "未命名文章"
        tag, photo = topic(row)
        photo = row.get("_art", photo)
        grid = view.grid
        p.save()
        quality(p)
        hover = view.hover == index.row()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        progress = view.lift if hover else 0
        box = option.rect.adjusted(7, 6, -7, -8).translated(0, -int(3 * progress))
        x, y, w, h = box.getRect()
        rounded(p, box.translated(0, 3), 17, "#0b4e4586")
        rounded(p, box, 17, WHITE, "#9982fa" if selected or hover else "#e9eaf5")
        if grid:
            image = QRect(x+10, y+10, w-20, view.picture)
            body = QRect(x+16, image.bottom()+10, w-32, 48)
        else:
            image = QRect(x+10, y+10, 130, h-20)
            body = QRect(x+158, y+10, w-218, 48)
        cover(p, image, tile(False, photo), 11, 1 + .05 * progress)
        headline(p, body, title, 16, VIOLET if hover else INK, 23)
        mark = self.bookmark(option.rect, grid).translated(0, -int(3 * progress))
        if row.get("id"):
            rounded(p, mark, 15, "#efffffff" if grid else "#f3f2fb")
            saved = row.get("collect") or view.favorites
            glyph = symbol("saved-on" if saved else "saved", VIOLET if saved else "#52546f")
            p.drawPixmap(mark.adjusted(6, 6, -6, -6), glyph)
        pos = y+h-35
        width = min(QFontMetrics(font(12)).horizontalAdvance(tag)+16, max(60, body.width() // 3))
        badge = QRect(body.x(), pos, width, 22)
        rounded(p, badge, 6, "#f0edff")
        label(p, badge.adjusted(5, 0, -5, 0), tag, 12, "#6646d7", align=CENTER)
        who = plain(row.get("author") or row.get("shareUser") or row.get("superChapterName"))
        when = plain(row.get("niceDate") or row.get("niceShareDate")).split(" ")[0]
        date_w = QFontMetrics(font(12)).horizontalAdvance(when) + 2
        label(p, QRect(badge.right()+10, pos, max(0, body.width()-width-date_w-18), 22), who, 12, MUTED)
        label(p, QRect(body.right()-date_w, pos, date_w, 22), when, 12, MUTED)
        p.restore()


class Feed(QListWidget):
    save = Signal()
    preview = Signal()

    def __init__(self):
        super().__init__()
        self.cell = QSize(300, 236)
        self.picture = 128
        self.hover = -1
        self.point = QRect().center()
        self.lift = 0
        self.favorites = False
        self.grid = True
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setItemDelegate(Cards(self))
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(0.)
        self.animation.setEndValue(1.)
        self.animation.setDuration(175)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.animate)
        self.entered.connect(lambda index: self.highlight(index.row()))
        self.viewportEntered.connect(lambda: self.highlight(-1))
        self.click = QTimer(self)
        self.click.setSingleShot(True)
        self.click.timeout.connect(self.preview.emit)
        self.itemClicked.connect(self.picked)
        self.itemActivated.connect(lambda _: self.click.stop())
        self.model().modelAboutToBeReset.connect(self.click.stop)

    def mousePressEvent(self, event):
        self.point = event.position().toPoint()
        super().mousePressEvent(event)

    def picked(self, item):
        self.click.stop()
        if Cards.bookmark(self.visualItemRect(item), self.grid).adjusted(-4,-4,4,4).contains(self.point):
            self.save.emit()
        else:
            self.click.start(245)

    def animate(self, value):
        self.lift = value
        if 0 <= self.hover < self.count():
            self.viewport().update(self.visualItemRect(self.item(self.hover)))

    def highlight(self, row):
        if row != self.hover:
            self.hover = row
            self.animation.stop()
            self.lift = 0
            if row >= 0:
                self.animation.start()
            self.viewport().update()

    def leaveEvent(self, event):
        self.highlight(-1)
        super().leaveEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def arrange(self):
        width = max(100, self.viewport().width() - 9)
        columns = max(1, min(5, width // 279)) if self.grid else 1
        w = width // columns
        self.picture = min(167, max(111, (w - 34) // 2))
        size = QSize(w, self.picture + 124 if self.grid else 116)
        if size != self.cell:
            self.cell = size
            self.setGridSize(size)
            self.doItemsLayout()

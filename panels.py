"""Article preview and optional in-window browser."""
import os
import sys
from html import escape

from PySide6.QtCore import Qt, QUrl, QEasingCurve, QPropertyAnimation, QPoint, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap, QShortcut, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QVBoxLayout, QWidget, QLabel, QTextBrowser,
    QLineEdit, QProgressBar,
)
from artwork import button, cover, quality, tile, topic, ROLE
from wandroid_api import plain

if sys.platform == "win32":
    os.environ["QT_WEBVIEW_PLUGIN"] = "webview2"
try:
    from PySide6.QtWebView import QWebView, QtWebView, QWebViewSettings
except ImportError:
    QWebView = None


def initialize():
    if QWebView:
        QtWebView.initialize()


def address(value):
    if not value:
        return None
    url = QUrl("https://www.wanandroid.com/").resolved(QUrl(value))
    if url.isValid() and url.host() and not url.userInfo() and url.scheme() in ("https", "http"):
        return url
    return None


class Reader(QWidget):
    def __init__(self, url, close, *, test=False):
        super().__init__()
        self.current = url
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        bar.addWidget(button("返回应用", close, "primary"))
        self.view = QWebView()
        self.back = button("后退", self.view.goBack)
        self.forward = button("前进", self.view.goForward)
        self.location = QLineEdit()
        self.location.setReadOnly(True)
        self.location.setAccessibleName("当前网址")
        self.location.setMinimumWidth(100)
        for b in (self.back, self.forward, button("刷新", self.view.reload)):
            bar.addWidget(b)
        bar.addWidget(self.location, 1)
        bar.addWidget(button("系统浏览器打开", lambda: QDesktopServices.openUrl(self.current)))
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)
        layout.addWidget(self.progress)
        self.message = QLabel()
        self.message.hide()
        layout.addWidget(self.message)
        self.surface = QWidget.createWindowContainer(self.view, self)
        layout.addWidget(self.surface, 1)
        self.view.settings().setAttribute(QWebViewSettings.WebAttribute.AllowFileAccess, False)
        self.view.urlChanged.connect(self.sync)
        self.view.loadProgressChanged.connect(self.progress.setValue)
        self.view.loadingChanged.connect(self.changed)
        self.sync(url)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.failed)
        self.timeout.start(15000)
        if test:
            QTimer.singleShot(0, self, lambda: self.view.loadHtml("<title>Offline test</title>WebView2"))
        else:
            QTimer.singleShot(0, self, lambda: self.view.setUrl(url))

    def failed(self):
        self.message.setText("网页加载遇到问题，请刷新或点击右上角的「系统浏览器打开」。")
        self.message.show()
        self.progress.hide()

    def sync(self, url):
        if address(url.toString()):
            self.current = url
            self.location.setText(url.toString())
            self.location.setCursorPosition(0)
        self.back.setEnabled(self.view.canGoBack())
        self.forward.setEnabled(self.view.canGoForward())

    def changed(self, info):
        self.sync(info.url())
        self.message.hide()
        self.progress.setVisible(self.view.isLoading())
        if info.status().name == "Started":
            self.timeout.start(15000)
        else:
            self.timeout.stop()
            if info.status().name == "Failed":
                self.failed()


class Preview(QWidget):
    def __init__(self, parent, open_link, save):
        super().__init__(parent)
        self.hide()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.panel = QWidget(self)
        self.panel.setObjectName("drawer")
        column = QVBoxLayout(self.panel)
        column.setContentsMargins(25, 24, 25, 24)
        column.setSpacing(16)
        head = QHBoxLayout()
        title = QLabel("文章预览")
        title.setObjectName("section")
        head.addWidget(title, 1)
        head.addWidget(button("关闭  Esc", self.hide))
        column.addLayout(head)
        self.photo = QLabel()
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(self.photo)
        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        column.addWidget(self.text, 1)
        controls = QHBoxLayout()
        self.copy = button("复制链接", self.copy_link)
        self.favorite = button("收藏", save)
        controls.addWidget(self.copy)
        controls.addWidget(self.favorite)
        column.addLayout(controls)
        actions = QHBoxLayout()
        self.external = button("系统浏览器打开", lambda: open_link(self.url, False))
        self.internal = button("应用内打开", lambda: open_link(self.url, True), "primary")
        self.internal.setVisible(bool(QWebView))
        actions.addWidget(self.external)
        actions.addWidget(self.internal)
        column.addLayout(actions)
        self.escape = QShortcut("Esc", self)
        self.escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.escape.activated.connect(self.hide)
        self.slide = QPropertyAnimation(self.panel, b"pos", self)
        self.slide.setDuration(245)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)

    def copy_link(self):
        QApplication.clipboard().setText(address(self.url).toString())
        self.copy.setText("已复制")

    def resizeEvent(self, event):
        self.slide.stop()
        self.panel.setGeometry(self.width()-440, 0, 440, self.height())

    def mousePressEvent(self, event):
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.hide()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(25, 18, 65, 95))

    def present(self, item, animate=True):
        row = item.data(ROLE)
        self.url = row.get("link", "")
        self.copy.setText("复制链接")
        for action in (self.copy, self.internal, self.external):
            action.setEnabled(bool(address(self.url)))
        tag, index = topic(row)
        photo = QPixmap(760, 372)
        photo.fill(Qt.GlobalColor.transparent)
        with QPainter(photo) as painter:
            quality(painter)
            cover(painter, photo.rect(), tile(False, row.get("_art", index)), 26)
        photo.setDevicePixelRatio(2)
        self.photo.setPixmap(photo)
        meta = "   ·   ".join(filter(None, [plain(row.get(field)) for field in
                                          ("author", "shareUser", "niceDate")]))
        feed = item.listWidget()
        links = []
        for step in range(1, min(4, feed.count())):
            i = (feed.row(item) + step) % feed.count()
            title = escape(feed.item(i).text())
            links.append(f'<p><a style="text-decoration:none;color:#6744d6" href="article:{i}">{title}</a></p>')
        related = '<br><b>接着读</b>' + "".join(links) if links else ""
        self.text.setHtml(
            f'<p style="color:#6948ed">{escape(tag)}</p>'
            f'<h2 style="color:#22233b">{escape(plain(row.get("title")))}</h2>'
            f'<p style="color:#737892">{escape(meta)}</p>'
            f'<p style="line-height:165%">{escape(plain(row.get("desc")))}</p>'
            f'<p style="color:#737892">{escape(QUrl(self.url or "").host())}</p>'
            + related
        )
        self.text.verticalScrollBar().setValue(0)
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus()
        if not animate:
            return
        self.slide.setStartValue(QPoint(self.width(), 0))
        self.slide.setEndValue(QPoint(self.width()-440, 0))
        self.slide.start()

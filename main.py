import sys

from PySide6.QtCore import Qt, QThread, Signal, QSettings, QSize, QRect, QTimer
from PySide6.QtGui import QPainter, QPixmap, QIcon, QShortcut, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar,
    QVBoxLayout, QWidget, QStackedWidget, QSizePolicy,
)

from artwork import (
    ROOT, ROLE, WHITE, Banner, Feed, Selector, button, cover, icon, logo,
    quality, rounded, symbol, tile, topic,
)
from panels import Reader, Preview, address, initialize, QWebView
from wandroid_api import WanApi, plain
import home_cache


def caption(text, name):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setObjectName(name)
    return label


class Worker(QThread):
    completed = Signal(int, object, str)

    def __init__(self, token, operation, parent):
        super().__init__(parent)
        self.token = token
        self.operation = operation

    def run(self):
        try:
            self.completed.emit(self.token, self.operation(), "")
        except Exception as exc:
            self.completed.emit(self.token, None, str(exc))


class Window(QMainWindow):
    sections = {
        "首页": "home", "知识体系": "tree", "开源项目": "latest",
        "网站导航": "navigation", "搜索": "search", "我的": "favorites",
    }

    def __init__(self, autoload=True):
        super().__init__()
        self.api = WanApi()
        self.worker = None
        self.token = 0
        self.pending = None
        self.callback = None
        self.mode = "home"
        self.selection = None
        self.page = 0
        self.more = False
        self.signed_in = False
        self.account_busy = False
        self.retry_action = None
        self.directory = {}
        self.setWindowTitle("WanAndroid  ·  玩 Android")
        self.setWindowIcon(QIcon(logo()))
        self.settings = QSettings("WanAndroid", "Python")
        self.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.body = QWidget()
        self.body.setObjectName("stage")
        self.pages.addWidget(self.body)
        layout = QHBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.rail = QWidget()
        self.rail.setObjectName("rail")
        self.rail.setFixedWidth(208)
        layout.addWidget(self.rail)
        side = QVBoxLayout(self.rail)
        side.setContentsMargins(16, 25, 16, 20)
        side.setSpacing(6)
        brand = QHBoxLayout()
        brand.setContentsMargins(7, 0, 0, 0)
        mark = QLabel()
        mark.setPixmap(logo().scaled(74, 74, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        mark.setFixedSize(37, 37)
        mark.setScaledContents(True)
        brand.addWidget(mark)
        brand.addWidget(caption("WanAndroid", "brand"), 1)
        side.addLayout(brand)
        side.addSpacing(21)
        side.addWidget(caption("探索", "caption"))
        side.addSpacing(3)
        self.nav = {}
        self.links = Selector()
        self.links.addItems(["系统浏览器", "应用内打开"])
        self.links.setAccessibleName("原文打开方式")
        self.links.setToolTip("设置文章与推荐的默认打开方式")
        self.links.setCurrentIndex(int(bool(QWebView) and self.settings.value("inside", False, type=bool)))
        self.links.currentIndexChanged.connect(lambda i: self.settings.setValue("inside", bool(i)))
        self.links.setVisible(bool(QWebView))
        self.quick = QWidget()
        topics = QVBoxLayout(self.quick)
        topics.setContentsMargins(0, 18, 0, 0)
        topics.setSpacing(4)
        topics.addWidget(caption("热门主题", "caption"))
        topics.addSpacing(5)
        for text, color in [("Kotlin", "#d765bc"), ("Compose", "#8164ee"),
                            ("Flutter", "#37a6ee"), ("AI", "#f6a23a")]:
            chip = button("    " + text, lambda _, word=text: self.find(word), "topic")
            dot = QPixmap(26, 26)
            dot.fill(Qt.GlobalColor.transparent)
            with QPainter(dot) as painter:
                quality(painter)
                rounded(painter, QRect(3, 3, 20, 20), 10, color)
            chip.setIcon(QIcon(dot))
            chip.setIconSize(QSize(12, 12))
            topics.addWidget(chip)
        glyphs = ("home", "layers", "projects", "discover", "search", "user")
        for (title, section), glyph in zip(self.sections.items(), glyphs):
            if section == "favorites":
                side.addWidget(self.quick)
                side.addStretch()
                side.addWidget(self.links)
            b = button("    " + title, lambda _, key=section: self.switch(key), "nav")
            b.setCheckable(True)
            ico = QIcon(symbol(glyph, "#757c97"))
            ico.addPixmap(symbol(glyph, WHITE), QIcon.Mode.Normal, QIcon.State.On)
            b.setIcon(ico)
            b.setIconSize(QSize(20, 20))
            self.nav[section] = b
            side.addWidget(b)
        self.content = QVBoxLayout()
        layout.addLayout(self.content, 1)
        self.content.setContentsMargins(25, 21, 25, 14)
        self.content.setSpacing(10)
        top = QHBoxLayout()
        top.setContentsMargins(7, 0, 7, 6)
        top.setSpacing(10)
        self.heading = caption("", "title")
        top.addWidget(self.heading)
        top.addStretch()
        self.query = QLineEdit()
        self.query.setClearButtonEnabled(True)
        self.query.setMinimumWidth(130)
        self.query.setMaximumWidth(365)
        self.query.setPlaceholderText("搜索文章、项目或关键词     Ctrl + K")
        self.query.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.query.returnPressed.connect(self.search)
        top.addWidget(self.query, 2)
        self.submit = button("搜索", self.search, "primary")
        top.addWidget(self.submit)
        self.content.addLayout(top)
        self.feature = Banner()
        self.feature.activated.connect(self.open_url)
        self.feature.hide()
        hero = QHBoxLayout()
        hero.setContentsMargins(7, 0, 7, 0)
        hero.addWidget(self.feature)
        self.content.addLayout(hero)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(7, 2, 7, 0)
        toolbar.setSpacing(7)
        self.section = caption("最新文章", "section")
        toolbar.addWidget(self.section)
        self.categories = Selector()
        self.categories.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.categories.setMinimumWidth(146)
        self.categories.setMaximumWidth(375)
        self.categories.currentIndexChanged.connect(self.choose)
        toolbar.addWidget(self.categories, 2)
        toolbar.addStretch(1)
        self.account = button("登录", self.account_action, "primary")
        self.register = button("注册", lambda: self.credentials(True))
        toolbar.addWidget(self.register)
        toolbar.addWidget(self.account)
        self.refresh = button("", self.reload, "mode", "refresh")
        self.grid = button("", lambda: self.change_layout(True), "mode", "grid")
        self.lines = button("", lambda: self.change_layout(False), "mode", "list")
        self.grid.setCheckable(True)
        self.lines.setCheckable(True)
        for control, name in ((self.refresh, "刷新"), (self.grid, "卡片视图"), (self.lines, "列表视图")):
            control.setToolTip(name)
            control.setAccessibleName(name)
            toolbar.addWidget(control)
        self.content.addLayout(toolbar)
        self.list = Feed()
        self.list.itemActivated.connect(lambda item: self.open_url(item.data(ROLE).get("link")))
        self.list.currentItemChanged.connect(self.update_controls)
        self.list.save.connect(self.toggle_favorite)
        self.list.preview.connect(self.show_preview)
        self.change_layout(self.settings.value("grid", True, type=bool))
        self.content.addWidget(self.list, 1)
        self.empty = QWidget()
        center = QVBoxLayout(self.empty)
        center.addStretch()
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center.addWidget(self.empty_icon)
        self.hint = caption("", "section")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        center.addWidget(self.hint)
        self.detail = caption("", "status")
        self.detail.setWordWrap(True)
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        center.addWidget(self.detail)
        self.busy = QProgressBar()
        self.busy.setFixedSize(180, 4)
        self.busy.setRange(0, 0)
        self.busy.setTextVisible(False)
        center.addWidget(self.busy, 0, Qt.AlignmentFlag.AlignCenter)
        self.chips = QHBoxLayout()
        center.addLayout(self.chips)
        center.addStretch()
        self.content.addWidget(self.empty, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(8, 0, 8, 0)
        self.status = caption("", "status")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        foot.addWidget(self.status, 1)
        self.retry = button("重新尝试", self.retry_last, "primary")
        self.next = button("加载更多", lambda: self.load_page(False), "chip")
        foot.addWidget(self.retry)
        foot.addWidget(self.next)
        self.content.addLayout(foot)
        self.preview = Preview(self.body, self.open_url, self.toggle_favorite)
        self.preview.text.anchorClicked.connect(self.related)
        self.reader = None
        self.cache_time = None
        self.shortcuts = []
        for sequence, slot in (("Ctrl+K", self.focus_search), ("Ctrl+D", self.toggle_favorite),
                               ("F5", self.reload), ("Space", self.show_preview)):
            shortcut = QShortcut(sequence, self.list if sequence == "Space" else self.body)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
            self.shortcuts.append(shortcut)
        self.resize(1230, 850)
        self.setMinimumSize(805, 555)
        self.switch("home", autoload)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 985
        self.rail.setFixedWidth(185 if compact else 208)
        self.quick.setVisible(self.height() >= 735)
        self.content.setContentsMargins(10 if compact else 25, 16 if compact else 21,
                                        10 if compact else 25, 12)
        self.feature.setFixedHeight(max(150, min(255, int((self.width()-252) / 4.5), self.height() // 3)))
        self.preview.setGeometry(self.body.rect())

    def change_layout(self, grid):
        self.grid.setChecked(grid)
        self.lines.setChecked(not grid)
        self.list.grid = grid
        self.list.arrange()
        self.settings.setValue("grid", grid)

    def focus_search(self):
        self.preview.hide()
        self.query.setFocus()
        self.query.selectAll()

    def find(self, term):
        self.query.setText(term)
        self.search()

    def related(self, url):
        if url.scheme() == "article" and url.path().isdigit() and int(url.path()) < self.list.count():
            self.list.setCurrentRow(int(url.path()))
            self.show_preview()

    def show_preview(self):
        if self.list.currentItem() and not self.reader:
            self.preview.present(self.list.currentItem(), animate=not self.preview.isVisible())
            self.update_controls()

    def open_url(self, value, inside=None, *, test=False):
        url = address(value)
        if not url or self.reader:
            return
        if inside is None:
            inside = self.links.currentIndex() == 1
        if inside and QWebView:
            self.list.click.stop()
            self.reader = Reader(url, self.close_reader, test=test)
            self.pages.addWidget(self.reader)
            self.pages.setCurrentWidget(self.reader)
        else:
            QDesktopServices.openUrl(url)

    def close_reader(self):
        if self.reader:
            self.pages.setCurrentWidget(self.body)
            self.pages.removeWidget(self.reader)
            self.reader.deleteLater()
            self.reader = None
            (self.preview if self.preview.isVisible() else self.list).setFocus()

    def request(self, operation, callback, *, retry=True):
        self.token += 1
        self.pending = (self.token, operation, callback, retry)
        self.status.setText(f"首页缓存  {self.cache_time}    ·    正在更新…" if self.cache_time else "正在加载…")
        self.retry_action = None
        self.start_pending()
        self.update_controls()

    def start_pending(self):
        if self.worker is not None or self.pending is None:
            return
        token, operation, self.callback, self.can_retry = self.pending
        self.pending = None
        self.worker = Worker(token, operation, self)
        self.worker.completed.connect(self.completed)
        self.worker.finished.connect(self.worker_finished)
        self.worker.start()

    def show_offline_links(self):
        # First launch without a network connection. Keep these separate from the live feed.
        self.section.setText("常用入口")
        entries = [
            ("玩 Android 开放 API", "https://www.wanandroid.com/blog/show/2", "接口文档", 3),
            ("开发者网站导航", "https://www.wanandroid.com/navi", "网站导航", 6),
            ("玩 Android 首页", "https://www.wanandroid.com/index", "官网", 0),
        ]
        rows = [dict(title=t, link=url, chapterName=tag, _art=art)
                for t, url, tag, art in entries]
        self.feature.populate([{"title": "一起来做个 App 吧", "url": entries[0][1]}])
        self.show_rows(rows, True, 0, True)
        self.status.setText("首页连接失败，暂时展示常用链接。联网后可重新加载。")

    def completed(self, token, result, error):
        if token != self.token:
            return
        if error:
            self.status.setText(f"更新失败    ·    当前显示 {self.cache_time} 的首页缓存"
                                if self.cache_time else error)
            if self.mode == "home" and not self.cache_time and self.section.text() == "常用入口":
                self.status.setText("首页连接失败，暂时展示常用链接。联网后可重新加载。")
            elif self.mode == "home" and not self.list.count() and self.can_retry:
                self.show_offline_links()
            operation, callback = self.worker.operation, self.callback
            if self.can_retry:
                self.retry_action = lambda: self.request(operation, callback)
        else:
            self.status.clear()
            self.callback(result)

    def worker_finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.account_busy = False
        self.start_pending()
        self.update_controls()

    def retry_last(self):
        if self.retry_action:
            self.retry_action()

    def switch(self, section, load=True):
        self.token += 1
        self.pending = None
        self.retry_action = None
        self.mode = section
        self.cache_time = None
        self.list.highlight(-1)
        self.selection = None
        self.more = False
        self.list.clear()
        if section != "search":
            self.query.clear()
        self.categories.blockSignals(True)
        self.categories.clear()
        self.categories.blockSignals(False)
        for key, button in self.nav.items():
            button.setChecked(key == section)
        self.categories.setVisible(section in ("tree", "latest", "navigation", "search") or
                                   (section == "favorites" and self.signed_in))
        self.account.setVisible(section == "favorites")
        self.register.setVisible(section == "favorites" and not self.signed_in)
        self.heading.setText(next(title for title, key in self.sections.items() if key == section))
        self.section.setText("最新文章")
        self.section.setVisible(section == "home")
        self.preview.hide()
        self.feature.hide()
        while self.chips.count():
            chip = self.chips.takeAt(0).widget()
            if chip:
                chip.deleteLater()
        if section == "search":
            self.focus_search()
        self.status.clear()
        if load:
            self.reload()
        self.update_controls()

    def reload(self):
        if self.account_busy:
            return
        self.preview.hide()
        if self.mode == "home":
            if not self.list.count() and not self.signed_in:
                cached = home_cache.restore()
                if cached:
                    rows, banners, self.cache_time = cached
                    self.feature.populate(banners)
                    self.show_rows(rows, True, 0, True)
            self.request(self.load_home, self.home_ready)
        elif self.mode in ("tree", "latest", "navigation"):
            self.load_directory()
        elif self.mode == "search":
            if self.selection:
                self.load_page(True)
            else:
                self.request(lambda: self.api.request("hotkey/json"), self.hot_ready)
        elif self.signed_in:
            if not self.categories.count():
                self.set_choices([("我的收藏", "favorites"), ("我的分享", "shares")])
            self.load_page(True)
        else:
            self.status.clear()

    def load_home(self):
        rows, over = self.api.articles("home", 0)
        extras = []
        for path in ("article/top/json", "banner/json"):
            try:
                extras.append(self.api.request(path) or [])
            except RuntimeError:
                extras.append([])
        return [dict(row, _top=True) for row in extras[0]] + rows, over, extras[1]

    def home_ready(self, result):
        rows, over, banners = result
        self.cache_time = None
        self.section.setText("最新文章")
        if rows and not self.signed_in:
            home_cache.save(rows, banners)
        self.feature.populate([entry for entry in banners if address(entry.get("url"))])
        self.show_rows(rows, over, 0, True)

    def set_choices(self, items, selected=None):
        self.categories.blockSignals(True)
        self.categories.clear()
        for title, key in items:
            self.categories.addItem(title, key)
        index = self.categories.findData(selected)
        self.categories.setCurrentIndex(max(index, 0))
        self.categories.blockSignals(False)

    def load_directory(self):
        path = {"tree": "tree/json", "latest": "project/tree/json", "navigation": "navi/json"}[self.mode]
        self.request(lambda: self.api.request(path), self.directory_ready)

    def directory_ready(self, groups):
        groups = groups or []
        if self.mode == "navigation":
            self.directory = {index: group.get("articles", []) for index, group in enumerate(groups)}
            choices = [(plain(group.get("name")), index) for index, group in enumerate(groups)]
        elif self.mode == "tree":
            choices = [
                (f"{plain(group.get('name'))} / {plain(child.get('name'))}", child["id"])
                for group in groups for child in group.get("children", [])
            ]
        else:
            choices = [("最新项目", None)]
            choices.extend((plain(group.get("name")), group["id"]) for group in groups)
        self.set_choices(choices, self.selection)
        if choices:
            self.choose(self.categories.currentIndex())
        else:
            self.show_rows([], True, 0, True)

    def hot_ready(self, rows):
        choices = [("热门搜索", None)]
        choices.extend((plain(row.get("name")), plain(row.get("name"))) for row in rows or [])
        self.set_choices(choices)
        if not self.chips.count():
            self.chips.addStretch()
            for title, term in choices[1:5]:
                chip = button(title[:10], lambda _, q=term: self.find(q), "chip")
                chip.setMaximumWidth(118)
                self.chips.addWidget(chip)
            self.chips.addStretch()

    def choose(self, index):
        if index < 0:
            return
        selected = self.categories.itemData(index)
        if self.mode == "search":
            if selected:
                self.query.setText(selected)
                self.search()
            return
        self.selection = selected
        if self.mode == "navigation":
            self.show_rows(self.directory.get(selected, []), True, 0, True)
        else:
            self.load_page(True)

    def search(self):
        query = self.query.text().strip()
        if query and not self.account_busy:
            if self.mode != "search":
                self.switch("search", False)
                self.categories.hide()
            self.preview.hide()
            self.selection = query
            self.load_page(True)

    def source(self):
        if self.mode == "latest" and self.selection is not None:
            return "project"
        if self.mode == "favorites" and self.selection == "shares":
            return "shares"
        return self.mode

    def load_page(self, reset):
        section, selection = self.source(), self.selection
        page = 0 if reset else self.page + 1
        if reset:
            self.list.clear()
            self.more = False
        self.request(
            lambda: self.api.articles(section, page, selection),
            lambda result: self.show_rows(*result, page, reset),
        )

    def show_rows(self, rows, over, page, reset):
        if reset:
            self.list.clear()
        known = {self.list.item(i).data(Qt.ItemDataRole.UserRole).get("id")
                 for i in range(self.list.count())}
        recent = [self.list.item(i).data(ROLE).get("_art")
                  for i in range(max(0, self.list.count()-2), self.list.count())]
        for row in rows:
            if row.get("id") in known and row.get("id") is not None:
                continue
            known.add(row.get("id"))
            _, art = topic(row)
            art = row.get("_art", art)
            if art in recent and art in (0, 1, 3, 6):
                art = next(i for i in (3, 0, 1, 6) if i not in recent)
            recent = (recent + [art])[-2:]
            row = dict(row, _art=art)
            item = QListWidgetItem(plain(row.get("title")))
            item.setToolTip(item.text())
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.list.addItem(item)
        self.page, self.more = page, not over
        count = self.list.count()
        self.status.setText(f"共 {count} 篇    ·    单击预览，双击打开原文" if count else "")
        self.update_controls()

    def update_controls(self, *_):
        ready = self.worker is None
        item = self.list.currentItem()
        for control in [*self.nav.values(), self.query, self.submit, self.quick, self.categories]:
            control.setEnabled(not self.account_busy)
        self.refresh.setEnabled(ready)
        self.next.setVisible(self.more)
        self.next.setEnabled(ready)
        self.retry.setVisible(self.retry_action is not None)
        self.retry.setEnabled(ready)
        self.account.setEnabled(ready)
        self.register.setEnabled(ready)
        row = item.data(ROLE) if item else {}
        self.list.favorites = self.source() == "favorites"
        self.preview.favorite.setEnabled(ready and bool(row.get("id")))
        self.preview.favorite.setText("取消收藏" if self.list.favorites or row.get("collect") else "收藏")
        populated = bool(self.list.count())
        self.list.setVisible(populated)
        self.empty.setVisible(not populated)
        if populated:
            return
        self.busy.setVisible(not ready)
        if not ready:
            message, detail, art = "正在加载", "", 6
        elif self.retry_action:
            message, detail, art = "加载失败", "请检查网络连接，然后重新尝试", 3
        elif self.mode == "favorites" and not self.signed_in:
            message, detail, art = "登录玩 Android", "登录后可以查看你的收藏和分享", 5
        elif self.mode == "search" and not self.selection:
            message, detail, art = "搜索技术文章", "在上方输入关键词，或试试这些热门搜索", 1
        else:
            message, detail, art = "没有找到内容", "试试其他关键词或分类", 8
        self.hint.setText(message)
        self.detail.setText(detail)
        pix = QPixmap(384, 192)
        pix.fill(Qt.GlobalColor.transparent)
        with QPainter(pix) as painter:
            quality(painter)
            cover(painter, pix.rect(), tile(False, art), 36)
        pix.setDevicePixelRatio(2)
        self.empty_icon.setPixmap(pix)

    def account_action(self):
        if self.signed_in:
            self.request(self.api.logout, lambda _: self.account_ready(False), retry=False)
            self.account_busy = True
            self.update_controls()
        else:
            self.credentials(False)

    def credentials(self, register):
        dialog = QDialog(self)
        dialog.setWindowTitle("注册玩 Android" if register else "登录玩 Android")
        dialog.setMinimumWidth(370)
        form = QFormLayout(dialog)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(14)
        username, password, repeat = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (password, repeat):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("用户名", username)
        form.addRow("密码", password)
        if register:
            form.addRow("确认密码", repeat)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("注册" if register else "登录")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if not dialog.exec():
            return
        user, secret = username.text().strip(), password.text()
        confirm = repeat.text() if register else None
        if not user or not secret or (register and secret != confirm):
            QMessageBox.warning(self, "请检查输入", "请输入用户名和密码，注册时两次密码需一致。")
            return
        self.request(lambda: self.api.authenticate(user, secret, confirm),
                     lambda _: self.account_ready(True), retry=False)
        self.account_busy = True
        self.update_controls()

    def account_ready(self, signed_in):
        self.signed_in = signed_in
        self.account.setText("退出登录" if signed_in else "登录")
        self.switch("favorites")

    def toggle_favorite(self):
        item = self.list.currentItem()
        if item is None or self.worker or self.account_busy:
            return
        if not item.data(ROLE).get("id"):
            self.show_preview()
            return
        if not self.signed_in:
            self.credentials(False)
            return
        row = item.data(ROLE)
        remove = self.mode == "favorites" and self.source() == "favorites"

        def updated(_):
            if remove:
                self.preview.hide()
                self.list.takeItem(self.list.row(item))
            else:
                row["collect"] = not row.get("collect", False)
                item.setData(Qt.ItemDataRole.UserRole, row)
            self.status.setText("收藏状态已更新")

        self.account_busy = True
        self.request(lambda: self.api.collect(row, favorites=remove), updated, retry=False)

    def closeEvent(self, event):
        if self.worker is not None:
            self.pending = None
            self.token += 1
            self.worker.wait()
        if self.reader:
            self.close_reader()
            event.ignore()
            QTimer.singleShot(80, self.close)
            return
        self.api.client.close()
        super().closeEvent(event)


if __name__ == "__main__":
    initialize()
    app = QApplication(sys.argv)
    app.setApplicationName("WanAndroidPython")
    app.setStyle("Fusion")
    offline_check = "--offline-test" in sys.argv
    window = Window(not offline_check)
    window.show()
    if offline_check:
        window.show_offline_links()
        window.list.setCurrentRow(0)
        window.show_preview()

        def probe_reader():
            window.open_url("https://www.wanandroid.com/", True, test=True)
            if not window.reader:
                app.exit(3)
                return
            window.reader.view.titleChanged.connect(probe_result)

        def probe_result(title):
            if title == "Offline test":
                QTimer.singleShot(300, finish_probe)

        def finish_probe():
            window.close_reader()
            QTimer.singleShot(350, app.quit)

        QTimer.singleShot(650, probe_reader)
        QTimer.singleShot(12000, lambda: app.exit(4))
    if "--smoke-test" in sys.argv:
        # Exercise the real packaged DLLs and HTTPS certificates, without signing in.
        def verify():
            if window.reader:
                view = window.reader.view
                if view.title() and not view.isLoading() and not window.reader.message.isVisible():
                    timer.stop()
                    window.close_reader()
                    QTimer.singleShot(300, app.quit)
            elif window.worker is None:
                if window.retry_action or not window.list.count():
                    app.exit(2)
                elif not QWebView:
                    app.exit(3)
                else:
                    window.open_url("https://www.wanandroid.com/index", True)

        timer = QTimer(window)
        timer.timeout.connect(verify)
        timer.start(300)
        def timed_out():
            timer.stop()
            window.close_reader()
            QTimer.singleShot(250, lambda: app.exit(4))

        QTimer.singleShot(55000, timed_out)
    sys.exit(app.exec())

import sys

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from wandroid_api import WanApi, plain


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
        "首页": "home", "知识体系": "tree", "项目": "latest",
        "导航": "navigation", "搜索": "search", "我的": "favorites",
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
        self.setWindowTitle("玩 Android · Python 桌面客户端")
        self.resize(1060, 730)
        self.setMinimumSize(740, 510)
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        brand = QLabel("玩 Android")
        brand.setObjectName("brand")
        layout.addWidget(brand)
        tabs = QHBoxLayout()
        self.nav = {}
        for title, section in self.sections.items():
            button = self.button(title, lambda checked=False, key=section: self.switch(key))
            button.setCheckable(True)
            self.nav[section] = button
            tabs.addWidget(button)
        layout.addLayout(tabs)

        toolbar = QHBoxLayout()
        self.categories = QComboBox()
        self.categories.currentIndexChanged.connect(self.choose)
        toolbar.addWidget(self.categories, 1)
        self.query = QLineEdit()
        self.query.setPlaceholderText("搜索文章、项目或技术关键词")
        self.query.returnPressed.connect(self.search)
        toolbar.addWidget(self.query, 1)
        self.submit = self.button("搜索", self.search)
        toolbar.addWidget(self.submit)
        self.account = self.button("登录", self.account_action)
        self.register = self.button("注册", lambda: self.credentials(True))
        toolbar.addWidget(self.account)
        toolbar.addWidget(self.register)
        layout.addLayout(toolbar)

        self.feature = self.button("", self.open_banner)
        self.feature.hide()
        layout.addWidget(self.feature)
        self.banner_next = self.button("下一条推荐", self.next_banner)
        self.banner_next.hide()
        layout.addWidget(self.banner_next)
        self.banners = []
        self.banner_index = 0

        self.list = QListWidget()
        self.list.setAlternatingRowColors(True)
        self.list.itemActivated.connect(lambda item: self.open_url(item.data(Qt.ItemDataRole.UserRole).get("link")))
        self.list.currentItemChanged.connect(self.update_controls)
        layout.addWidget(self.list, 1)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        footer = QHBoxLayout()
        self.refresh = self.button("刷新", self.reload)
        self.retry = self.button("重试", self.retry_last)
        self.next = self.button("加载更多", lambda: self.load_page(False))
        self.open = self.button("打开原文", self.open_selected)
        self.favorite = self.button("收藏", self.toggle_favorite)
        for button in (self.refresh, self.retry, self.next, self.open, self.favorite):
            footer.addWidget(button)
        layout.addLayout(footer)
        self.setStyleSheet("""
            QMainWindow { background: #111827; }
            QWidget { color: #e5eef8; font-size: 14px; }
            QLabel#brand { font-size: 30px; font-weight: 700; color: #85f0bd; }
            QPushButton, QComboBox, QLineEdit {
                background: #202c42; border: 1px solid #354561;
                border-radius: 7px; padding: 9px 12px;
            }
            QPushButton:hover, QPushButton:checked { background: #28564e; }
            QPushButton:disabled { color: #8793a7; }
            QListWidget { background: #172235; alternate-background-color: #1b2840;
                border: 1px solid #354561; border-radius: 10px; }
            QListWidget::item { padding: 11px; }
            QListWidget::item:selected { background: #28564e; }
            QComboBox QAbstractItemView { background: #202c42; }
            QDialog, QMessageBox { background: #172235; }
        """)
        self.switch("home", autoload)

    @staticmethod
    def button(text, action):
        button = QPushButton(text)
        button.clicked.connect(action)
        return button

    def request(self, operation, callback, *, retry=True):
        self.token += 1
        self.pending = (self.token, operation, callback, retry)
        self.status.setText("正在加载…")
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

    def completed(self, token, result, error):
        if token != self.token:
            return
        if error:
            self.status.setText(error)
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
        self.selection = None
        self.more = False
        self.list.clear()
        self.categories.blockSignals(True)
        self.categories.clear()
        self.categories.blockSignals(False)
        for key, button in self.nav.items():
            button.setChecked(key == section)
        self.categories.setVisible(section in ("tree", "latest", "navigation", "favorites", "search"))
        self.account.setVisible(section == "favorites")
        self.register.setVisible(section == "favorites" and not self.signed_in)
        self.query.setVisible(section == "search")
        self.submit.setVisible(section == "search")
        self.feature.hide()
        self.banner_next.hide()
        self.status.clear()
        if load:
            self.reload()
        self.update_controls()

    def reload(self):
        if self.mode == "home":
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
            self.status.setText("登录玩 Android 账号后查看收藏和分享。")

    def load_home(self):
        rows, over = self.api.articles("home", 0)
        extras = []
        for path in ("article/top/json", "banner/json"):
            try:
                extras.append(self.api.request(path) or [])
            except RuntimeError:
                extras.append([])
        return extras[0] + rows, over, extras[1]

    def home_ready(self, result):
        rows, over, self.banners = result
        self.banner_index = -1
        self.next_banner()
        self.show_rows(rows, over, 0, True)

    def next_banner(self):
        if self.banners:
            self.banner_index = (self.banner_index + 1) % len(self.banners)
            self.feature.setText("推荐 · " + plain(self.banners[self.banner_index].get("title")))
        self.feature.setVisible(bool(self.banners))
        self.banner_next.setVisible(len(self.banners) > 1)

    def open_banner(self):
        if self.banners:
            self.open_url(self.banners[self.banner_index].get("url"))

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
        self.status.setText("输入关键词，或选择热门搜索。")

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
        if query:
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
        for row in rows:
            if row.get("id") in known and row.get("id") is not None:
                continue
            known.add(row.get("id"))
            meta = " · ".join(filter(None, (
                plain(row.get("author") or row.get("shareUser")),
                plain(row.get("chapterName")),
                plain(row.get("niceDate") or row.get("niceShareDate")),
            )))
            item = QListWidgetItem(plain(row.get("title")) + ("\n" + meta if meta else ""))
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.list.addItem(item)
        self.page, self.more = page, not over
        count = self.list.count()
        self.status.setText(f"已加载 {count} 条" if count else "暂无内容")

    def update_controls(self, *_):
        ready = self.worker is None
        item = self.list.currentItem()
        for button in self.nav.values():
            button.setEnabled(not self.account_busy)
        self.open.setEnabled(item is not None)
        self.refresh.setEnabled(ready)
        self.next.setEnabled(ready and self.more)
        self.retry.setVisible(self.retry_action is not None)
        self.retry.setEnabled(ready)
        self.account.setEnabled(ready)
        self.register.setEnabled(ready)
        self.favorite.setEnabled(ready and item is not None and self.signed_in)
        row = item.data(Qt.ItemDataRole.UserRole) if item else {}
        remove = self.mode == "favorites" and self.source() == "favorites"
        self.favorite.setText("取消收藏" if remove or row.get("collect") else "收藏")

    def open_selected(self):
        item = self.list.currentItem()
        if item:
            self.open_url(item.data(Qt.ItemDataRole.UserRole).get("link"))

    @staticmethod
    def open_url(value):
        url = QUrl(value or "")
        if url.isValid() and url.host() and url.scheme() in ("https", "http"):
            QDesktopServices.openUrl(url)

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
        form = QFormLayout(dialog)
        username, password, repeat = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (password, repeat):
            field.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("用户名", username)
        form.addRow("密码", password)
        if register:
            form.addRow("确认密码", repeat)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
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
        if item is None:
            return
        row = item.data(Qt.ItemDataRole.UserRole)
        remove = self.mode == "favorites" and self.source() == "favorites"

        def updated(_):
            if remove:
                self.list.takeItem(self.list.row(item))
            else:
                row["collect"] = not row.get("collect", False)
                item.setData(Qt.ItemDataRole.UserRole, row)
            self.status.setText("收藏状态已更新")

        self.request(lambda: self.api.collect(row, favorites=remove), updated)

    def closeEvent(self, event):
        if self.worker is not None:
            self.pending = None
            self.token += 1
            self.worker.wait()
        self.api.client.close()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())


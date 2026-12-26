from main import *
import home_cache
from PySide6.QtCore import QEventLoop, QStandardPaths, QUrl
from PySide6.QtTest import QTest
from tempfile import TemporaryDirectory
from pathlib import Path

initialize()
app=QApplication([])
app.setStyle("Fusion")
app.setApplicationName("WanAndroidPythonTests")
QStandardPaths.setTestModeEnabled(True)
def wait(ms):
    loop=QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
def idle():
    for i in range(100):
        if not w.worker: break
        wait(30)
    wait(100)

with TemporaryDirectory() as d:
    path=Path(d)/'cache.json'
    home_cache.cache_path=lambda:path
    records=[dict(id=i,title="Flutter "+str(i),link='https://www.wanandroid.com/index',collect=True,token="secret") for i in range(1,21)]
    home_cache.save(records, [dict(title="test",url="https://www.wanandroid.com/index")])
    assert "secret" not in path.read_text() and 'collect' not in path.read_text()
    w=Window(False)
    w.show()
    def error():
        raise RuntimeError("offline")
    w.load_home=error
    w.reload()
    idle()
    assert w.list.count()==20 and w.cache_time and w.retry_action
    w.load_home=lambda:(records,False,[])
    w.refresh.click()
    idle()
    assert w.more and not w.cache_time
    w.api.articles=lambda *args:([dict(records[0],id=101)],True)
    w.next.click()
    idle()
    assert w.list.count()==21
    w.list.scrollToTop()
    wait(200)
    QTest.mouseClick(w.list.viewport(),Qt.MouseButton.LeftButton,pos=w.list.visualItemRect(w.list.item(0)).center())
    wait(550)
    assert w.preview.isVisible()
    w.related(QUrl("article:1"))
    assert w.list.currentRow()==1
    w.signed_in=True
    w.api.collect=lambda *args,**kw:True
    w.preview.favorite.click()
    idle()
    assert not w.list.item(1).data(ROLE)["collect"]
    w.preview.hide()
    w.switch("favorites")
    idle()
    w.list.setCurrentRow(0)
    w.toggle_favorite()
    idle()
    assert w.list.count()==0
    w.close()
    wait(200)
    print("ok: offline cache, refresh, pagination, preview, related, mock favorites",flush=True)

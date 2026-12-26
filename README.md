# WanAndroid · Python 桌面客户端

基于 PySide6 和 httpx。文章、项目、导航和推荐来自[玩 Android 开放 API](https://www.wanandroid.com/blog/show/2)。

## 界面预览

### 首页

![首页推荐轮播与文章卡片](docs/home.png)

### 文章预览

![文章预览、接着读和原文打开方式](docs/preview.png)

## 首页缓存

首次连接失败时会展示官方常用入口。未登录时成功获取的公开首页会保存在本机缓存目录的 `home.json` 中，下次启动时先显示缓存并后台更新。缓存不包含登录凭证、个人收藏状态或搜索记录。

## 在 Windows 上使用

双击 `dist/WanAndroid.exe`。打开文章默认使用系统浏览器。需要在窗口里阅读时，在左侧「我的」上方选择「应用内打开」，或在预览面板里临时选择打开方式。内嵌网页需要 [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/)，网页与客户端各自管理登录状态。客户端登录 Cookie 仅保存在进程内，关闭应用后需要重新登录。

- 首页包含推荐轮播、置顶和最新文章。悬停可暂停轮播，左右箭头切换推荐。
- 在知识体系、开源项目与网站导航中使用分类下拉框筛选。右上角的视图按钮切换卡片和列表，重启后保留上次选择。
- 单击文章预览，双击或按 Enter 打开原文。「接着读」显示当前列表里的后续文章。按 Esc 或点击面板外部关闭预览。
- 点击书签或按 Ctrl+D 收藏当前文章。「我的」提供登录、注册、退出、收藏与分享。
- Ctrl+K 聚焦搜索，F5 刷新当前页面。搜索页也可选择热门关键词。

## 从源码运行和打包

Windows x64，建议使用 Python 3.12。在项目目录执行以下 PowerShell 命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

关闭客户端后，按需构建单文件程序。联网自检会读取首页，并通过内嵌浏览器加载玩 Android 网页。

```powershell
.\.venv\Scripts\python.exe -m pip install "pyinstaller>=6.22,<7"
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm WanAndroid.spec
$test = Start-Process .\dist\WanAndroid.exe -ArgumentList '--smoke-test' -PassThru -Wait
$test.ExitCode
```

自检返回 0 表示通过，2 表示首页未加载，3 表示缺少网页组件，4 表示超时。

## 项目结构

- `main.py` 管理导航、列表、账号和后台任务。网络请求串行执行，切换栏目会忽略旧响应。
- `wandroid_api.py` 封装接口和分页规则。
- `artwork.py` 和 `style.qss` 负责轮播、卡片与主题。插画和主题封面由 imagegen 生成，按文章标题匹配。线框图标沿用 C++ 版，见 [Lucide 许可](assets/LUCIDE-LICENSE.txt)。
- `home_cache.py` 只缓存公开首页。执行 `python test_feed.py` 可使用临时数据验证刷新、翻页、预览及收藏交互。执行 `dist\WanAndroid.exe --offline-test` 可离线验证内嵌网页控件。
- `panels.py` 实现文章预览和应用内阅读。
- `WanAndroid.spec` 与 `cert_hook.py` 打包本地资源、WebView2 插件和 HTTPS 证书。

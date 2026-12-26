# 玩 Android · Python 桌面客户端

基于 PySide6 和 httpx，沿用 Rust 版的六个栏目。内容来自 [玩 Android 开放 API](https://www.wanandroid.com/blog/show/2)。

- 首页展示推荐、置顶与最新文章。
- 知识体系、项目和导航支持分类浏览。
- 搜索支持热门关键词与分页。
- 「我的」支持登录、注册、退出、收藏与个人分享列表。
- 文章在系统浏览器打开。列表支持刷新和失败重试。

## Windows 运行

使用 Python 3.10 或更高版本，在工程目录执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

`main.py` 包含界面和列表状态。`wandroid_api.py` 封装接口和分页规则。HTTP 请求在后台串行执行，切换栏目后旧响应会被忽略。登录 Cookie 保存在进程内，关闭应用后需重新登录。


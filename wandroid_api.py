"""玩 Android API，客户端由一个后台线程独占。"""
from html import unescape
import re

import httpx


def plain(value):
    return unescape(re.sub(r"<[^>]*>", "", str(value or ""))).strip()


class WanApi:
    def __init__(self):
        self.client = httpx.Client(base_url="https://wanandroid.com/", timeout=12)

    def request(self, path, *, form=None, params=None):
        try:
            response = self.client.request(
                "GET" if form is None else "POST", path, data=form, params=params
            )
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RuntimeError(f"请求失败，请检查网络。{exc}") from exc
        if not isinstance(body, dict) or body.get("errorCode") != 0:
            message = body.get("errorMsg") if isinstance(body, dict) else None
            raise RuntimeError(message or "服务返回异常")
        return body.get("data")

    def articles(self, section, page, selection=None):
        offset = page + 1 if section == "project" else page
        paths = {
            "home": f"article/list/{page}/json",
            "tree": f"article/list/{page}/json",
            "latest": f"article/listproject/{page}/json",
            "project": f"project/list/{offset}/json",
            "search": f"article/query/{page}/json",
            "favorites": f"lg/collect/list/{page}/json",
            "shares": f"user/lg/private_articles/{page}/json",
        }
        params = {"page_size": 20}
        if section in ("tree", "project"):
            params["cid"] = selection
        form = {"k": selection} if section == "search" else None
        data = self.request(paths[section], params=params, form=form)
        if section == "shares" and isinstance(data, dict):
            data = data.get("shareArticles", data)
        if not isinstance(data, dict) or not isinstance(data.get("datas"), list):
            raise RuntimeError("文章列表格式异常")
        return data["datas"], bool(data.get("over", True))

    def authenticate(self, username, password, repeat=None):
        form = {"username": username, "password": password}
        endpoint = "user/login"
        if repeat is not None:
            endpoint = "user/register"
            form["repassword"] = repeat
        self.request(endpoint, form=form)

    def logout(self):
        self.request("user/logout/json")
        self.client.cookies.clear()

    def collect(self, article, *, favorites=False):
        article_id = int(article["id"])
        if favorites:
            return self.request(
                f"lg/uncollect/{article_id}/json",
                form={"originId": article.get("originId", -1)},
            )
        action = "uncollect_originId" if article.get("collect") else "collect"
        return self.request(f"lg/{action}/{article_id}/json", form={})


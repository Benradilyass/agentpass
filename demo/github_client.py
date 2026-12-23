import requests

API = "https://api.github.com"


class GitHubError(Exception):
    def __init__(self, status, message):
        super().__init__(f"GitHub {status}: {message}")
        self.status = status


class GitHubClient:
    def __init__(self, token, login=None):
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        self._login = login

    def _req(self, method, path, **kw):
        r = self.s.request(method, API + path, timeout=20, **kw)
        if r.status_code >= 400:
            try:
                msg = r.json().get("message", r.text)
            except Exception:
                msg = r.text
            raise GitHubError(r.status_code, msg)
        return r.json() if r.content else None

    @property
    def login(self):
        if not self._login:
            self._login = self._req("GET", "/user")["login"]
        return self._login

    def list_repos(self):
        data = self._req("GET", "/user/repos", params={"per_page": 100, "affiliation": "owner", "sort": "updated"})
        return [{"name": r["name"], "private": r["private"], "description": r["description"]} for r in data]

    def repo_exists(self, repo):
        try:
            self._req("GET", f"/repos/{self.login}/{repo}")
            return True
        except GitHubError as e:
            if e.status == 404:
                return False
            raise

    def read_issues(self, repo):
        data = self._req("GET", f"/repos/{self.login}/{repo}/issues", params={"state": "open", "per_page": 30})
        return [{"number": i["number"], "title": i["title"], "body": (i.get("body") or "")[:1500]}
                for i in data if "pull_request" not in i]

    def create_issue(self, repo, title, body=""):
        return self._req("POST", f"/repos/{self.login}/{repo}/issues", json={"title": title, "body": body})

    def rename_repo(self, repo, new_name):
        return self._req("PATCH", f"/repos/{self.login}/{repo}", json={"name": new_name})

    def delete_repo(self, repo):
        return self._req("DELETE", f"/repos/{self.login}/{repo}")

    def create_repo(self, name, description=""):
        return self._req("POST", "/user/repos",
                         json={"name": name, "description": description, "private": True, "auto_init": True})
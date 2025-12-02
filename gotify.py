import requests as r

class Gotify:
    @staticmethod
    def get_not_used_impl():
        g = Gotify("", "")
        g._no_gotify = True
        return g

    def __init__(self, url, token):
        while url and url[-1] == "/":
            url = url[:-1]
        self._url = url
        self._session = r.Session()
        self._session.headers.update({
            "X-Gotify-Key": token
        })
        self._no_gotify = False

    def push_message(self, title, message):
        if self._no_gotify:
            return
        data = {
            "title": title,
            "message": message
        }
        action = self._session.post(f"{self._url}/message", json=data)
        action.raise_for_status()

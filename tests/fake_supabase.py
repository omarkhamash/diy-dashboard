"""A stand-in for Supabase that follows the same rules: a user reaches only their own row."""
import json

import requests


class FakeSupabase:
    def __init__(self):
        self.passwords, self.rows, self.down, self.ended = {}, {}, False, set()

    def answer(self, status, data=None):
        reply = requests.Response()
        reply.status_code = status
        reply._content = b"" if data is None else json.dumps(data).encode()
        return reply

    def session(self, email):
        return self.answer(200, {
            "access_token": f"token-{email}", "refresh_token": f"refresh-{email}", "expires_in": 3600,
            "user": {"id": f"id-{email}", "email": email},
        })

    def request(self, method, url, headers=None, json=None, timeout=None):
        if self.down:
            raise requests.ConnectionError()
        assert headers["apikey"] == "public-key"
        if "/auth/v1/signup" in url:
            if json["email"] in self.passwords:
                return self.answer(422, {"error_code": "user_already_exists"})
            self.passwords[json["email"]] = json["password"]
            return self.session(json["email"])
        if "grant_type=password" in url:
            if self.passwords.get(json["email"]) != json["password"]:
                return self.answer(400, {"error_code": "invalid_credentials"})
            return self.session(json["email"])
        if "grant_type=refresh_token" in url:
            return self.session(json["refresh_token"].removeprefix("refresh-"))
        me = headers["Authorization"].removeprefix("Bearer token-")
        if "/logout" in url:
            self.ended.add(me)
            return self.answer(204)
        if "/auth/v1/user" in url:
            if me not in self.passwords or me in self.ended:
                return self.answer(403, {"error_code": "bad_jwt"})
            return self.answer(200, {"id": f"id-{me}", "email": me})
        if method == "GET":
            return self.answer(200, [self.rows[me]] if me in self.rows else [])
        assert json["user_id"] == f"id-{me}"
        self.rows[me] = {"done": json["done"], "projects": json["projects"]}
        return self.answer(201)

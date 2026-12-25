"""Users and their saved projects. Supabase checks the passwords and keeps the data."""
import time

import requests
from pydantic import ValidationError

from ai import Project

MESSAGES = {
    "invalid_credentials": "Wrong email or password.",
    "email_not_confirmed": "Confirm your email first. Look for a message in your inbox.",
    "user_already_exists": "There is already a user with that email. Log in instead.",
    "email_exists": "There is already a user with that email. Log in instead.",
    "weak_password": "Choose a stronger password.",
    "email_address_invalid": "That email address does not work.",
    "validation_failed": "Check the email address and password.",
    "signup_disabled": "New users are not allowed right now.",
    "over_request_rate_limit": "Too many tries. Wait a few minutes.",
    "over_email_send_rate_limit": "Too many new users right now. Try again in an hour.",
}


class AccountError(Exception):
    """Something went wrong. The text can be shown to the visitor."""

    def __init__(self, text, refused=False):
        super().__init__(text)
        self.refused = refused  # True when Supabase said no, False when it could not be reached.


class Accounts:
    def __init__(self, url, key):
        self.url = url.strip().rstrip("/")
        self.key = key.strip()

    def call(self, method, path, token=None, **options):
        headers = {"apikey": self.key, **options.pop("headers", {})}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            answer = requests.request(method, self.url + path, headers=headers, timeout=15, **options)
        except requests.RequestException as error:
            raise AccountError("Could not reach the user database. Try again in a moment.") from error
        try:
            data = answer.json() if answer.content else None
        except ValueError:
            data = None
        if not answer.ok:
            code = data.get("error_code") or data.get("code") if isinstance(data, dict) else ""
            raise AccountError(
                MESSAGES.get(code, "The user database could not do that. Try again in a moment."),
                refused=answer.status_code in (400, 401, 403),
            )
        return data

    def sign_up(self, email, password):
        """Makes a user. Returns a session, or None if the email must be confirmed first."""
        data = self.call("POST", "/auth/v1/signup", json={"email": email, "password": password})
        return self.session(data) if data and data.get("access_token") else None

    def log_in(self, email, password):
        login = {"email": email, "password": password}
        return self.session(self.call("POST", "/auth/v1/token?grant_type=password", json=login))

    def resume(self, proof):
        """Logs in again with the proof saved in the browser. Supabase says who the user is."""
        session = dict(proof)
        user = self.call("GET", "/auth/v1/user", token=self.token(session))
        return {**session, "id": user["id"], "email": user["email"]}

    def log_out(self, session):
        try:
            self.call("POST", "/auth/v1/logout?scope=local", token=session["token"])
        except AccountError:
            pass  # The session ends by itself.

    @staticmethod
    def session(data):
        return {
            "id": data["user"]["id"],
            "email": data["user"]["email"],
            "token": data["access_token"],
            "refresh": data["refresh_token"],
            "ends": time.time() + data["expires_in"],
        }

    def token(self, session):
        """The proof that the user is logged in. It lasts an hour, so it is renewed when needed."""
        if time.time() > session["ends"] - 60:
            try:
                data = self.call(
                    "POST", "/auth/v1/token?grant_type=refresh_token", json={"refresh_token": session["refresh"]}
                )
            except AccountError as error:
                raise AccountError("You have been logged out. Log out and in again to save.", error.refused) from error
            session.update(self.session(data))
        return session["token"]

    def load(self, session):
        """Returns (ticks, projects), or None for a user who has not saved anything yet."""
        rows = self.call("GET", "/rest/v1/dashboards?select=done,projects", token=self.token(session))
        if not rows:
            return None
        projects = {}
        for project_id, data in rows[0]["projects"]:
            try:
                projects[project_id] = Project.model_validate({"parts": [], "pictures": [], **data})
            except ValidationError:
                continue
        return list(rows[0]["done"]), projects

    def save(self, session, done, projects):
        row = {
            "user_id": session["id"],
            "done": done,
            "projects": [[project_id, project.model_dump()] for project_id, project in projects.items()],
        }
        self.call(
            "POST", "/rest/v1/dashboards?on_conflict=user_id", token=self.token(session), json=row,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )

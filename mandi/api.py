"""data.gov.in API client: paging, retries with backoff, and key redaction."""

import os
import sys
import time
from typing import Iterator

import requests
from dotenv import load_dotenv

from . import config

RETRY_STATUSES = {429, 500, 502, 503, 504}


class ApiError(RuntimeError):
    pass


def get_api_key() -> str:
    load_dotenv(config.ROOT / ".env")
    key = os.getenv(config.API_KEY_ENV, "").strip()
    if not key:
        sys.exit(f"No API key. Put {config.API_KEY_ENV}=... in .env (see .env.example).")
    return key


def redact(text: str, secret: str) -> str:
    """requests puts the full URL (with api-key) in error messages: hide it."""
    return text.replace(secret, "<KEY>") if secret else text


class DataGovClient:
    def __init__(self, api_key: str, session: requests.Session | None = None,
                 max_attempts: int = config.MAX_ATTEMPTS, backoff: float = 5.0,
                 pause: float = config.PAUSE_BETWEEN_CALLS):
        self.key = api_key
        self.session = session or requests.Session()
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.pause = pause

    def _get(self, params: dict) -> dict:
        full = {"api-key": self.key, "format": "json", **params}
        problem = ""
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = self.session.get(config.API_URL, params=full, timeout=config.TIMEOUT,
                                        headers={"User-Agent": config.USER_AGENT})
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code not in RETRY_STATUSES:
                    raise ApiError(f"HTTP {resp.status_code}: "
                                   f"{redact(resp.text[:300], self.key)}")
                problem = f"HTTP {resp.status_code}"
            except (requests.Timeout, requests.ConnectionError) as e:
                problem = f"{type(e).__name__}: {redact(str(e), self.key)[:150]}"
            if attempt < self.max_attempts:
                wait = self.backoff * 2 ** (attempt - 1)
                print(f"    attempt {attempt} failed ({problem}); retry in {wait:.0f}s")
                time.sleep(wait)
        raise ApiError(f"still failing after {self.max_attempts} attempts ({problem})")

    def iter_records(self, filters: dict[str, str]) -> Iterator[dict]:
        """Yield every record matching the filters, following offset pagination."""
        offset = 0
        params = {f"filters[{k}]": v for k, v in filters.items()}
        while True:
            body = self._get({**params, "limit": config.PAGE_SIZE, "offset": offset})
            page = body.get("records", []) or []
            yield from page
            if len(page) < config.PAGE_SIZE:
                return
            offset += config.PAGE_SIZE
            time.sleep(self.pause)

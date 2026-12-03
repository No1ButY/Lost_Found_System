"""Shared HTTP client for isolated application checks."""
from __future__ import annotations

import http.cookiejar
import json
import urllib.error
import urllib.request


class Client:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                  urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = self.call('/api/session')['csrf']

    def call(self, path, body=None, method=None, expected=200, csrf=True):
        headers = {'Content-Type': 'application/json'}
        if hasattr(self, 'csrf') and csrf:
            headers['X-CSRF-Token'] = self.csrf
        req = urllib.request.Request(self.base + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(), headers=headers)
        try:
            with self.opener.open(req, timeout=20) as response:
                status, data = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, data = error.code, json.load(error)
        assert status == expected, (path, status, expected, data.get('error'))
        if isinstance(data, dict) and 'csrf' in data:
            self.csrf = data['csrf']
        return data

    def login(self, username, password, expected=200):
        return self.call('/api/login', {'username': username, 'password': password}, expected=expected)


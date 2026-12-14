"""Brute-force protection for the login form.

Failures are counted per (username, IP) in Django's cache. After
LOGIN_MAX_ATTEMPTS failures the pair is locked for LOGIN_LOCKOUT_SECONDS.
The default LocMemCache is per-process; use Redis/Memcached when running
several workers.
"""
import hashlib

from django.conf import settings
from django.core.cache import cache


def _key(username, ip):
    raw = f"{(username or '').strip().lower()}|{ip or ''}"
    return "login-fail:" + hashlib.sha256(raw.encode()).hexdigest()


def is_locked(username, ip):
    return (cache.get(_key(username, ip)) or 0) >= settings.LOGIN_MAX_ATTEMPTS


def register_failure(username, ip):
    key = _key(username, ip)
    cache.add(key, 0, timeout=settings.LOGIN_LOCKOUT_SECONDS)
    try:
        return cache.incr(key)
    except ValueError:  # key expired between add() and incr()
        cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)
        return 1


def reset(username, ip):
    cache.delete(_key(username, ip))

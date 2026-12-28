# -*- coding: utf-8 -*-
"""Parametri e date. Derivato da phate89lib.staticutils (GPL-2.0-only, (c) phate89)."""
import sys
import time
from datetime import datetime
from urllib.parse import urlencode, parse_qsl


def getParams():
    if len(sys.argv) < 3 or not sys.argv[2]:
        return {}
    return dict(parse_qsl(sys.argv[2][1:]))


def parameters(p):
    return sys.argv[0] + '?' + urlencode(p)


def get_timestamp(dt=None):
    """Timestamp in millisecondi (ora locale)."""
    if dt is None:
        dt = datetime.now()
    return int(time.mktime(dt.timetuple())) * 1000


def get_timestamp_midnight(dt=None):
    if dt is None:
        dt = datetime.now()
    return get_timestamp(dt.replace(hour=0, minute=0, second=0, microsecond=0))


def get_date_from_timestamp(dt):
    return datetime.fromtimestamp(dt / 1e3)

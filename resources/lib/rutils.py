# -*- coding: utf-8 -*-
"""Sessione HTTP. Derivato da phate89lib.rutils (GPL-2.0-only, (c) phate89)."""
import os
from json.decoder import JSONDecodeError

import requests  # pylint: disable=import-error


class RUtils(object):
    SESSION = requests.Session()
    USERAGENT = 'phate89 utility module'
    DEFPARAMS = {}
    LOGLEVEL = 5

    def __init__(self):
        self.setUserAgent(self.USERAGENT)

    def setUserAgent(self, useragent):
        self.setHeader('user-agent', useragent)

    def setHeader(self, voice, value):
        self.SESSION.headers.update({voice: value})

    def log(self, msg, level=2):
        if level <= self.LOGLEVEL:
            print(u"#### {name}: {text} ####".format(name=os.path.basename(__file__), text=msg))

    def createRequest(self, url, params=None, post=None, stream=False, addDefault=True, **kwargs):
        if params is None:
            params = {}
        if addDefault:
            params.update(self.DEFPARAMS)
        if post is not None:
            r = self.SESSION.post(url, params=params, data=post, stream=stream, **kwargs)
        else:
            r = self.SESSION.get(url, params=params, stream=stream, **kwargs)
        self.log("Opening url %s" % r.url, 2)
        if r.ok:
            return r
        if r.status_code < 500:
            self.log("Error opening url. Client error " + str(r.status_code))
        else:
            self.log("Error opening url. Server error " + str(r.status_code))
        return False

    def newSession(self):
        self.SESSION = requests.Session()
        self.setUserAgent(self.USERAGENT)

    def getJson(self, url, params=None, post=None, **kwargs):
        r = self.createRequest(url, params, post, **kwargs)
        if r:
            try:
                return r.json()
            except (requests.HTTPError, JSONDecodeError, ValueError):
                self.log("Error serializing json")
        return None

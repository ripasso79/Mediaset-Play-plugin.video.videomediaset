# -*- coding: utf-8 -*-
"""Funzioni di supporto per Kodi.

Derivato da phate89lib.kodiutils (script.module.phate89, GPL-2.0-only, (c) phate89),
integrato nel plugin dalla 2.3.2 e aggiornato per Kodi 20+ (InfoTagVideo):
Kodi 22 non accetta piu' ListItem.setInfo() con dati vuoti.
"""
import sys
from urllib.parse import urlencode

import xbmc  # pylint: disable=import-error
import xbmcaddon  # pylint: disable=import-error
import xbmcgui  # pylint: disable=import-error
import xbmcplugin  # pylint: disable=import-error

from resources.lib import staticutils

ADDON = xbmcaddon.Addon()
ID = ADDON.getAddonInfo('id')
NAME = ADDON.getAddonInfo('name')
VERSION = ADDON.getAddonInfo('version')
LANGUAGE = ADDON.getLocalizedString
KODILANGUAGE = xbmc.getLocalizedString

try:
    HANDLE = int(sys.argv[1])
except (IndexError, ValueError):
    HANDLE = -1


def log(msg, level=2):
    message = u'%s: %s' % (ID, msg)
    if level > 1:
        xbmc.log(msg=message, level=xbmc.LOGDEBUG)
    else:
        xbmc.log(msg=message, level=xbmc.LOGINFO)
        if level == 0:
            xbmcgui.Dialog().notification(ID, msg)


def getSetting(setting):
    return ADDON.getSetting(setting).strip()


def getSettingAsBool(setting):
    return getSetting(setting).lower() == "true"


def getKeyboardText(heading, default='', hidden=False):
    kb = xbmc.Keyboard(default, heading)
    kb.setHiddenInput(hidden)
    kb.doModal()
    if kb.isConfirmed():
        return kb.getText()
    return False


def showOkDialog(heading, line):
    xbmcgui.Dialog().ok(heading, line)


def _intero(valore):
    try:
        return int(float(valore))
    except (TypeError, ValueError):
        return None


def _lista(valore):
    if not valore:
        return []
    if isinstance(valore, (list, tuple)):
        return [str(v) for v in valore if v]
    return [str(valore)]


def _testo(tag, metodo, valore):
    if valore:
        getattr(tag, metodo)(str(valore))


def _numero(tag, metodo, valore):
    n = _intero(valore)
    if n is not None:
        getattr(tag, metodo)(n)


_TIPI_VALIDI = ('video', 'movie', 'tvshow', 'season', 'episode', 'musicvideo')


def impostaInfoVideo(item, info):
    """Applica le informazioni video alla voce (InfoTagVideo da Kodi 20, setInfo su Kodi 19)."""
    if not info:
        return
    try:
        tag = item.getVideoInfoTag()
    except AttributeError:  # Kodi 19
        item.setInfo('video', info)
        return
    gestori = {
        'title': lambda v: _testo(tag, 'setTitle', v),
        'plot': lambda v: _testo(tag, 'setPlot', v),
        'plotoutline': lambda v: _testo(tag, 'setPlotOutline', v),
        'tvshowtitle': lambda v: _testo(tag, 'setTvShowTitle', v),
        'duration': lambda v: _numero(tag, 'setDuration', v),
        'year': lambda v: _numero(tag, 'setYear', v),
        'season': lambda v: _numero(tag, 'setSeason', v),
        'episode': lambda v: _numero(tag, 'setEpisode', v),
        'genre': lambda v: tag.setGenres(_lista(v)),
        'director': lambda v: tag.setDirectors(_lista(v)),
        'cast': lambda v: tag.setCast([xbmc.Actor(n) for n in _lista(v)]),
        'mediatype': lambda v: tag.setMediaType(v if v in _TIPI_VALIDI else 'video'),
    }
    for chiave, valore in info.items():
        gestore = gestori.get(chiave)
        if gestore is None:
            continue
        try:
            gestore(valore)
        except Exception as e:  # pylint: disable=broad-except
            log('Info video "{}" non impostata: {}'.format(chiave, e), 4)


def createListItem(label="", label2=None, thumb=None, fanart=None, poster=None, arts=None,
                   videoInfo=None, properties=None, isFolder=True, path=None, subs=None):
    arts = dict(arts or {})
    properties = dict(properties or {})
    item = xbmcgui.ListItem(label, label2 or '', path or '')
    if thumb:
        arts['thumb'] = thumb
    if fanart:
        arts['fanart'] = fanart
    if poster:
        arts['poster'] = poster
    if arts:
        item.setArt(arts)
    impostaInfoVideo(item, videoInfo)
    if subs is not None:
        item.setSubtitles(subs)
    if not isFolder:
        properties['IsPlayable'] = 'true'
    for key, value in properties.items():
        item.setProperty(key, value)
    return item


def addListItem(label="", params=None, label2=None, thumb=None, fanart=None, poster=None, arts=None,
                videoInfo=None, properties=None, isFolder=True, path=None, subs=None):
    url = staticutils.parameters(params) if isinstance(params, dict) else params
    item = createListItem(label=label, label2=label2, thumb=thumb, fanart=fanart, poster=poster,
                          arts=arts, videoInfo=videoInfo, properties=properties,
                          isFolder=isFolder, path=path, subs=subs)
    return xbmcplugin.addDirectoryItem(handle=HANDLE, url=url, listitem=item, isFolder=isFolder)


def setResolvedUrl(url="", solved=True, subs=None, headers=None, ins=None, insdata=None, item=None,
                   exit=True):
    headerUrl = urlencode(headers) if headers else ""
    item = xbmcgui.ListItem(path=url + "|" + headerUrl) if item is None else item
    if subs is not None:
        item.setSubtitles(subs)
    if ins:
        item.setProperty('inputstream', ins)
        if insdata:
            for key, value in insdata.items():
                item.setProperty(ins + '.' + key, value)
    xbmcplugin.setResolvedUrl(HANDLE, solved, item)
    if exit:
        sys.exit()


def setContent(ctype='videos'):
    xbmcplugin.setContent(HANDLE, ctype)


def endScript(message=None, loglevel=2, closedir=True):
    if message:
        log(message, loglevel)
    if closedir:
        xbmcplugin.endOfDirectory(handle=HANDLE, succeeded=True)
    sys.exit()


def getFormattedDate(dt):
    fmt = xbmc.getRegion('datelong')
    fmt = fmt.replace("%A", KODILANGUAGE(dt.weekday() + 11))
    fmt = fmt.replace("%B", KODILANGUAGE(dt.month + 20))
    return dt.strftime(fmt)


log("Starting module '%s' version '%s' with command '%s'" % (
    NAME, VERSION, sys.argv[2] if len(sys.argv) > 2 else ''), 1)

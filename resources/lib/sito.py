# -*- coding: utf-8 -*-
"""Lettura del catalogo dal sito Mediaset Infinity (menu e blocchi delle pagine)."""
import json
import re

SITO = 'https://mediasetinfinity.mediaset.it'
_RE_PUSH = re.compile(r'self\.__next_f\.push\(\[1,\s*"((?:[^"\\]|\\.)*)"\]\)', re.S)
# /noleggio: film a pagamento; /magazine: articoli di testo, nessun video da riprodurre
_ESCLUSE = ('/noleggio', '/magazine')


def testo_pagina(html):
    """Ricava il contenuto dati (React Server Components) da una pagina HTML del sito."""
    if not html:
        return ''
    if 'self.__next_f.push' not in html:
        return html
    parti = []
    for m in _RE_PUSH.finditer(html):
        try:
            parti.append(json.loads('"' + m.group(1) + '"'))
        except ValueError:
            continue
    return ''.join(parti)


def _decodifica_da(testo, pos):
    try:
        return json.JSONDecoder().raw_decode(testo, pos)[0]
    except ValueError:
        return None


def _voci(nav):
    """Tutti i gruppi di voci (liste di NavItem) contenuti in un menu."""
    gruppi = []

    def visita(nodo):
        if isinstance(nodo, dict):
            items = nodo.get('items')
            if isinstance(items, list) and items and all(isinstance(i, dict) for i in items):
                if any(i.get('__typename') == 'NavItem' for i in items):
                    gruppi.append(items)
            for v in nodo.values():
                visita(v)
        elif isinstance(nodo, list):
            for v in nodo:
                visita(v)
    visita(nav)
    return gruppi


def _percorso(url):
    url = url or ''
    for pref in ('https://mediasetinfinity.mediaset.it', 'https://www.mediasetplay.mediaset.it'):
        if url.startswith(pref):
            return url[len(pref):]
    return None


def catalogo(testo):
    """Voci del menu Catalogo: lista di dict title, id, tipo, url (percorso sul sito)."""
    pos = testo.find('"defaultDesktopTopMenu":')
    if pos < 0:
        return []
    menu = _decodifica_da(testo, pos + len('"defaultDesktopTopMenu":'))
    if menu is None:
        return []
    for gruppo in _voci(menu):
        percorsi = [_percorso((i.get('link') or {}).get('value')) for i in gruppo]
        if '/programmitv' not in percorsi:
            continue
        res = []
        for item, perc in zip(gruppo, percorsi):
            link = item.get('link') or {}
            if (not perc or perc in _ESCLUSE or
                    link.get('referenceType') not in ('browsepage', 'listingpage')):
                continue
            res.append({'title': item.get('title') or '', 'id': link.get('referenceId'),
                        'tipo': link.get('referenceType'), 'url': perc})
        return res
    return []


_RE_BLOCCO = re.compile(r'\{"title":"(?:[^"\\]|\\.)*","link":\{')
_RE_RESOLVER = re.compile(r'"resolverParams":(\[[^\]]*\]),"resolverType":"recommended"')


def blocchi(testo):
    """Blocchi di una pagina in ordine: ('lista', titolo, id, uxReference o None,
    percorso della pagina 'Vedi tutti') e ('ux', uxReference, None, None, None) per i
    blocchi caricati dal motore di raccomandazione."""
    trovati = []
    visti = set()
    for m in _RE_BLOCCO.finditer(testo):
        d = _decodifica_da(testo, m.start())
        if not isinstance(d, dict):
            continue
        link = d.get('link') or {}
        if link.get('referenceType') != 'listingpage' or not link.get('referenceId'):
            continue
        chiave = ('lista', link['referenceId'])
        if chiave in visti:
            continue
        visti.add(chiave)
        trovati.append((m.start(), 'lista', d.get('title') or '', link['referenceId'],
                        _percorso(link.get('value'))))
    for m in _RE_RESOLVER.finditer(testo):
        try:
            par = dict((p.get('key'), p.get('value')) for p in json.loads(m.group(1)))
        except ValueError:
            continue
        ux = par.get('uxReference')
        if not ux or ('ux', ux) in visti:
            continue
        visti.add(('ux', ux))
        trovati.append((m.start(), 'ux', ux, None, None))
    trovati.sort()
    # ('lista', titolo, id, uxReference, percorso 'Vedi tutti')
    res = [[t[1], t[2], t[3], None, t[4]] for t in trovati]
    # Il sito carica i blocchi dal motore di raccomandazione (aresMetadata): l'ordine non
    # e' affidabile, quindi abbino solo per nome (es. "Soap del momento" -> soapDelMomento).
    uxs = ux_pagina(testo)
    usati = set()
    for b in res:
        if b[0] != 'lista':
            continue
        nome = normalizza(b[1])
        for ux in uxs:
            if ux not in usati and nome and len(nome) > 3 and nome in normalizza(ux):
                b[3] = ux
                usati.add(ux)
                break
    return [tuple(b) for b in res]


_RE_ARES = re.compile(r'ares-builder-block/ares\?[^"\']*?uxReference=([A-Za-z0-9_\-]+)')


def normalizza(testo):
    """Minuscolo, senza accenti ne' spazi/punteggiatura."""
    import unicodedata
    testo = unicodedata.normalize('NFKD', testo or '')
    return ''.join(c for c in testo.lower() if c.isalnum() and ord(c) < 128)


def ux_pagina(testo):
    """uxReference dei blocchi caricati dal server, nell'ordine della pagina."""
    res = []
    for m in _RE_ARES.finditer(testo or ''):
        if m.group(1) not in res:
            res.append(m.group(1))
    return res


_RE_ITEM = re.compile(r'\{"__typename":"(\w+Item)"')
_IMG = 'https://img-prod-api2.mediasetplay.mediaset.it/api/images/{}/v5/ita/{}/{}/{}/{}'
_FORMATI = (('poster', 'image_vertical', 280, 420), ('fanart', 'image_keyframe_poster', 1280, 720),
            ('thumb', 'image_horizontal_cover', 640, 360))


def _immagini(item):
    trovate = {}
    imgs = item.get('cardImages')
    for img in imgs if isinstance(imgs, list) else []:
        if isinstance(img, dict) and img.get('id'):
            trovate[img.get('type')] = img
    arts = {}
    for chiave, tipo, w, h in _FORMATI:
        img = trovate.get(tipo)
        if img:
            arts[chiave] = _IMG.format(img.get('engine') or 'mp', img['id'],
                                       img.get('sourceType') or tipo, w, h)
    if 'thumb' not in arts and arts:
        arts['thumb'] = arts.get('fanart') or arts.get('poster')
    return arts


def contenuti(testo):
    """Contenuti mostrati direttamente in una pagina del sito (serie e video), in ordine."""
    res = []
    visti = set()
    for m in _RE_ITEM.finditer(testo or ''):
        d = _decodifica_da(testo, m.start())
        if not isinstance(d, dict):
            continue
        link = d.get('cardLink')
        if not isinstance(link, dict):
            link = {}
        rif = str(link.get('referenceId') or '')
        tipo_link = link.get('referenceType')
        titolo = d.get('cardTitle') if isinstance(d.get('cardTitle'), str) else ''
        if tipo_link == 'series' or d.get('__typename') in ('SeriesItem', 'SeasonItem'):
            serie = d.get('seriesGuid') or rif.split('|')[0] or d.get('guid')
            if not serie or not str(serie).startswith('SE'):
                continue
            voce = {'tipo': 'serie', 'guid': serie}
        elif d.get('guid') and tipo_link in ('video', 'movie', 'program', None):
            voce = {'tipo': 'video', 'guid': d['guid']}
        else:
            continue
        chiave = (voce['tipo'], voce['guid'])
        if chiave in visti:
            continue
        visti.add(chiave)
        def testo_di(k):
            v = d.get(k)
            return v if isinstance(v, str) and not v.startswith('$') else ''
        voce.update({'titolo': titolo.strip(), 'testo': testo_di('cardText'),
                     'sopra': testo_di('cardEyelet'),
                     'info': testo_di('cardEditorialMetadata'),
                     'arts': _immagini(d)})
        res.append(voce)
    return res

# -*- coding: utf-8 -*-
import os
import re
import time
from datetime import timedelta
from resources.lib.mediaset import Mediaset
from resources.mediaset_datahelper import _gather_info, _gather_art, _gather_media_type
from phate89lib import kodiutils, staticutils  # pylint: disable=import-error


def _info(msg):
    # visibile nel kodi.log anche senza la registrazione debug (mai token o sessioni)
    try:
        import xbmc  # pylint: disable=import-error
        xbmc.log('plugin.video.videomediaset: ' + msg, xbmc.LOGINFO)
    except Exception:  # pylint: disable=broad-except
        pass


TV_SESSION_FILE = 'special://profile/addon_data/plugin.video.videomediaset/tv_session.json'


def _carica_sessione_tv():
    try:
        import json
        import xbmcvfs  # pylint: disable=import-error
        if not xbmcvfs.exists(TV_SESSION_FILE):
            return None
        f = xbmcvfs.File(TV_SESSION_FILE)
        try:
            testo = f.read()
        finally:
            f.close()
        if isinstance(testo, bytes):
            testo = testo.decode('utf-8', 'ignore')
        dati = json.loads(testo or '{}')
        return dati if dati.get('caToken') and dati.get('account') else None
    except Exception as exc:  # pylint: disable=broad-except
        _info('lettura sessione TV non riuscita: {}'.format(type(exc).__name__))
        return None


def _salva_sessione_tv(dati):
    try:
        import json
        import xbmcvfs  # pylint: disable=import-error
        cartella = TV_SESSION_FILE.rsplit('/', 1)[0] + '/'
        if not xbmcvfs.exists(cartella):
            xbmcvfs.mkdirs(cartella)
        f = xbmcvfs.File(TV_SESSION_FILE, 'w')
        try:
            f.write(json.dumps(dati))
        finally:
            f.close()
        return True
    except Exception as exc:  # pylint: disable=broad-except
        _info('salvataggio sessione TV non riuscito: {}'.format(type(exc).__name__))
        return False


def _cancella_sessione_tv():
    try:
        import xbmcvfs  # pylint: disable=import-error
        if xbmcvfs.exists(TV_SESSION_FILE):
            xbmcvfs.delete(TV_SESSION_FILE)
    except Exception:  # pylint: disable=broad-except
        pass


CACHE_SITO_FILE = 'special://profile/addon_data/plugin.video.videomediaset/catalogo_cache.json'
_DURATA_CACHE = 12 * 3600
_SEZIONI_NOTE = {'/programmitv': 'programmi', '/fiction': 'fiction', '/cinema': 'film',
                 '/kids': 'kids', '/documentari': 'documentari'}
# Sezioni che si leggono prima dalla pagina del sito: i vecchi generi (codici CW...)
# non restituiscono piu' contenuti. Il vecchio menu resta solo come riserva.
_SEZIONI_DAL_SITO = ('programmi', 'fiction', 'film', 'kids', 'documentari')
_CATALOGO_RISERVA = [
    {'title': 'Programmi TV', 'id': '5acfc8011de1c4000b6ec953', 'tipo': 'browsepage',
     'url': '/programmitv'},
    {'title': 'Fiction e Serie TV', 'id': '5acfcb3c23eec6000d64a6a4', 'tipo': 'browsepage',
     'url': '/fiction'},
    {'title': 'Cinema', 'id': '60939f971de1c400174817cb', 'tipo': 'browsepage',
     'url': '/cinema'},
    {'title': 'News e Sport', 'id': '63a2df1323eec60018527697', 'tipo': 'browsepage',
     'url': '/news-e-sport'},
    {'title': 'Documentari', 'id': '5bfd17c423eec6001aec49f9', 'tipo': 'browsepage',
     'url': '/documentari'},
    {'title': 'Kids', 'id': '5acfcb8323eec6000d64a6b3', 'tipo': 'browsepage',
     'url': '/kids'},
    {'title': 'Microdrama', 'id': '4izdeC98AyiZFh8foE70EF', 'tipo': 'listingpage',
     'url': '/microdrama'},
    {'title': 'ESG - Ambiente e Società', 'id': '645b6059a6f54700198f324c',
     'tipo': 'browsepage', 'url': '/esg-ambiente-e-societa'},
    {'title': 'Italia da Scoprire', 'id': '6523b7fe23eec6001726f6e1', 'tipo': 'browsepage',
     'url': '/italia-da-scoprire'},
]


def _leggi_cache_sito():
    try:
        import json
        import xbmcvfs  # pylint: disable=import-error
        if not xbmcvfs.exists(CACHE_SITO_FILE):
            return {}
        f = xbmcvfs.File(CACHE_SITO_FILE)
        try:
            testo = f.read()
        finally:
            f.close()
        if isinstance(testo, bytes):
            testo = testo.decode('utf-8', 'ignore')
        dati = json.loads(testo or '{}')
        return dati if isinstance(dati, dict) else {}
    except Exception:  # pylint: disable=broad-except
        return {}


def _scrivi_cache_sito(dati):
    try:
        import json
        import xbmcvfs  # pylint: disable=import-error
        cartella = CACHE_SITO_FILE.rsplit('/', 1)[0] + '/'
        if not xbmcvfs.exists(cartella):
            xbmcvfs.mkdirs(cartella)
        limite = time.time() - 7 * 24 * 3600  # le copie vecchie non servono piu'
        dati = dict((k, v) for k, v in dati.items()
                    if isinstance(v, dict) and v.get('ora', 0) > limite)
        f = xbmcvfs.File(CACHE_SITO_FILE, 'w')
        try:
            f.write(json.dumps(dati))
        finally:
            f.close()
    except Exception as exc:  # pylint: disable=broad-except
        _info('salvataggio catalogo non riuscito: {}'.format(type(exc).__name__))


def _fonti_id(ident):
    """Codici 'Vedi tutti' da provare, divisi in (affidabili, ultima_scelta).
    Il prefisso 'a|' va tolto (con il prefisso non restituisce mai nulla); i codici
    compressi 'H4sI...' funzionano, gli altri codici di pagina quasi mai."""
    ident = str(ident or '')
    if ident.startswith('a|'):
        ident = ident[2:]
    if not ident:
        return [], []
    if ident.startswith('H4sI'):
        return [('id', ident)], []
    return [], [('id', ident)]


def _in_parallelo(funzione, elementi, max_thread=6):
    """Applica funzione a ogni elemento con alcune richieste contemporanee;
    restituisce i risultati nello stesso ordine (None se c'e' un errore)."""
    elementi = list(elementi)

    def sicura(x):
        try:
            return funzione(x)
        except Exception:  # pylint: disable=broad-except
            return None
    if len(elementi) < 2:
        return [sicura(x) for x in elementi]
    try:
        from concurrent.futures import ThreadPoolExecutor
    except ImportError:
        return [sicura(x) for x in elementi]
    with ThreadPoolExecutor(max_workers=min(max_thread, len(elementi))) as ex:
        return list(ex.map(sicura, elementi))


def _salva_in_cache_sito(valori):
    """Salva piu' valori nella cache con una sola scrittura."""
    if not valori:
        return
    cache = _leggi_cache_sito()
    ora = time.time()
    for chiave, dati in valori.items():
        if dati:
            cache[chiave] = {'ora': ora, 'dati': dati}
    _scrivi_cache_sito(cache)


def _dal_sito(chiave, leggi):
    """Valore letto dal sito, ricordato per qualche ora; se il sito non risponde
    si usa l'ultima copia salvata."""
    cache = _leggi_cache_sito()
    voce = cache.get(chiave) or {}
    if voce.get('dati') and time.time() - voce.get('ora', 0) < _DURATA_CACHE:
        return voce['dati']
    try:
        dati = leggi()
    except Exception as exc:  # pylint: disable=broad-except
        _info('lettura dal sito non riuscita ({}): {}'.format(chiave, type(exc).__name__))
        dati = None
    if dati:
        cache[chiave] = {'ora': time.time(), 'dati': dati}
        _scrivi_cache_sito(cache)
        return dati
    return voce.get('dati')


def _attendi_codice_qr(med, act, pin, link, ttl):
    """Finestra (layout XML del plugin) con codice QR + codice testuale;
    controlla la conferma ogni 3 s. Restituisce (risultato, annullato)."""
    import threading
    import xbmc  # pylint: disable=import-error
    import xbmcaddon  # pylint: disable=import-error
    import xbmcgui  # pylint: disable=import-error
    import xbmcvfs  # pylint: disable=import-error
    from resources.lib import qrmini
    cartella_k = 'special://profile/addon_data/plugin.video.videomediaset/'
    cartella = xbmcvfs.translatePath(cartella_k)
    if not os.path.isdir(cartella):
        os.makedirs(cartella)
    for vecchio in os.listdir(cartella):
        if vecchio.startswith('mediaset_qr_') and vecchio.endswith('.png'):
            try:
                os.remove(os.path.join(cartella, vecchio))
            except OSError:
                pass
    nome_qr = 'mediaset_qr_{}_{}.png'.format(pin, int(time.time()))
    qrmini.save_png(link, os.path.join(cartella, nome_qr), scale=12, border=2)

    class FinestraQR(xbmcgui.WindowXMLDialog):
        annullato = False

        def onClick(self, controlId):  # pylint: disable=invalid-name
            if controlId == 10:
                self.annullato = True
                self.close()

        def onAction(self, action):  # pylint: disable=invalid-name
            if action.getId() in (9, 10, 13, 92, 110):  # indietro / esc / stop
                self.annullato = True
                self.close()

    percorso = xbmcaddon.Addon('plugin.video.videomediaset').getAddonInfo('path')
    fin = FinestraQR('mediaset-qr.xml', percorso, 'default', '1080i')
    fin.setProperty('titolo', kodiutils.LANGUAGE(32011))
    fin.setProperty('qr', os.path.join(cartella, nome_qr))
    fin.setProperty('testo', kodiutils.LANGUAGE(32150).format(url='mediasetinfinity.mediaset.it/tv'))
    fin.setProperty('pin', '[B]' + ' '.join(pin) + '[/B]')
    fin.setProperty('annulla', kodiutils.LANGUAGE(32152))
    stato = {'risultato': None, 'fine': False}

    def controlla():
        monitor = xbmc.Monitor()
        inizio = time.time()
        ultimo = inizio
        while not fin.annullato and not stato['fine']:
            restante = ttl - (time.time() - inizio)
            if restante <= 0:
                break
            fin.setProperty('stato', kodiutils.LANGUAGE(32151).format(
                min=int(restante) // 60, sec=int(restante) % 60))
            if monitor.waitForAbort(1):
                break
            if time.time() - ultimo >= 3 and not fin.annullato:
                ultimo = time.time()
                try:
                    stato['risultato'] = med.tvCodeCheck(act['action_id'])
                except Exception:  # pylint: disable=broad-except
                    stato['risultato'] = None
                if stato['risultato']:
                    break
        stato['fine'] = True
        fin.close()

    filo = threading.Thread(target=controlla)
    filo.start()
    fin.doModal()  # torna quando la finestra si chiude (conferma, scadenza o Indietro)
    stato['fine'] = True
    filo.join(10)
    annullato = fin.annullato and not stato['risultato']
    del fin
    try:
        os.remove(os.path.join(cartella, nome_qr))
    except OSError:
        pass
    return stato['risultato'], annullato


def _attendi_codice_semplice(med, act, pin, ttl):
    """Finestra di avanzamento standard (senza QR), usata se la finestra QR non e' disponibile."""
    import xbmc  # pylint: disable=import-error
    import xbmcgui  # pylint: disable=import-error
    monitor = xbmc.Monitor()
    testo = kodiutils.LANGUAGE(32142).format(url='mediasetinfinity.mediaset.it/tv', pin=pin)
    dialogo = xbmcgui.DialogProgress()
    dialogo.create(kodiutils.LANGUAGE(32011), testo)
    inizio = time.time()
    risultato = None
    while not dialogo.iscanceled():
        trascorso = time.time() - inizio
        if trascorso >= ttl:
            break
        dialogo.update(int(100 * (ttl - trascorso) / ttl), testo)
        if monitor.waitForAbort(3):
            break
        risultato = med.tvCodeCheck(act['action_id'])
        if risultato:
            break
    annullato = dialogo.iscanceled()
    dialogo.close()
    return risultato, annullato



_CHIAVI_TITOLO_SERIE = ('seriesTitle', 'mediasettvseason$seriesTitle',
                        'mediasetprogram$brandTitle', 'mediasettvseason$brandTitle',
                        'brandTitle', 'title')
_LOG_CHIAVI_STAGIONE = [True]


def _titolo_stagione(prog, infos, solo_stagione=False):
    """Etichetta di una stagione: solo l'anno dentro una serie,
    'Programma - 2026/2027' negli elenchi di categoria."""
    stagione = prog.get('mediasettvseason$displaySeason') or ''
    if solo_stagione and stagione:
        return stagione
    serie = ''
    for chiave in _CHIAVI_TITOLO_SERIE:
        valore = prog.get(chiave)
        if valore and valore != stagione:
            serie = valore
            break
    if not serie and _LOG_CHIAVI_STAGIONE[0]:
        _LOG_CHIAVI_STAGIONE[0] = False
        _info('stagione senza titolo programma, campi: {}'.format(
            ', '.join(sorted(k for k in prog if isinstance(prog.get(k), (str, int))))))
    if not stagione:
        return serie or infos.get('title', '')
    if not serie:
        return stagione
    if stagione in serie:
        return serie
    return '{} - {}'.format(serie, stagione)


_RE_SOLO_STAGIONE = re.compile(
    r'^\s*(stagione\s*)?\d{4}(\s*[/-]\s*\d{2,4})?\s*$|^\s*(stagione|edizione|serie)\s+\d+\s*$',
    re.IGNORECASE)
_RE_PUNTATA = re.compile(r'^\s*(puntata|episodio|ep\.)\b', re.IGNORECASE)
_CHIAVI_NOME_PROGRAMMA = ('mediasetprogram$brandTitle', 'brandTitle', 'seriesTitle',
                          'mediasettvseason$seriesTitle', 'mediasettvseason$brandTitle',
                          'mediasetprogram$seriesTitle', 'programTitle', 'showTitle',
                          'title', 'description')
_LOG_VOCI = [0]


def _testo(valore):
    try:
        return valore if isinstance(valore, str) else ''
    except NameError:  # pragma: no cover
        return ''


_CHIAVI_DATA = ('mediasetprogram$airingDate', 'mediasetprogram$originalAiringDate',
                'mediasetprogram$publishInfo_firstPublished', 'mediasetprogram$publishInfo_lastPublished',
                'pubDate', 'added')
_LOG_DATA = [True]
_RE_DATA_NEL_TITOLO = re.compile(
    r'\b\d{1,2}\s+(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|'
    r'ottobre|novembre|dicembre)\b|\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b\d{4}[/.-]\d{1,2}[/.-]\d{1,2}\b',
    re.IGNORECASE)


def _data_video(prog):
    """Data del video come struttura time (ora locale), o None."""
    for chiave in _CHIAVI_DATA:
        valore = prog.get(chiave)
        if valore in (None, '', 0):
            continue
        try:
            if isinstance(valore, (int, float)) or str(valore).isdigit():
                numero = float(valore)
                if numero > 1e11:  # millisecondi
                    numero = numero / 1000.0
                if numero > 0:
                    return time.localtime(numero)
            testo = str(valore)
            if len(testo) >= 10 and testo[4] == '-' and testo[7] == '-':
                return time.strptime(testo[:10], '%Y-%m-%d')
        except (ValueError, OverflowError, OSError):
            continue
    if _LOG_DATA[0]:
        _LOG_DATA[0] = False
        _info('video senza data, campi con data: {}'.format(', '.join(
            sorted(k for k in prog if 'date' in k.lower() or 'publish' in k.lower()))))
    return None


def _e_film(prog):
    """I film non hanno il prefisso con la data davanti al titolo."""
    for chiave in ('programType', 'programtype', 'editorialType', 'mediasetprogram$type'):
        if str(prog.get(chiave) or '').lower() in ('movie', 'film'):
            return True
    for chiave in ('mediasetprogram$subBrandDescription', 'mediasetprogram$brandVerticalSiteCMS',
                   'mediasetprogram$brandSectionCMS'):
        if str(prog.get(chiave) or '').lower() in ('film', 'cinema', 'movie'):
            return True
    return False


def _aggiungi_voce(prog, infos, solo_stagione, etichetta, *args, **kwargs):
    """Negli elenchi di categoria una voce che si chiama solo '2026/2027' o
    'Edizione 26' diventa 'Nome programma - 2026/2027'."""
    testo = _testo(etichetta)
    if not solo_stagione and testo and _RE_SOLO_STAGIONE.match(testo):
        nome = ''
        for chiave in _CHIAVI_NOME_PROGRAMMA:
            valore = _testo(prog.get(chiave))
            if valore and valore.strip() and not _RE_SOLO_STAGIONE.match(valore):
                nome = valore.strip()
                break
        if nome:
            etichetta = '{} - {}'.format(nome, testo)
            if isinstance(kwargs.get('videoInfo'), dict):
                kwargs['videoInfo']['title'] = etichetta
        elif _LOG_VOCI[0] < 3:
            _LOG_VOCI[0] += 1
            campi = []
            for k in sorted(prog):
                v = prog.get(k)
                if isinstance(v, (str, int, float, bool)) and len(str(v)) <= 80:
                    campi.append('{}={}'.format(k, v))
                else:
                    campi.append('{}=<{}>'.format(k, type(v).__name__))
            _info('voce senza nome programma: ' + '; '.join(campi))
    if (kwargs.get('isFolder') is False and 'tuningInstruction' not in prog and
            not _e_film(prog) and not _RE_DATA_NEL_TITOLO.search(_testo(etichetta))):
        data = _data_video(prog)
        if data:
            etichetta = '{} {}'.format(time.strftime('%Y-%m-%d', data), etichetta)
            if isinstance(kwargs.get('videoInfo'), dict):
                kwargs['videoInfo'].setdefault('aired', time.strftime('%Y-%m-%d', data))
    return kodiutils.addListItem(etichetta, *args, **kwargs)


def _aggiungi_canale(titolo, params, infos, arts, ricomincia=None):
    """Voce di un canale live, con "Ricomincia dall'inizio" nel menu contestuale."""
    import sys
    import xbmcgui  # pylint: disable=import-error
    import xbmcplugin  # pylint: disable=import-error
    try:
        from urllib.parse import urlencode
    except ImportError:  # pragma: no cover
        from urllib import urlencode  # pylint: disable=import-error
    base = sys.argv[0]
    voce = xbmcgui.ListItem(titolo)
    voce.setProperty('IsPlayable', 'true')
    if arts:
        voce.setArt(arts)
    info = dict(infos or {})
    try:
        tag = voce.getVideoInfoTag()
        tag.setTitle(info.get('title') or titolo)
        if info.get('plot'):
            tag.setPlot(info['plot'])
        tag.setMediaType('video')
    except AttributeError:  # Kodi 19
        voce.setInfo('video', info)
    if ricomincia:
        voce.addContextMenuItems([(kodiutils.LANGUAGE(32158),
                                   'PlayMedia({}?{})'.format(base, urlencode(ricomincia)))])
    xbmcplugin.addDirectoryItem(int(sys.argv[1]), '{}?{}'.format(base, urlencode(params)),
                                voce, False)


def _descrivi_dati(data):
    if not data:
        return 'nessun dato'
    if data.get('exception'):
        return 'eccezione {} ({})'.format(data['exception'], data.get('detail', ''))
    return 'tipo={} protetto={}'.format(data.get('type'), data.get('security'))


class KodiMediaset(object):

    def __init__(self):
        self.med = Mediaset()
        self.med.log = kodiutils.log
        self.iperpage = int(kodiutils.getSetting('itemsperpage'))
        self.ua = self.med.USERAGENT

    def __imposta_range(self, start):
        limit = '{}-{}'.format(start, start + self.iperpage-1)
        return limit

    def __imposta_tipo_media(self, prog):
        kodiutils.setContent(_gather_media_type(prog) + 's')

    def __analizza_elenco(self, progs, setcontent=False, titlewd=False,
                          solo_stagione=False):
        if not progs:
            return
        if setcontent:
            self.__imposta_tipo_media(progs[0])
        for prog in progs:
            infos = _gather_info(prog, titlewd=titlewd)
            arts = _gather_art(prog)
            if prog.get('media'):
                media = prog['media'][0]
                args = {'mode': 'video'}
                if prog.get('guid'):
                    args['pid'] = prog['guid']
                elif 'pid' in media:
                    args['pid'] = media['pid']
                elif 'publicUrl' in media:
                    args['pid'] = media['publicUrl'].split('/')[-1]
                _aggiungi_voce(prog, infos, solo_stagione, infos["title"], args,
                                      videoInfo=infos, arts=arts, isFolder=False)
            elif 'tuningInstruction' in prog:
                data = {'mode': 'live'}
                if prog['tuningInstruction'] and not prog['mediasetstation$eventBased']:
                    vdata = prog['tuningInstruction']['urn:theplatform:tv:location:any']
                    for v in vdata:
                        data['id'] = v['releasePids'][0]
                    _aggiungi_voce(prog, infos, solo_stagione, prog["title"], data, videoInfo=infos,
                                          arts=arts, isFolder=False)
            elif 'mediasetprogram$subBrandId' in prog:
                _aggiungi_voce(prog, infos, solo_stagione, prog["description"],
                                      {'mode': 'programma',
                                       'sub_brand_id': prog['mediasetprogram$subBrandId']},
                                      videoInfo=infos, arts=arts)
            elif (str(prog.get('programtype', '')).lower() == 'tvseason' or
                  'mediasettvseason$brandId' in prog):
                if prog.get('id'):
                    args = {'mode': 'programma', 'season_id': prog['id']}
                elif prog.get('mediasettvseason$brandId'):
                    args = {'mode': 'programma',
                            'brand_id': prog['mediasettvseason$brandId']}
                else:
                    args = {'mode': 'programma', 'series_id': prog.get('seriesId', '')}
                etichetta = _titolo_stagione(prog, infos, solo_stagione)
                infos['title'] = etichetta
                _aggiungi_voce(prog, infos, solo_stagione, etichetta, args, videoInfo=infos, arts=arts)
            elif (prog.get('seriesId') and
                  str(prog.get('programtype', '')).lower() in ('serie', 'tvshow')):
                _aggiungi_voce(prog, infos, solo_stagione, 
                    prog["title"],
                    {'mode': 'programma', 'series_id': prog['seriesId'],
                     'title': prog['title']},
                    videoInfo=infos, arts=arts)
            elif (prog.get('guid') and
                  str(prog.get('programtype', '')).lower() not in ('tvseason', 'tvshow')):
                _aggiungi_voce(prog, infos, solo_stagione, prog["title"],
                                      {'mode': 'video', 'pid': prog['guid']},
                                      videoInfo=infos, arts=arts, isFolder=False)
            elif 'seriesId' in prog:
                _aggiungi_voce(prog, infos, solo_stagione, prog["title"],
                                      {'mode': 'programma', 'series_id': prog['seriesId'],
                                       'title': prog['title']},
                                      videoInfo=infos, arts=arts)
            elif 'id_brand' in prog and prog['id_brand']:
                _aggiungi_voce(prog, infos, solo_stagione, prog["title"],
                                      {'mode': 'programma',
                                       'brand_id': prog['id_brand']},
                                      videoInfo=infos, arts=arts)
            else:
                _aggiungi_voce(prog, infos, solo_stagione, prog["title"],
                                      {'mode': 'programma',
                                       'brand_id': prog['mediasetprogram$brandId']},
                                      videoInfo=infos, arts=arts)

    def root(self):
        # kodiutils.addListItem(kodiutils.LANGUAGE(32101), {'mode': 'tutto'})
        catalogo = _dal_sito('catalogo', self.med.OttieniCatalogoSito)
        if catalogo:
            _info('catalogo letto dal sito: {} sezioni'.format(len(catalogo)))
        else:
            _info('catalogo dal sito non disponibile, uso il menu di riserva')
            catalogo = _CATALOGO_RISERVA
        from resources.lib import sito
        for sez in catalogo:
            if sez.get('url') in sito._ESCLUSE:  # pylint: disable=protected-access
                continue
            modo = _SEZIONI_NOTE.get(sez.get('url'))
            if (modo in _SEZIONI_DAL_SITO and sez.get('id') and
                    sez.get('tipo') == 'browsepage'):
                kodiutils.addListItem(sez['title'], {'mode': 'sito', 'id': sez['id'],
                                                     'tipo': sez['tipo'], 'url': sez['url'],
                                                     'riserva': modo})
            elif modo:
                kodiutils.addListItem(sez['title'], {'mode': modo})
            elif sez.get('id') and sez.get('tipo') in ('browsepage', 'listingpage'):
                kodiutils.addListItem(sez['title'], {'mode': 'sito', 'id': sez['id'],
                                                     'tipo': sez['tipo'], 'url': sez['url']})
        kodiutils.addListItem(kodiutils.LANGUAGE(32111), {'mode': 'canali_live'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32113), {'mode': 'guida_tv'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32107), {'mode': 'cerca'})
        self.__aggiungi_voce_accesso()
        kodiutils.endScript()

    def elenco_cerca_root(self):
        kodiutils.addListItem(kodiutils.LANGUAGE(32115), {'mode': 'cerca', 'type': 'programmi'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32116), {'mode': 'cerca', 'type': 'clip'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32117), {'mode': 'cerca', 'type': 'episodi'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32103), {'mode': 'cerca', 'type': 'film'})
        kodiutils.endScript()

    def apri_ricerca(self, sez):
        text = kodiutils.getKeyboardText(kodiutils.LANGUAGE(32131))
        self.elenco_cerca_sezione(sez, text, 1)

    def elenco_cerca_sezione(self, sez, text, page=None):
        switcher = {'programmi': 'CWSEARCHBRAND', 'clip': 'CWSEARCHCLIP',
                    'episodi': 'CWSEARCHEPISODE', 'film': 'CWSEARCHMOVIE'}
        sezcode = switcher.get(sez)
        if text:
            els, hasmore = self.med.Cerca(text, sezcode, pageels=self.iperpage, page=page)
            if els:
                exttitle = {'programmi': False, 'clip': True,
                            'episodi': True, 'film': False}
                self.__analizza_elenco(els, True, titlewd=exttitle.get(sez, False))
                if hasmore:
                    kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                          {'mode': 'cerca', 'search': text, 'type': sez,
                                           'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_tutto_root(self):
        kodiutils.addListItem(kodiutils.LANGUAGE(32121), {'mode': 'tutto', 'all': 'true'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32122), {'mode': 'tutto', 'all': 'false'})
        kodiutils.endScript()

    def elenco_tutto_lettere(self, inonda):
        letters = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm',
                   'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z', '#']
        kodiutils.addListItem(kodiutils.LANGUAGE(
            32121), {'mode': 'tutto', 'all': 'false' if inonda else 'true', 'letter': 'all'})
        for letter in letters:
            kodiutils.addListItem(letter.upper(),
                                  {'mode': 'tutto', 'all': 'false' if inonda else 'true',
                                   'letter': letter})
        kodiutils.endScript()

    def elenco_tutto_lettera(self, inonda, lettera, page=None):
        kodiutils.setContent('videos')
        els, hasmore = self.med.OttieniTuttoLettera(
            lettera, inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'tutto', 'all': 'false' if inonda else 'true',
                                       'letter': lettera, 'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_tutto_tutti(self, inonda, page=None):
        kodiutils.setContent('videos')
        els, hasmore = self.med.OttieniTutto(inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'tutto', 'all': 'false' if inonda else 'true',
                                       'letter': 'all', 'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_programmi_root(self):
        # kodiutils.addListItem(kodiutils.LANGUAGE(32121), {'mode': 'programmi', 'all': 'true'})
        # kodiutils.addListItem(kodiutils.LANGUAGE(32122), {'mode': 'programmi', 'all': 'false'})
        for sec in self.med.OttieniCategorieProgrammi():
            if ("uxReference" not in sec):
                continue
            kodiutils.addListItem(sec["title"], {'mode': 'sezione', 'id': sec['uxReference']})
        kodiutils.endScript()

    def elenco_programmi_tutti(self, inonda, page=None):
        kodiutils.setContent('tvshows')
        els, hasmore = self.med.OttieniTuttiProgrammi(inonda, pageels=self.iperpage,
                                                      page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'programmi', 'all': 'false' if inonda else 'true',
                                       'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_fiction_root(self):
        # kodiutils.addListItem(kodiutils.LANGUAGE(32121), {'mode': 'fiction', 'all': 'true'})
        # kodiutils.addListItem(kodiutils.LANGUAGE(32122), {'mode': 'fiction', 'all': 'false'})
        for sec in self.med.OttieniGeneriFiction():
            if ("uxReference" not in sec):
                continue
            kodiutils.addListItem(sec["title"], {'mode': 'sezione', 'id': sec['uxReference']})
        kodiutils.endScript()

    def elenco_fiction_tutti(self, inonda, page=None):
        kodiutils.setContent('tvshows')
        els, hasmore = self.med.OttieniTutteFiction(
            inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'fiction', 'all': 'false' if inonda else 'true',
                                       'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_film_root(self):
        # not working as of 04/02/2023
        # kodiutils.addListItem(kodiutils.LANGUAGE(32121), {'mode': 'film', 'all': 'true'})
        for sec in self.med.OttieniGeneriFilm():
            if ("uxReference" not in sec):
                continue
            kodiutils.addListItem(sec["title"], {'mode': 'sezione', 'id': sec['uxReference']})
        kodiutils.endScript()

    def elenco_film_root_v2(self):
        for b in self.med.OttieniBlocchiFilm():
            if 'id' in b:
                kodiutils.addListItem(b['title'], {'mode': 'sezioneV2', 'id': b['id']})
            else:
                kodiutils.addListItem(b['title'], {'mode': 'sezioneV2', 'code': b['code']})
        kodiutils.endScript()

    def elenco_film_tutti(self, inonda, page=None):
        kodiutils.setContent('movies')
        els, hasmore = self.med.OttieniFilm(inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'film', 'all': 'false' if inonda else 'true',
                                       'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_kids_root(self):
        # kodiutils.addListItem(kodiutils.LANGUAGE(32121), {'mode': 'kids', 'all': 'true'})
        for sec in self.med.OttieniGeneriKids():
            if ("uxReference" not in sec):
                continue
            kodiutils.addListItem(sec["title"], {'mode': 'sezione', 'id': sec['uxReference']})
        kodiutils.endScript()

    def elenco_kids_tutti(self, inonda, page=None):
        kodiutils.setContent('tvshows')
        els, hasmore = self.med.OttieniKids(inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'kids', 'all': 'false' if inonda else 'true',
                                       'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_documentari_root(self):
        # kodiutils.addListItem("Tutto", {'mode': 'documentari', 'all': 'true'})
        for sec in self.med.OttieniGeneriDocumentari():
            if ("uxReference" not in sec):
                continue
            kodiutils.addListItem(sec["title"], {'mode': 'sezione', 'id': sec['uxReference']})
        kodiutils.endScript()

    def elenco_documentari_tutti(self, inonda, page=None):
        kodiutils.setContent('movies')
        els, hasmore = self.med.OttieniDocumentari(
            inonda, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                      {'mode': 'documentari', 'all': 'false' if inonda else 'true',
                                       'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_sezione(self, sid, page=None):
        els, hasmore = self.med.OttieniProgrammiGenere(
            sid, pageels=self.iperpage, page=page)
        if els:
            self.__analizza_elenco(els, True)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(
                    32130), {'mode': 'sezione', 'id': sid, 'page': page + 1 if page else 2})
        kodiutils.endScript()

    def __candidati_pagina(self, percorso):
        """Blocchi di una pagina del sito con le possibili sorgenti dei contenuti."""
        res = []
        for blocco in self.med.OttieniBlocchiPaginaSito(percorso) or []:
            if blocco[0] == 'lista':
                fonti = []
                if len(blocco) > 3 and blocco[3]:
                    fonti.append(('code', blocco[3]))
                buoni, ultimi = _fonti_id(blocco[2])
                fonti.extend(buoni)
                if len(blocco) > 4 and blocco[4]:
                    fonti.append(('browse', blocco[4]))
                fonti.extend(ultimi)
                res.append((blocco[1], fonti))
            elif blocco[0] == 'ux':
                for b in self.med.OttieniBlocchiUx(blocco[1]) or []:
                    fonti = []
                    if b.get('id'):
                        buoni, ultimi = _fonti_id(b['id'])
                        fonti.extend(buoni + ultimi)
                    if b.get('code') and not str(b['code']).startswith('multipleBlock'):
                        fonti.append(('code', b['code']))
                    if fonti:
                        res.append((b['title'], fonti))
        return res

    def __prova_fonte(self, chiave, valore):
        """Numero di contenuti della prima pagina (0 = vuoto, None = errore)."""
        try:
            if chiave == 'code':
                els, _ = self.med.OttieniFilmPerTipo(valore, pageels=5)
            else:
                els, _ = self.med.OttieniFilmPerId(valore, pageels=5)
        except Exception:  # pylint: disable=broad-except
            return None
        return len(els or [])

    def __verifica_fonti(self, titolo, fonti):
        """Prima sorgente del blocco che restituisce contenuti (None se nessuna)."""
        for chiave, valore in fonti:
            if chiave == 'browse':
                # pagina "Vedi tutti" del sito: contiene il nome della sua sorgente
                # oppure, per gli elenchi scelti dalla redazione, i contenuti stessi
                try:
                    uxs, voci_pag = self.med.OttieniInfoPaginaSito(valore)
                except Exception:  # pylint: disable=broad-except
                    uxs, voci_pag = [], []
                for ux in uxs:
                    if self.__prova_fonte('code', ux):
                        return (titolo, 'code', ux)
                if voci_pag:
                    self._contenuti_trovati[valore] = voci_pag
                    return (titolo, 'pagina', valore)
                continue
            if self.__prova_fonte(chiave, valore):
                return (titolo, chiave, valore)
        return None

    def __voci_pagina_verificate(self, percorso):
        """Solo i blocchi che restituiscono contenuti, ciascuno con la prima sorgente
        che funziona. I blocchi vuoti vengono nascosti."""
        voci = []
        nascosti = 0
        candidati = self.__candidati_pagina(percorso)
        self._contenuti_trovati = {}

        def verifica(i):
            return self.__verifica_fonti(candidati[i][0], candidati[i][1])
        # i blocchi si controllano in parallelo: con 20 blocchi le richieste in fila
        # richiederebbero parecchi secondi
        scelte = _in_parallelo(verifica, range(len(candidati)))
        for scelta in scelte:
            if scelta:
                voci.append(scelta)
            else:
                nascosti += 1
        _salva_in_cache_sito(dict(('contenuti:' + k, v)
                                  for k, v in self._contenuti_trovati.items()))
        _info('pagina {}: {} blocchi con contenuti, {} vuoti nascosti'.format(
            percorso, len(voci), nascosti))
        return voci

    def __fonte_pagina_lista(self, pid, percorso):
        """Sorgente di una sezione che e' un unico elenco (es. Microdrama)."""
        buoni, ultimi = _fonti_id(pid)
        fonti = buoni + [('browse', percorso)] + ultimi
        self._contenuti_trovati = {}
        voci = self.__verifica_fonti('elenco', fonti)
        _salva_in_cache_sito(dict(('contenuti:' + k, v)
                                  for k, v in self._contenuti_trovati.items()))
        return [voci[1], voci[2]] if voci else None

    def elenco_contenuti_pagina(self, percorso):
        """Elenco scelto dalla redazione: i contenuti sono scritti nella pagina del sito."""
        voci = _dal_sito('contenuti:' + percorso,
                         lambda: self.med.OttieniContenutiPaginaSito(percorso)) or []
        kodiutils.setContent('videos')
        for v in voci:
            titolo = v.get('titolo') or ''
            if v.get('sopra') and v['sopra'].lower() not in titolo.lower():
                titolo = '{} - {}'.format(v['sopra'], titolo)
            info = {'title': titolo, 'plot': v.get('testo') or ''}
            if v.get('info'):
                info['plot'] = '{}\n{}'.format(v['info'], info['plot']).strip()
            arts = v.get('arts') or {}
            if v.get('tipo') == 'serie':
                kodiutils.addListItem(titolo, {'mode': 'programma', 'series_id': v['guid'],
                                               'title': titolo},
                                      videoInfo=info, arts=arts)
            else:
                kodiutils.addListItem(titolo, {'mode': 'video', 'pid': v['guid']},
                                      videoInfo=info, arts=arts, isFolder=False)
        _info('pagina {}: {} contenuti letti dalla pagina'.format(percorso, len(voci)))
        kodiutils.endScript()

    def elenco_pagina_sito(self, pid, tipo, percorso, riserva=None):
        if tipo == 'listingpage':
            fonte = _dal_sito('lista3:' + percorso,
                              lambda: self.__fonte_pagina_lista(pid, percorso))
            if fonte and fonte[0] == 'code':
                self.elenco_sezioneV2_from_code(fonte[1], 1)
            elif fonte and fonte[0] == 'pagina':
                self.elenco_contenuti_pagina(fonte[1])
            else:
                self.elenco_sezioneV2_from_id(pid, 1)
            return
        voci_pagina = _dal_sito('pagina5:' + percorso,
                                lambda: self.__voci_pagina_verificate(percorso)) or []
        for titolo, chiave, valore in voci_pagina:
            kodiutils.addListItem(titolo, {'mode': 'sezioneV2', chiave: valore})
        voci = len(voci_pagina)
        if not voci and riserva:
            _info('pagina {}: nessuna voce, uso il vecchio menu {}'.format(percorso, riserva))
            menu_riserva = {'programmi': self.elenco_programmi_root,
                            'film': self.elenco_film_root_v2,
                            'fiction': self.elenco_fiction_root,
                            'kids': self.elenco_kids_root,
                            'documentari': self.elenco_documentari_root}.get(riserva)
            if menu_riserva:
                menu_riserva()
                return
        kodiutils.endScript()

    def elenco_sezioneV2_from_code(self, sid, page=1):
        if not page:
            page = 1
        els, hasmore = self.med.OttieniFilmPerTipo(sid, page=page)
        if els:
            self.__analizza_elenco(els, True)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(
                    32130), {'mode': 'sezioneV2', 'code': sid, 'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_sezioneV2_from_id(self, sid, page=1):
        if not page:
            page = 1
        els, hasmore = self.med.OttieniFilmPerId(sid, page=page)
        if els:
            self.__analizza_elenco(els, True)
            if hasmore:
                kodiutils.addListItem(kodiutils.LANGUAGE(
                    32130), {'mode': 'sezioneV2', 'id': sid, 'page': page + 1 if page else 2})
        kodiutils.endScript()

    def elenco_stagioni_list(self, seriesId):
        els = self.med.OttieniStagioni(seriesId, sort='startYear|desc')
        if not els:
            kodiutils.endScript()
            return
        if len(els) == 1:
            self.elenco_episodi_stagione(els[0]['id'], 1)
        else:
            self.__analizza_elenco(els, solo_stagione=True)
            kodiutils.endScript()

    def __sezioni_stagione(self, els):
        """Sezioni del programma (es. Puntate intere, Servizi) se la stagione ne ha piu' di una."""
        brand_ids = []
        sub_ids = set()
        for el in els or []:
            bid = el.get('mediasetprogram$brandId')
            if bid and bid not in brand_ids:
                brand_ids.append(bid)
            if el.get('mediasetprogram$subBrandId'):
                sub_ids.add(el['mediasetprogram$subBrandId'])
        sezioni = []
        for bid in brand_ids[:2]:
            try:
                trovate = self.med.OttieniSezioniProgramma(
                    bid, sort='mediasetprogram$order') or []
            except Exception as err:  # pylint: disable=broad-except
                _info('sezioni non disponibili per il brand: {}'.format(type(err).__name__))
                trovate = []
            for sez in trovate:
                sid = sez.get('mediasetprogram$subBrandId')
                if sid and sid not in [x['mediasetprogram$subBrandId'] for x in sezioni]:
                    sezioni.append(sez)
        if sub_ids:
            utili = [x for x in sezioni if x['mediasetprogram$subBrandId'] in sub_ids]
            if len(utili) >= 2:
                sezioni = utili
        _info('stagione: {} video nella prima pagina, {} brand, {} sottosezioni nei video, '
              '{} sezioni trovate'.format(len(els or []), len(brand_ids), len(sub_ids),
                                          len(sezioni)))
        return sezioni if len(sezioni) >= 2 else []

    def __gruppi_stagione(self, seasonId, els):
        """Divide i video della stagione per sottosezione Mediaset (puntate, servizi, ...)."""
        gruppi = []
        for el in els or []:
            sid = el.get('mediasetprogram$subBrandId')
            if not sid:
                continue
            for g in gruppi:
                if g['id'] == sid:
                    g['n'] += 1
                    if not g['nome']:
                        g['nome'] = el.get('mediasetprogram$subBrandDescription') or ''
                    if not g['puntate'] and _RE_PUNTATA.match(el.get('title') or ''):
                        g['puntate'] = True
                    break
            else:
                gruppi.append({'id': sid, 'n': 1,
                               'nome': el.get('mediasetprogram$subBrandDescription') or '',
                               'puntate': bool(_RE_PUNTATA.match(el.get('title') or '')),
                               'esempio': el})
        if len(gruppi) < 2:
            return False
        _info('stagione divisa in {} gruppi, con nome: {}'.format(
            len(gruppi), sum(1 for g in gruppi if g['nome'])))
        gruppi.sort(key=lambda g: 0 if g['puntate'] else 1)
        for idx, g in enumerate(gruppi, 1):
            if g['nome']:
                nome = g['nome']
            elif g['puntate']:
                nome = kodiutils.LANGUAGE(32154)
            else:
                nome = '{} {}'.format(kodiutils.LANGUAGE(32155), idx)
            nome = '{} ({})'.format(nome, g['n'])
            kodiutils.addListItem(nome, {'mode': 'programma', 'season_id': seasonId,
                                         'gruppo': g['id']},
                                  arts=_gather_art(g['esempio']))
        kodiutils.addListItem(kodiutils.LANGUAGE(32153),
                              {'mode': 'programma', 'season_id': seasonId, 'tutti': 'true'})
        return True

    def elenco_episodi_stagione(self, seasonId, start, tutti=False, gruppo=None):
        if kodiutils.getSettingAsBool('sortmediaset'):
            sort = 'mediasetprogram$publishInfo_lastPublished|desc,tvSeasonEpisodeNumber|desc'
        else:
            sort = 'mediasetprogram$publishInfo_lastPublished|asc,tvSeasonEpisodeNumber|asc'
        els = self.med.OttieniVideoStagione(
            seasonId, sort=sort, erange=self.__imposta_range(start))
        if gruppo:
            els = [el for el in els or []
                   if el.get('mediasetprogram$subBrandId') == gruppo]
            self.__analizza_elenco(els, True)
            kodiutils.endScript()
            return
        if not tutti and start == 1:
            sezioni = self.__sezioni_stagione(els)
            if not sezioni and self.__gruppi_stagione(seasonId, els):
                kodiutils.endScript()
                return
            if sezioni:
                for sez in sezioni:
                    nome = sez.get('description') or sez.get('title') or ''
                    kodiutils.addListItem(
                        nome, {'mode': 'programma',
                               'sub_brand_id': sez['mediasetprogram$subBrandId']},
                        videoInfo=_gather_info(sez), arts=_gather_art(sez))
                kodiutils.addListItem(kodiutils.LANGUAGE(32153),
                                      {'mode': 'programma', 'season_id': seasonId,
                                       'tutti': 'true'})
                kodiutils.endScript()
                return
        self.__analizza_elenco(els, True)
        if els and len(els) == self.iperpage:
            kodiutils.addListItem(
                kodiutils.LANGUAGE(32130),
                {'mode': 'programma', 'season_id': seasonId, 'tutti': 'true',
                 'start': start + self.iperpage})
        kodiutils.endScript()

    def elenco_sezioni_list(self, brandId):
        els = self.med.OttieniSezioniProgramma(
            brandId, sort='mediasetprogram$order')
        if len(els) == 2:
            self.elenco_video_list(els[1]['mediasetprogram$subBrandId'], 1)
        else:
            els.pop(0)
            self.__analizza_elenco(els)
        kodiutils.endScript()

    def elenco_video_list(self, subBrandId, start):
        if (kodiutils.getSettingAsBool('sortmediaset')):
            sort = 'mediasetprogram$publishInfo_lastPublished|desc'
        else:
            sort = 'mediasetprogram$publishInfo_lastPublished'
        els = self.med.OttieniVideoSezione(
            subBrandId, sort=sort, erange=self.__imposta_range(start))
        self.__analizza_elenco(els, True)
        if len(els) == self.iperpage:
            kodiutils.addListItem(kodiutils.LANGUAGE(32130),
                                  {'mode': 'programma', 'sub_brand_id': subBrandId,
                                   'start': start + self.iperpage})
        kodiutils.endScript()

    def guida_tv_root(self):
        kodiutils.setContent('videos')
        els = self.med.OttieniCanaliLive(sort='ShortTitle')
        for prog in els:
            infos = _gather_info(prog)
            arts = _gather_art(prog)
            if 'tuningInstruction' in prog:
                if prog['tuningInstruction'] and not prog.get('mediasetstation$eventBased', False):
                    kodiutils.addListItem(prog["title"],
                                          {'mode': 'guida_tv', 'id': prog['callSign'],
                                           'week': staticutils.get_timestamp_midnight()},
                                          videoInfo=infos, arts=arts)
        kodiutils.endScript()

    def guida_tv_canale_settimana(self, cid, dt):
        dt = staticutils.get_date_from_timestamp(dt)
        for d in range(0, 16):
            currdate = dt - timedelta(days=d)
            kodiutils.addListItem(kodiutils.getFormattedDate(currdate),
                                  {'mode': 'guida_tv', 'id': cid,
                                   'day': staticutils.get_timestamp_midnight(currdate)})
        # kodiutils.addListItem(kodiutils.LANGUAGE(32136),
        #                       {'mode': 'guida_tv', 'id': cid,
        #                       'week': staticutils.get_timestamp_midnight(dt - timedelta(days=7))})
        kodiutils.endScript()

    def guida_tv_canale_giorno(self, cid, dt):
        res = self.med.OttieniGuidaTV(cid, dt, dt + 86399999)  # 86399999 is one day minus 1 ms
        if 'listings' in res:
            for el in res['listings']:
                if (kodiutils.getSettingAsBool('fullguide') or
                        ('mediasetprogram$hasVod' in el['program'] and
                         el['program']['mediasetprogram$hasVod'])):
                    infos = _gather_info(el)
                    arts = _gather_art(el)
                    s_time = staticutils.get_date_from_timestamp(
                        el['startTime']).strftime("%H:%M")
                    e_time = staticutils.get_date_from_timestamp(
                        el['endTime']).strftime("%H:%M")
                    s = "{s}-{e} - {t}".format(s=s_time, e=e_time,
                                               t=el['mediasetlisting$epgTitle'])
                    kodiutils.addListItem(s,
                                          {'mode': 'video', 'guid': el['program']['guid']},
                                          videoInfo=infos, arts=arts, isFolder=False)
        kodiutils.endScript()

    def canali_live_root(self):
        kodiutils.setContent('videos')
        now = staticutils.get_timestamp()
        els = self.med.OttieniProgrammiLive()  # (sort='title')
        chans = {}
        for chan in els:
            if 'listings' in chan and chan['listings']:
                for prog in chan['listings']:
                    if prog['startTime'] <= now <= prog['endTime']:
                        guid = chan['guid']
                        chans[guid] = {'title': '{} - {}'.format(kodiutils.py2_encode(chan['title']),
                                                                 kodiutils.py2_encode(
                                                                     prog["mediasetlisting$epgTitle"])),
                                       'infos': _gather_info(prog),
                                       'arts': _gather_art(prog),
                                       'restartAllowed': prog.get('mediasetlisting$restartAllowed', False)}
        els = self.med.OttieniCanaliLive(sort='ShortTitle')
        for prog in els:
            if (prog['callSign'] in chans and 'tuningInstruction' in prog and
                    prog['tuningInstruction'] and not prog.get('mediasetstation$eventBased', False)):
                chn = chans[prog['callSign']]
                if chn['arts'] == {}:
                    chn['arts'] = _gather_art(prog)
                data = {'mode': 'live'}
                vdata = prog['tuningInstruction']['urn:theplatform:tv:location:any']
                for v in vdata:
                    data['id'] = v['releasePids'][0]
                if chn['restartAllowed']:
                    data['guid'] = prog['callSign']
                # la voce avvia sempre la diretta; "Ricomincia dall'inizio" e' nel menu
                # contestuale (tasto destro, "c" o pressione lunga) dei canali che lo permettono
                ricomincia = None
                if chn['restartAllowed']:
                    ricomincia = {'mode': 'restart', 'guid': prog['callSign'],
                                  'id': data.get('id', '')}
                _aggiungi_canale(chn['title'], data, chn['infos'], chn['arts'], ricomincia)
        kodiutils.endScript()

    def __ottieni_url_restart(self, guid):
        res = self.med.OttieniLiveStream(guid)
        if (res and
                'currentListing' in res[0] and
                res[0]['currentListing'].get('mediasetlisting$restartAllowed')):
            return res[0]['currentListing'].get('restartUrl')
        return None

    def riproduci_restart(self, url, live_id=None, guid=None):
        if not url and guid:
            url = self.__ottieni_url_restart(guid)
        if not url:
            _info('ricomincia non disponibile per {}, avvio la diretta'.format(guid))
            if live_id:
                self.riproduci_video(live_id, True)
            else:
                kodiutils.setResolvedUrl(solved=False)
            return
        data = self.med.OttieniDatiVideo(None, url=url)
        _info('ricomincia {}: {}'.format(url.split('/s/')[-1][:80], _descrivi_dati(data)))
        if (not self.med.isLoggedIn and
                (not data or not data.get('url') or data.get('security') or
                 data.get('exception'))):
            if self.__effettua_login():
                data = self.med.OttieniDatiVideo(None, url=url)
                _info('ricomincia dopo il login: {}'.format(_descrivi_dati(data)))
        if data and data.get('url'):
            self.__avvia_riproduzione(data, diretta=True, dall_inizio=True)
            return
        if live_id:
            _info('ricomincia non disponibile, avvio la diretta')
            self.riproduci_video(live_id, True)
            return
        kodiutils.showOkDialog(kodiutils.LANGUAGE(32132), kodiutils.LANGUAGE(32136))
        kodiutils.setResolvedUrl(solved=False)

    def canali_live_play(self, guid):
        res = self.med.OttieniLiveStream(guid)
        if not res:
            kodiutils.endScript()
            return
        infos = {}
        arts = {}
        title = ''
        if 'currentListing' in res[0]:
            self.__imposta_tipo_media(res[0]['currentListing']['program'])
            infos = _gather_info(res[0]['currentListing'])
            arts = _gather_art(res[0]['currentListing']['program'])
            title = ' - ' + infos['title']
        if 'tuningInstruction' in res[0]:
            data = {'mode': 'live'}
            vdata = res[0]['tuningInstruction']['urn:theplatform:tv:location:any']
            for v in vdata:
                data['id'] = v['releasePids'][0]
            kodiutils.addListItem(kodiutils.LANGUAGE(32137) + title, data, videoInfo=infos,
                                  arts=arts, isFolder=False)
        if ('currentListing' in res[0] and
                res[0]['currentListing']['mediasetlisting$restartAllowed']):
            url = res[0]['currentListing']['restartUrl']
            kodiutils.addListItem(kodiutils.LANGUAGE(32138) + title,
                                  {'mode': 'restart', 'url': url, 'id': data.get('id', '')
                                   if 'tuningInstruction' in res[0] else ''},
                                  videoInfo=infos, arts=arts, isFolder=False)
        kodiutils.endScript()

    def riproduci_guid(self, guid):
        self.riproduci_video(guid)

    def __effettua_login(self, chiedi=True):
        """Accesso con la sessione salvata dal codice TV. Se manca o e' scaduta,
        propone subito l'accesso con codice TV (QR)."""
        import xbmcgui  # pylint: disable=import-error
        sessione = _carica_sessione_tv()
        if sessione:
            if self.med.loginWithCaToken(sessione.get('caToken'), sessione.get('account')):
                _info('login con sessione codice TV riuscito')
                return True
            _info('login con sessione codice TV fallito ({})'.format(self.med.lastLoginDetail))
        if not chiedi:
            return False
        domanda = kodiutils.LANGUAGE(32149 if sessione else 32148)
        if not xbmcgui.Dialog().yesno(kodiutils.LANGUAGE(32132), domanda):
            return False
        return self.accedi_con_codice_tv()

    @staticmethod
    def __aggiungi_voce_accesso():
        # voce "azione" nel menu principale, solo finche' non si e' fatto l'accesso
        import sys
        import xbmcgui  # pylint: disable=import-error
        import xbmcplugin  # pylint: disable=import-error
        try:
            handle = int(sys.argv[1])
        except (IndexError, ValueError):
            return
        if not _carica_sessione_tv():
            voce_tv = xbmcgui.ListItem(kodiutils.LANGUAGE(32011))
            voce_tv.setProperty('IsPlayable', 'false')
            xbmcplugin.addDirectoryItem(handle, sys.argv[0] + '?mode=login_tv', voce_tv, False)

    def accedi_con_codice_tv(self):
        """Mostra codice e QR; restituisce True se l'accesso riesce."""
        import xbmcgui  # pylint: disable=import-error
        titolo = kodiutils.LANGUAGE(32011)
        act = self.med.tvCodeCreate()
        if not act:
            _info('codice TV: richiesta non riuscita ({})'.format(self.med.lastLoginDetail))
            xbmcgui.Dialog().ok(titolo, kodiutils.LANGUAGE(32143))
            return False
        pin = str(act['action_pin'])
        try:
            ttl = float(act.get('action_ttl') or 300)
        except (TypeError, ValueError):
            ttl = 300.0
        # action_ttl puo' essere una durata (s o ms) oppure l'istante di scadenza (epoch s o ms)
        if ttl > 1e11:
            ttl = ttl / 1000.0
        if ttl > 1e9:
            ttl = ttl - time.time()
        elif ttl > 3600:
            ttl = ttl / 1000.0
        if ttl < 30 or ttl > 3600:
            ttl = 300.0
        _info('codice TV generato (valido {} s)'.format(int(ttl)))
        link = act.get('action_url') or ''
        if pin not in link or '{' in link:
            link = 'https://mediasetinfinity.mediaset.it/tv?pin=' + pin
        try:
            risultato, annullato = _attendi_codice_qr(self.med, act, pin, link, ttl)
        except Exception as exc:  # pylint: disable=broad-except
            _info('finestra QR non disponibile ({}), uso la finestra semplice'.format(
                type(exc).__name__))
            risultato, annullato = _attendi_codice_semplice(self.med, act, pin, ttl)
        if not risultato:
            if not annullato:
                xbmcgui.Dialog().ok(titolo, kodiutils.LANGUAGE(32144))
            return False
        if self.med.loginWithTvResult(risultato):
            _salva_sessione_tv(self.med.getTvSession())
            _info('accesso con codice TV riuscito')
            xbmcgui.Dialog().notification(titolo, kodiutils.LANGUAGE(32145),
                                          xbmcgui.NOTIFICATION_INFO, 4000)
            return True
        _info('accesso con codice TV: conferma ricevuta ma login fallito ({}; chiavi={})'.format(
            self.med.lastLoginDetail, ','.join(sorted(risultato.keys()))[:200]))
        xbmcgui.Dialog().ok(titolo, kodiutils.LANGUAGE(32146))
        return False

    @staticmethod
    def esci_codice_tv():
        import xbmcgui  # pylint: disable=import-error
        _cancella_sessione_tv()
        _info('sessione codice TV cancellata')
        xbmcgui.Dialog().ok(kodiutils.LANGUAGE(32012), kodiutils.LANGUAGE(32147))

    def riproduci_video(self, pid, live=False, guid_canale=None):
        from inputstreamhelper import Helper  # pylint: disable=import-error
        kodiutils.log("Trying to get the video from pid" + pid)
        data = self.med.OttieniDatiVideo(pid, live)
        _info('video {}: {}'.format(pid, _descrivi_dati(data)))
        if (not self.med.isLoggedIn and
                (not data or not data.get('url') or data.get('security') or
                 data.get('exception'))):
            if not self.__effettua_login():
                kodiutils.setResolvedUrl(solved=False)
                return
            data = self.med.OttieniDatiVideo(pid, live)
            _info('video {} dopo il login: {}'.format(pid, _descrivi_dati(data)))
        if not data or not data.get('url'):
            messaggio = kodiutils.LANGUAGE(32136)
            if data and data.get('exception'):
                messaggio += ' ({})'.format(data['exception'])
            kodiutils.showOkDialog(kodiutils.LANGUAGE(32132), messaggio)
            kodiutils.setResolvedUrl(solved=False)
            return
        self.__avvia_riproduzione(data, diretta=live or str(pid).endswith('-restart'),
                                  dall_inizio=str(pid).endswith('-restart'),
                                  guid_canale=guid_canale)

    def __avvia_riproduzione(self, data, diretta=False, dall_inizio=False, guid_canale=None):
        from inputstreamhelper import Helper  # pylint: disable=import-error
        if diretta and data.get('security') and data['type'] == 'application/dash+xml':
            # alcune dirette (es. Canale 5) sono dichiarate protette ma il flusso e' in
            # chiaro: con la licenza attiva Kodi non riesce ad aprirle
            chiaro = self.med.ManifestSenzaProtezione(data['url'], self.ua)
            _info('manifest diretta: {}'.format(getattr(self.med, 'ultimoManifest', '?')))
            if chiaro:
                _info('diretta senza protezione nel flusso: avvio senza licenza')
                data = dict(data, security=False)
            elif (getattr(self.med, 'flussoSenzaChiave', False) and not dall_inizio and
                  guid_canale):
                # alcune dirette (es. Canale 5) hanno un flusso audio protetto senza chiave
                # dichiarata e Kodi non riesce ad aprirle; il flusso "ricomincia" dello stesso
                # canale non ce l'ha: lo usiamo partendo dal momento attuale
                url_restart = self.__ottieni_url_restart(guid_canale)
                alt = self.med.OttieniDatiVideo(None, url=url_restart) if url_restart else None
                if alt and alt.get('url'):
                    _info('diretta con un flusso in piu\' che Kodi non apre: uso il flusso ricomincia '
                          'dal momento attuale')
                    data = alt
                else:
                    _info('diretta con un flusso in piu\' e ricomincia non disponibile')
        if data['type'] == 'video/mp4':
            kodiutils.setResolvedUrl(data['url'])
            return
        manifest_type = 'hls' if data['type'] == 'application/vnd.apple.mpegurl' else 'mpd'
        is_helper = Helper(manifest_type, 'com.widevine.alpha' if data['security'] else None)
        if not is_helper.check_inputstream():
            kodiutils.showOkDialog(kodiutils.LANGUAGE(32132), kodiutils.LANGUAGE(32133))
            kodiutils.setResolvedUrl(solved=False)
            return
        headers = '&User-Agent={useragent}'.format(
            useragent=self.ua)
        props = {'manifest_type': manifest_type, 'stream_headers': headers}
        if dall_inizio:
            # il flusso 'ricomincia' e' una diretta: senza questa proprieta' Kodi
            # partirebbe dal momento attuale invece che dall'inizio del programma
            props['play_timeshift_buffer'] = 'true'
        if data['security']:
            if not self.med.isLoggedIn:
                kodiutils.showOkDialog(kodiutils.LANGUAGE(32132), kodiutils.LANGUAGE(32134))
                kodiutils.setResolvedUrl(solved=False)
                return
            headers += '&Accept=*/*&Content-Type='
            props['license_type'] = 'com.widevine.alpha'
            props['stream_headers'] = headers
            url = self.med.OttieniWidevineAuthUrl(data['pid'])
            props['license_key'] = '{url}|{headers}|R{{SSM}}|'.format(url=url, headers=headers)

        headers = {'user-agent': self.ua}
        kodiutils.setResolvedUrl(data['url'], headers=headers, ins=is_helper.inputstream_addon,
                                 insdata=props)

    def main(self):
        # parameter values
        params = staticutils.getParams()
        if 'mode' in params:
            page = None
            if 'page' in params:
                try:
                    page = int(params['page'])
                except ValueError:
                    pass
            if params['mode'] == "tutto":
                if 'all' in params:
                    if 'letter' in params:
                        if params['letter'] == 'all':
                            self.elenco_tutto_tutti(None if params['all'] == 'true' else True, page)
                        else:
                            self.elenco_tutto_lettera(
                                None if params['all'] == 'true' else True, params['letter'], page)
                    else:
                        self.elenco_tutto_lettere(None if params['all'] == 'true' else True)
                else:
                    self.elenco_tutto_root()
            if params['mode'] == "fiction":
                if 'all' in params:
                    self.elenco_fiction_tutti(None if params['all'] == 'true' else True, page)
                else:
                    self.elenco_fiction_root()
            if params['mode'] == "sito":
                self.elenco_pagina_sito(params.get('id'), params.get('tipo'),
                                        params.get('url', ''), params.get('riserva'))
            if params['mode'] == "programmi":
                if 'all' in params:
                    self.elenco_programmi_tutti(None if params['all'] == 'true' else True, page)
                else:
                    self.elenco_programmi_root()
            if params['mode'] == "film":
                if 'all' in params:
                    self.elenco_film_tutti(None if params['all'] == 'true' else True, page)
                else:
                    self.elenco_film_root_v2()
            if params['mode'] == "kids":
                if 'all' in params:
                    self.elenco_kids_tutti(None if params['all'] == 'true' else True, page)
                else:
                    self.elenco_kids_root()
            if params['mode'] == "documentari":
                if 'all' in params:
                    self.elenco_documentari_tutti(None if params['all'] == 'true' else True, page)
                else:
                    self.elenco_documentari_root()
            if params['mode'] == "cerca":
                if 'type' in params:
                    if 'search' in params:
                        self.elenco_cerca_sezione(params['type'], params['search'], page)
                    else:
                        self.apri_ricerca(params['type'])
                else:
                    self.elenco_cerca_root()
            if params['mode'] == "sezione":
                self.elenco_sezione(params['id'])
            if params['mode'] == "sezioneV2":
                if 'pagina' in params:
                    self.elenco_contenuti_pagina(params['pagina'])
                elif 'id' in params:
                    self.elenco_sezioneV2_from_id(params['id'], page)
                else:
                    self.elenco_sezioneV2_from_code(params['code'], page)
            if params['mode'] == "programma":
                if 'series_id' in params:
                    self.elenco_stagioni_list(params['series_id'])
                elif 'season_id' in params:
                    start = int(params['start']) if 'start' in params else 1
                    self.elenco_episodi_stagione(params['season_id'], start,
                                                 params.get('tutti') == 'true',
                                                 params.get('gruppo'))
                elif 'sub_brand_id' in params:
                    if 'start' in params:
                        self.elenco_video_list(params['sub_brand_id'], int(params['start']))
                    else:
                        self.elenco_video_list(params['sub_brand_id'], 1)
                elif 'brand_id' in params:
                    self.elenco_sezioni_list(params['brand_id'])
            if params['mode'] == "video":
                if 'pid' in params:
                    self.riproduci_video(params['pid'])
                else:
                    self.riproduci_guid(params['guid'])
            if params['mode'] == "live":
                if 'id' in params:
                    self.riproduci_video(params['id'], True, params.get('guid'))
                else:
                    self.canali_live_play(params['guid'])
            if params['mode'] == "restart":
                self.riproduci_restart(params.get('url', ''), params.get('id'),
                                       params.get('guid'))
            if params['mode'] == "login_tv":
                self.accedi_con_codice_tv()
            if params['mode'] == "logout_tv":
                self.esci_codice_tv()
            if params['mode'] == "canali_live":
                self.canali_live_root()
            if params['mode'] == "guida_tv":
                if 'id' in params:
                    if 'week' in params:
                        self.guida_tv_canale_settimana(params['id'], int(params['week']))
                    elif 'day' in params:
                        self.guida_tv_canale_giorno(params['id'], int(params['day']))
                self.guida_tv_root()
        else:
            self.root()

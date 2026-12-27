# -*- coding: utf-8 -*-
import os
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

    def __analizza_elenco(self, progs, setcontent=False, titlewd=False):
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
                kodiutils.addListItem(infos["title"], args,
                                      videoInfo=infos, arts=arts, isFolder=False)
            elif 'tuningInstruction' in prog:
                data = {'mode': 'live'}
                if prog['tuningInstruction'] and not prog['mediasetstation$eventBased']:
                    vdata = prog['tuningInstruction']['urn:theplatform:tv:location:any']
                    for v in vdata:
                        data['id'] = v['releasePids'][0]
                    kodiutils.addListItem(prog["title"], data, videoInfo=infos,
                                          arts=arts, isFolder=False)
            elif 'mediasetprogram$subBrandId' in prog:
                kodiutils.addListItem(prog["description"],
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
                kodiutils.addListItem(
                    prog.get('mediasettvseason$displaySeason',
                             prog.get('title', infos['title'])),
                    args, videoInfo=infos, arts=arts)
            elif (prog.get('seriesId') and
                  str(prog.get('programtype', '')).lower() in ('serie', 'tvshow')):
                kodiutils.addListItem(
                    prog["title"],
                    {'mode': 'programma', 'series_id': prog['seriesId'],
                     'title': prog['title']},
                    videoInfo=infos, arts=arts)
            elif (prog.get('guid') and
                  str(prog.get('programtype', '')).lower() not in ('tvseason', 'tvshow')):
                kodiutils.addListItem(prog["title"],
                                      {'mode': 'video', 'pid': prog['guid']},
                                      videoInfo=infos, arts=arts, isFolder=False)
            elif 'seriesId' in prog:
                kodiutils.addListItem(prog["title"],
                                      {'mode': 'programma', 'series_id': prog['seriesId'],
                                       'title': prog['title']},
                                      videoInfo=infos, arts=arts)
            elif 'id_brand' in prog and prog['id_brand']:
                kodiutils.addListItem(prog["title"],
                                      {'mode': 'programma',
                                       'brand_id': prog['id_brand']},
                                      videoInfo=infos, arts=arts)
            else:
                kodiutils.addListItem(prog["title"],
                                      {'mode': 'programma',
                                       'brand_id': prog['mediasetprogram$brandId']},
                                      videoInfo=infos, arts=arts)

    def root(self):
        # kodiutils.addListItem(kodiutils.LANGUAGE(32101), {'mode': 'tutto'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32106), {'mode': 'programmi'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32102), {'mode': 'fiction'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32103), {'mode': 'film'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32104), {'mode': 'kids'})
        kodiutils.addListItem(kodiutils.LANGUAGE(32105), {'mode': 'documentari'})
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
            self.__analizza_elenco(els)
            kodiutils.endScript()

    def elenco_episodi_stagione(self, seasonId, start):
        if kodiutils.getSettingAsBool('sortmediaset'):
            sort = 'mediasetprogram$publishInfo_lastPublished|desc,tvSeasonEpisodeNumber|desc'
        else:
            sort = 'mediasetprogram$publishInfo_lastPublished|asc,tvSeasonEpisodeNumber|asc'
        els = self.med.OttieniVideoStagione(
            seasonId, sort=sort, erange=self.__imposta_range(start))
        self.__analizza_elenco(els, True)
        if els and len(els) == self.iperpage:
            kodiutils.addListItem(
                kodiutils.LANGUAGE(32130),
                {'mode': 'programma', 'season_id': seasonId,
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
                if chn['restartAllowed']:
                    if kodiutils.getSettingAsBool('splitlive'):
                        kodiutils.addListItem(chn['title'], {'mode': 'live',
                                                             'guid': prog['callSign']},
                                              videoInfo=chn['infos'], arts=chn['arts'])
                        continue
                    vid = self.__ottieni_vid_restart(prog['callSign'])
                    if vid:
                        kodiutils.addListItem(chn['title'], {'mode': 'video', 'pid': vid},
                                              videoInfo=chn['infos'], arts=chn['arts'],
                                              isFolder=False)
                        continue
                data = {'mode': 'live'}
                vdata = prog['tuningInstruction']['urn:theplatform:tv:location:any']
                for v in vdata:
                    data['id'] = v['releasePids'][0]
                kodiutils.addListItem(chn['title'], data,
                                      videoInfo=chn['infos'], arts=chn['arts'], isFolder=False)
        kodiutils.endScript()

    def __ottieni_vid_restart(self, guid):
        res = self.med.OttieniLiveStream(guid)
        if (res and
                'currentListing' in res[0] and
                res[0]['currentListing']['mediasetlisting$restartAllowed']):
            url = res[0]['currentListing']['restartUrl']
            return url.rpartition('/')[-1]
        return None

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
            vid = url.rpartition('/')[-1]
            kodiutils.addListItem(kodiutils.LANGUAGE(32138) + title, {'mode': 'video', 'pid': vid},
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

    def riproduci_video(self, pid, live=False):
        from inputstreamhelper import Helper  # pylint: disable=import-error
        kodiutils.log("Trying to get the video from pid" + pid)
        data = self.med.OttieniDatiVideo(pid, live)
        _info('video {}: {}'.format(pid, _descrivi_dati(data)))
        if (not live and not self.med.isLoggedIn and
                (not data or data.get('security') or data.get('exception'))):
            if not self.__effettua_login():
                kodiutils.setResolvedUrl(solved=False)
                return
            data = self.med.OttieniDatiVideo(pid)
            _info('video {} dopo il login: {}'.format(pid, _descrivi_dati(data)))
        if not data or not data.get('url'):
            messaggio = kodiutils.LANGUAGE(32136)
            if data and data.get('exception'):
                messaggio += ' ({})'.format(data['exception'])
            kodiutils.showOkDialog(kodiutils.LANGUAGE(32132), messaggio)
            kodiutils.setResolvedUrl(solved=False)
            return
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
                if 'id' in params:
                    self.elenco_sezioneV2_from_id(params['id'], page)
                else:
                    self.elenco_sezioneV2_from_code(params['code'], page)
            if params['mode'] == "programma":
                if 'series_id' in params:
                    self.elenco_stagioni_list(params['series_id'])
                elif 'season_id' in params:
                    start = int(params['start']) if 'start' in params else 1
                    self.elenco_episodi_stagione(params['season_id'], start)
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
                    self.riproduci_video(params['id'], True)
                else:
                    self.canali_live_play(params['guid'])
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

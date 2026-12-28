import json
import re
import xml.etree.ElementTree as ET
from uuid import uuid4
from phate89lib import rutils, staticutils  # pylint: disable=import-error
from resources.lib import sito
try:
    from urllib.parse import urlencode, quote
except ImportError:
    from urllib import urlencode, quote


class Mediaset(rutils.RUtils):

    USERAGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                 "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    APP_NAME = "web/mediasetplay-web"
    PLAYBACK_APP_NAME = "web//mediasetplay-web/1.10.0-b553368"
    TV_ACTION_URL = "https://services-ott-prod-fe.mediaset.net/ita/idm/v3.0/action"
    TV_LOGIN_PAGE = "https://mediasetinfinity.mediaset.it/tv"
    GRAPHQL_URL = "https://mediasetplay.api-graph.mediaset.it/"
    GRAPHQL_SEARCH_HASH = "0cbec614877306e7f2814d2c16163d510c8fc87f1677bc34f95f4f55dc027dce"

    def __init__(self):
        self.__clientId = str(uuid4())
        self.__UID = ''
        self.__UIDSignature = ''
        self.__signatureTimestamp = ''
        self.__idToken = ''
        self.__sid = ''
        self.__beToken = ''
        self.__caToken = ''
        self.__adminBeToken = ''
        self.__account = {}
        self.__persona = {}
        self.isLoggedIn = False
        self.lastLoginError = ''
        self.lastLoginDetail = ''
        self.apigw = ''
        self.cts = ''
        self.__tracecid = ''
        self.__cwid = ''
        self.anonymousLogin()
        self.uxReferenceMapping = {
            'CWDOCUBIOSTORIE': 'documentariBioStoria',
            'CWDOCUINCHIESTE': 'documentariInchiesta',
            'CWDOCUMOSTRECENT': 'mostRecentDocumentariFep',
            'CWDOCUNATURANIMALI': 'documentariNatura',
            'CWDOCUSCIENZATECH': 'documentariScienza',
            'CWDOCUSPAZIO': 'documentariSpazio',
            'CWDOCUTOPVIEWED': 'stagioniDocumentari',
            'CWENABLERKIDS': 'stagioniKids',
            'CWFICTIONADVENTURE': 'stagioniFictionAvventura',
            'CWFICTIONBIOGRAPHICAL': 'stagioniFictionBiografico',
            'CWFICTIONCOMEDY': 'stagioniFictionCommedia',
            'CWFICTIONDRAMATIC': 'stagioniFictionDrammatico',
            'CWFICTIONPOLICE': 'stagioniFictionPoliziesco',
            'CWFICTIONSENTIMENTAL': 'stagioniFictionSentimentale',
            'CWFICTIONSITCOM': 'stagioniFictionSitCom',
            'CWFICTIONSOAP': 'mostRecentSoapOpera',
            'CWFILMACTION': 'filmAzioneThrillerAvventura',
            'CWFILMCLASSIC': 'filmClassici',
            'CWFILMCOMEDY': 'filmCommedia',
            'CWFILMDOCU': 'filmDocumentario',
            'CWFILMDRAMATIC': 'filmDrammatico',
            'CWFILMSENTIMENTAL': 'filmSentimentale',
            'CWFILMTOPVIEWED': 'filmPiuVisti24H',
            'CWHOMEBRANDS': 'personToContentHomepage',
            'CWHOMEFICTIONNOWELITE': 'stagioniFictionSerieTvSezione',
            'CWHOMEFICTIONNOWPOP': 'stagioniFictionSerieTvHomepage',
            'CWHOMEPROGTVNOW': 'personToContentHomepage',
            'CWKIDSBOINGFORYOU': 'kidsBoing',
            'CWKIDSCARTOONITO': 'kidsCartoonito',
            'CWKIDSMEDIASETBRAND': 'kidsMediaset',
            'CWPROGTVDAY': 'stagioniDaytime',
            'CWPROGTVMAGAZINE': 'stagioniCucinaLifestyle',
            'CWPROGTVPRIME': 'stagioniPrimaSerata',
            'CWPROGTVSPORT': 'mostRecentSport',
            'CWPROGTVTALENT': 'stagioniReality',
            'CWPROGTVTALK': 'stagioniTalk',
            'CWPROGTVTG': 'mostRecentTg',
            'CWPROGTVTOPVIEWED': 'programmiTvClip24H',
            'CWPROGTVVARIETY': 'stagioniVarieta',
            'CWSEARCHBRAND': 'searchStagioni',
            'CWSEARCHCLIP': 'searchClip',
            'CWSEARCHEPISODE': 'searchEpisodi',
            'CWSEARCHMOVIE': 'searchMovie',
            'CWSIMILARDOCUMENTARI': 'similarDocumentari',
            'CWSIMILARFICTION': 'similarSerieTvFiction',
            'CWSIMILARFILM': 'similarCinema',
            'CWSIMILARINFORMAZIONE': 'similarInformazione',
            'CWSIMILARINTRATTENIMENTO': 'similarIntrattenimento',
            'CWSIMILARKIDS': 'similarCartoni',
            'CWSIMILARSERIETV': 'similarSerieTvFiction',
            'CWSIMILARSPORT': 'similarSport',
            'CWSIMILARTG': 'similarTg',
            'CWTOPSEARCHBRAND': 'defaultSearchStagioni',
            'CWTOPSEARCHCLIP': 'defaultSearchVideo',
            'CWTOPVIEWEDDAY': 'piuVisti24H',
            'documentariBioStoria': 'documentariBioStoria',
            'documentariInchiesta': 'documentariInchiesta',
            'documentariNatura': 'documentariNatura',
            'documentariScienza': 'documentariScienza',
            'documentariSpazio': 'documentariSpazio',
            'filmAzioneThrillerAvventura': 'filmAzioneThrillerAvventura',
            'filmClassici': 'filmClassici',
            'filmCommedia': 'filmCommedia',
            'filmDocumentario': 'filmDocumentario',
            'filmDrammatico': 'filmDrammatico',
            'filmPiuVisti24H': 'filmPiuVisti24H',
            'filmSentimentale': 'filmSentimentale',
            'kidsBoing': 'kidsBoing',
            'kidsCartoonito': 'kidsCartoonito',
            'kidsMediaset': 'kidsMediaset',
            'mostRecentDocumentariFep': 'mostRecentDocumentariFep',
            'mostRecentSoapOpera': 'mostRecentSoapOpera',
            'mostRecentSport': 'mostRecentSport',
            'mostRecentTg': 'mostRecentTg',
            'personToContentFilm': 'personToContentFilm',
            'personToContentHomepage': 'personToContentHomepage',
            'piuVisti24H': 'piuVisti24H',
            'programmiTvClip24H': 'programmiTvClip24H',
            'similarCartoni': 'similarCartoni',
            'similarCinema': 'similarCinema',
            'similarDocumentari': 'similarDocumentari',
            'similarInformazione': 'similarInformazione',
            'similarIntrattenimento': 'similarIntrattenimento',
            'similarSerieTvFiction': 'similarSerieTvFiction',
            'similarSport': 'similarSport',
            'similarTg': 'similarTg',
            'stagioniCucinaLifestyle': 'stagioniCucinaLifestyle',
            'stagioniDaytime': 'stagioniDaytime',
            'stagioniDocumentari': 'stagioniDocumentari',
            'stagioniFictionAvventura': 'stagioniFictionAvventura',
            'stagioniFictionBiografico': 'stagioniFictionBiografico',
            'stagioniFictionCommedia': 'stagioniFictionCommedia',
            'stagioniFictionDrammatico': 'stagioniFictionDrammatico',
            'stagioniFictionPoliziesco': 'stagioniFictionPoliziesco',
            'stagioniFictionSentimentale': 'stagioniFictionSentimentale',
            'stagioniFictionSerieTvHomepage': 'stagioniFictionSerieTvHomepage',
            'stagioniFictionSerieTvSezione': 'stagioniFictionSerieTvSezione',
            'stagioniFictionSitCom': 'stagioniFictionSitCom',
            'stagioniKids': 'stagioniKids',
            'stagioniPrimaSerata': 'stagioniPrimaSerata',
            'stagioniProgrammiTv': 'stagioniProgrammiTv',
            'stagioniReality': 'stagioniReality',
            'stagioniTalk': 'stagioniTalk',
            'stagioniVarieta': 'stagioniVarieta'
        }
        rutils.RUtils.__init__(self)

    def __getAPISession(self):
        res = self.createRequest(
            "https://api.one.accedo.tv/session?appKey=59ad346f1de1c4000dfd09c5&uuid=sdd")
        self.setHeader('x-session', res.json()['sessionKey'])

    def anonymousLogin(self):
        return self.__getAPIKeys()

    def __getAPIKeys(self, login=False):
        if login:
            self.isLoggedIn = False
            data = {
                'appName': self.APP_NAME,
                'gt': self.__idToken,
                'client_id': self.__clientId,
                'include': 'personas,adminBeToken',
            }
            url = 'https://api-ott-prod-fe.mediaset.net/PROD/play/idm/account/login/v2.0'
        else:
            self.isLoggedIn = False
            data = {'client_id': self.__clientId, 'appName': self.APP_NAME}
            url = "https://api-ott-prod-fe.mediaset.net/PROD/play/idm/anonymous/login/v2.0"
        self.setHeader('Authorization', '')
        res = self.SESSION.post(url, json=data)
        if not res.ok:
            self.log('Mediaset login failed with HTTP status {}'.format(res.status_code), 4)
            self.lastLoginDetail = 'idm login{}: HTTP {}'.format(' account' if login else '', res.status_code)
            return False
        jsn = res.json()
        if not jsn.get('isOk'):
            self.log('Mediaset login response did not contain a valid session', 4)
            self.lastLoginDetail = 'idm login{}: isOk=false {}'.format(' account' if login else '', str(jsn.get('errors') or jsn.get('error') or '')[:200])
            return False

        response = jsn.get('response', {})
        if login:
            self.__sid = response.get('sid', '')
            self.__caToken = response.get('caToken', '')
            self.__adminBeToken = response.get('adminBeToken', '')
            self.__account = response.get('account', {})
            if not self.__sid or not self.__caToken or not self.__account:
                self.log('Mediaset account login returned incomplete session data', 4)
                self.lastLoginDetail = 'idm login account: sessione incompleta'
                return False
        else:
            self.__sid = response.get('sid', '')
            self.__beToken = response.get('beToken', '')
            if not self.__sid or not self.__beToken:
                self.log('Mediaset anonymous login returned an incomplete session', 4)
                return False
            self.setHeader('Authorization', 'Bearer ' + self.__beToken)
            self.setHeader('User-Agent', self.USERAGENT)
            self.setHeader('Origin', 'https://mediasetinfinity.mediaset.it')
            self.setHeader('Referer', 'https://mediasetinfinity.mediaset.it/')
        self.log('Retrieved keys successfully', 4)
        return True

    def __loginPersona(self):
        personas = self.__account.get('personas', [])
        default_id = (self.__account.get('accountSettings') or {}).get('default')
        default_key = str(default_id or '').rsplit('/', 1)[-1]
        persona = next((p for p in personas if p.get('id') == default_id or
                        (default_key and str(p.get('id', '')).rsplit('/', 1)[-1] == default_key)),
                       None)
        if not persona and personas:
            persona = personas[0]
        if not persona:
            self.log('Mediaset account does not contain a selectable profile', 4)
            self.lastLoginDetail = 'persona: nessun profilo'
            return False

        url = ('https://api-ott-prod-fe.mediaset.net/PROD/play/'
               'idm/persona/login/v2.0?sid={}'.format(self.__sid))
        response = self.SESSION.post(url, json={
            'caToken': self.__caToken,
            'id': persona.get('id', ''),
        })
        if not response.ok:
            self.log('Mediaset profile login failed with HTTP status {}'.format(
                response.status_code), 4)
            self.lastLoginDetail = 'persona login: HTTP {}'.format(response.status_code)
            return False
        data = response.json()
        if not data.get('isOk') or not (data.get('response') or {}).get('beToken'):
            self.log('Mediaset profile login did not return a valid session', 4)
            self.lastLoginDetail = 'persona login: sessione non valida'
            return False

        self.__beToken = data['response']['beToken']
        self.__persona = persona
        self.isLoggedIn = True
        self.setHeader('Authorization', 'Bearer ' + self.__beToken)
        return True

    # ---- accesso con codice TV (come le app per Smart TV) ----
    def __tvPost(self, step, payload):
        jsn = {}
        for headers in ({'Authorization': None}, {}):
            try:
                res = self.SESSION.post('{}/{}'.format(self.TV_ACTION_URL, step),
                                        json=payload, headers=headers)
                jsn = res.json()
            except Exception as exc:  # pylint: disable=broad-except
                self.lastLoginDetail = 'tv {}: {}'.format(step, type(exc).__name__)
                continue
            if jsn.get('isOk') or (jsn.get('response') or {}):
                return jsn
            self.lastLoginDetail = 'tv {}: {}'.format(
                step, str(jsn.get('error') or jsn)[:200])
        return jsn

    def tvCodeCreate(self):
        """Chiede a Mediaset un codice da confermare su mediasetinfinity.mediaset.it/tv.
        Restituisce dict con action_pin, action_id, action_ttl oppure None."""
        info = {"msg": "Accedi", "stepCurrent": "1", "stepTotal": "1",
                "appName": self.PLAYBACK_APP_NAME}
        jsn = self.__tvPost('create', {
            "action_name": "LOGIN",
            "action_url": self.TV_LOGIN_PAGE + "?pin={action_pin}",
            "action_data": {"client_id": self.__clientId, "appName": self.PLAYBACK_APP_NAME},
            "action_info": info,
        })
        act = jsn.get('response') or {}
        if act.get('action_pin') and act.get('action_id'):
            return act
        if not self.lastLoginDetail:
            self.lastLoginDetail = 'tv create: risposta inattesa {}'.format(str(jsn)[:200])
        return None

    def tvCodeCheck(self, action_id):
        """None finche' il codice non e' confermato; poi la risposta completa."""
        jsn = self.__tvPost('pair', {"action_id": action_id})
        progress = jsn.get('response') or {}
        return progress if progress.get('action_complete') else None

    def loginWithTvResult(self, progress):
        login = (progress.get('action_result') or {}).get('login') or {}
        return self.loginWithCaToken(login.get('caToken'), login.get('account'))

    def loginWithCaToken(self, ca_token, account):
        """Login con la sessione salvata dall'accesso con codice TV (caToken + account)."""
        self.lastLoginError = ''
        if not ca_token or not account:
            self.lastLoginError = 'tv'
            self.lastLoginDetail = 'sessione TV incompleta'
            return False
        self.__caToken = ca_token
        self.__account = account
        if not self.__loginPersona():
            self.lastLoginError = 'tv'
            self.anonymousLogin()
            return False
        return True

    def getTvSession(self):
        return {'caToken': self.__caToken, 'account': self.__account}

    def __getThePlatformJson(self, url):
        return self.getJson(url, headers={'Authorization': None})

    def __getEntriesFromUrl(self, url, args=None):
        data = self.__getThePlatformJson(self.__create_url(url, args))
        if data and 'entries' in data:
            return data['entries']
        return data

    def __getElsFromUrl(self, url):
        res = None
        hasMore = False
        data = self.getJson(url)
        if data and 'isOk' in data and data['isOk']:
            if 'response' in data:
                if 'hasMore' in data['response']:
                    hasMore = data['response']['hasMore']
                if 'entries' in data['response']:
                    res = data['response']['entries']
                else:
                    res = data['response']
            elif 'entries' in data:
                res = data['entries']
        return res, hasMore

    def __getElsFromUrlV2(self, url):
        res = None
        hasMore = False
        data = self.getJson(url)
        if data and 'isOk' in data and data['isOk']:
            if 'response' in data and 'pagination' in data['response']:
                if 'hasNextPage' in data['response']['pagination']:
                    hasMore = data['response']['pagination']['hasNextPage']
                if 'blocks' in data['response']:
                    res = []
                    for b in data['response']['blocks']:
                        if 'items' in b:
                            res.extend(b['items'])
                    for entry in res:
                        if (isinstance(entry, dict) and
                                str(entry.get('programtype', '')).lower() == 'serie'):
                            entry['seriesId'] = entry.get('seriesId') or entry.get('guid')
                else:
                    res = None
        return res, hasMore

    def __getCatsFromUrlV2(self, url, tmpid):
        res = None
        hasMore = False
        data = self.getJson(url)
        if data and 'isOk' in data and data['isOk']:
            if 'response' in data and 'pagination' in data['response']:
                if 'hasNextPage' in data['response']['pagination']:
                    hasMore = data['response']['pagination']['hasNextPage']
                if 'blocks' in data['response']:
                    res = []
                    for b in data['response']['blocks']:
                        if 'title' in b:
                            if '_viewAll' in b:
                                res.append({'id': b['_viewAll'], 'title': b['title']})
                            else:
                                res.append({'code': tmpid, 'title': b['title']})
                else:
                    res = None
        return res, hasMore

    def __getsectionsFromEntryID(self, eid):
        sections = {
            "5acfc8011de1c4000b6ec953": [
                ("Programmi TV", "CWHOMEPROGTVNOW"),
                ("Daytime", "CWPROGTVDAY"),
                ("Cucina e lifestyle", "CWPROGTVMAGAZINE"),
                ("Prima serata", "CWPROGTVPRIME"),
                ("Sport", "CWPROGTVSPORT"),
                ("Talent e reality", "CWPROGTVTALENT"),
                ("Talk", "CWPROGTVTALK"),
                ("Telegiornali", "CWPROGTVTG"),
                ("Varietà", "CWPROGTVVARIETY"),
            ],
            "5acfcb3c23eec6000d64a6a4": [
                ("Avventura", "CWFICTIONADVENTURE"),
                ("Biografico", "CWFICTIONBIOGRAPHICAL"),
                ("Commedia", "CWFICTIONCOMEDY"),
                ("Drammatico", "CWFICTIONDRAMATIC"),
                ("Poliziesco", "CWFICTIONPOLICE"),
                ("Sentimentale", "CWFICTIONSENTIMENTAL"),
                ("Sit-com", "CWFICTIONSITCOM"),
                ("Soap opera", "CWFICTIONSOAP"),
            ],
            "60939f971de1c400174817cb": [
                ("Azione, thriller e avventura", "CWFILMACTION"),
                ("Classici", "CWFILMCLASSIC"),
                ("Commedia", "CWFILMCOMEDY"),
                ("Documentari", "CWFILMDOCU"),
                ("Drammatico", "CWFILMDRAMATIC"),
                ("Sentimentale", "CWFILMSENTIMENTAL"),
            ],
            "5acfcb8323eec6000d64a6b3": [
                ("Boing", "CWKIDSBOINGFORYOU"),
                ("Cartoonito", "CWKIDSCARTOONITO"),
                ("Bambini", "CWKIDSMEDIASETBRAND"),
            ],
            "5bfd17c423eec6001aec49f9": [
                ("Biografie e storia", "CWDOCUBIOSTORIE"),
                ("Inchieste", "CWDOCUINCHIESTE"),
                ("Natura e animali", "CWDOCUNATURANIMALI"),
                ("Scienza e tecnologia", "CWDOCUSCIENZATECH"),
                ("Spazio", "CWDOCUSPAZIO"),
            ],
        }
        return [{'title': title, 'uxReference': reference}
                for title, reference in sections.get(eid, [])]

    def __createRecoUrl(self, uxreference='', shortid='', pageels=24, page=1):
        args = {
            'uxReference': uxreference,
            'shortId': shortid,
            'query': '',
            'params': '',
            'contentId': '',
            'sid': self.__sid,
            'property': 'play',
            'tenant': 'play-prod-v2',
            'deviceId': self.__clientId,
            'sessionId': self.__sid,
            'page': page or 1,
            'hitsPerPage': pageels,
        }
        account_type = 'anonymous'
        if self.isLoggedIn:
            account_type = 'account'
            args['userId'] = self.__account['name']
            args['personaShortId'] = self.__persona.get('shortId', '')
        return ('https://api-ott-prod-fe.mediaset.net/PROD/play/reco/{}/v2.0?'.format(
            account_type) + urlencode(args))

    def __createMediasetUrl(self, base, pageels=None, page=None, args=None, passkeys=True):
        if args is None:
            args = {}
        if pageels and 'hitsPerPage' not in args:
            args['hitsPerPage'] = pageels
        if page and 'page' not in args:
            args['page'] = str(page)
        if 'page' not in args and 'hitsPerPage' in args:
            args['page'] = '1'
        if passkeys and self.__tracecid:
            args['traceCid'] = self.__tracecid
        if passkeys and self.__cwid:
            args['cwId'] = self.__cwid
        return self.__create_url(base, args)

    def __create_url(self, url, args=None):
        if args is None:
            return url
        if url.endswith('?'):
            return url + urlencode(args)
        return url + '?' + urlencode(args)

    def __createAZUrl(self, categories=None, query=None, inonda=None, pageels=100, page=None):
        args = {"query": query if query else "*:*"}

        if categories is not None:
            args["categories"] = ",".join(categories)
        if inonda is not None:
            args["inOnda"] = str(inonda).lower()
        return self.__createMediasetUrl(
            "https://api-ott-prod-fe.mediaset.net/PROD/play/rec/azlisting/v1.0?",
            pageels, page, args)

    def OttieniTutto(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the full program list', 4)
        url = self.__createAZUrl(inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniTuttoLettera(self, lettera, inonda=None, pageels=100, page=None):
        self.log('Trying to get the full program list with letter {}'.format(lettera), 4)
        if lettera == '#':
            query = '-(TitleFullSearch:{A TO *})'
        else:
            query = 'TitleFullSearch:' + lettera + '*'
        url = self.__createAZUrl(query=query, inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniTuttiProgrammi(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the tv program list', 4)
        url = self.__createAZUrl(["Programmi Tv"], inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniTutteFiction(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the fiction list', 4)
        url = self.__createAZUrl(["Fiction"], inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniCategorieProgrammi(self):
        self.log('Trying to get the programs sections list', 4)
        return self.__getsectionsFromEntryID("5acfc8011de1c4000b6ec953")

    def OttieniGeneriFiction(self):
        self.log('Trying to get the fiction sections list', 4)
        return self.__getsectionsFromEntryID("5acfcb3c23eec6000d64a6a4")

    def OttieniFilm(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the movie list', 4)
        url = self.__createAZUrl(["Cinema"], inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniGeneriFilm(self):
        self.log('Trying to get the movie sections list', 4)
        return self.__getsectionsFromEntryID("60939f971de1c400174817cb")

    def OttieniFilmPerTipo(self, catcode, pageels=24, page=1):
        self.log('Trying to get the movie list', 4)
        return self.__getElsFromUrlV2(
            self.__createRecoUrl(uxreference=catcode, pageels=pageels, page=page))

    def OttieniFilmPerId(self, id, pageels=10, page=1):
        self.log('Trying to get the movie list', 4)
        return self.__getElsFromUrlV2(
            self.__createRecoUrl(shortid=id, pageels=pageels, page=page))

    def __OttieniBlocchi(self, catcode, pageels=15, page=1):
        self.log('Trying to get the movie categories list', 4)
        url = self.__createRecoUrl(uxreference=catcode, pageels=pageels, page=page)
        return self.__getCatsFromUrlV2(url, catcode)

    def OttieniPaginaSito(self, percorso):
        """Testo dati di una pagina del sito (per leggere menu e blocchi)."""
        url = sito.SITO + percorso
        try:
            res = self.SESSION.get(url, timeout=20, headers={
                'Authorization': None,
                'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                               '(KHTML, like Gecko) Chrome/131.0 Safari/537.36'),
                'Accept': 'text/html,application/xhtml+xml',
                'Accept-Language': 'it-IT,it;q=0.9'})
        except Exception as err:  # pylint: disable=broad-except
            self.log('Site page {} not available: {}'.format(percorso, type(err).__name__), 1)
            return ''
        if not res.ok:
            self.log('Site page {} returned HTTP {}'.format(percorso, res.status_code), 1)
            return ''
        return sito.testo_pagina(res.text)

    def OttieniCatalogoSito(self):
        return sito.catalogo(self.OttieniPaginaSito('/programmitv'))

    def OttieniBlocchiPaginaSito(self, percorso):
        testo = self.OttieniPaginaSito(percorso)
        res = sito.blocchi(testo)
        liste = [b for b in res if b[0] == 'lista']
        self.log('Site page {}: {} blocks, {} sources, {} linked by name'.format(
            percorso, len(liste), len(sito.ux_pagina(testo)),
            len([b for b in liste if b[3]])), 1)
        return res

    def OttieniInfoPaginaSito(self, percorso):
        """(uxReference usate, contenuti mostrati) di una pagina del sito."""
        if not percorso:
            return [], []
        testo = self.OttieniPaginaSito(percorso)
        uxs = [ux for ux in sito.ux_pagina(testo) if not ux.startswith('multipleBlock')]
        return uxs, sito.contenuti(testo)

    def OttieniContenutiPaginaSito(self, percorso):
        return sito.contenuti(self.OttieniPaginaSito(percorso)) if percorso else []

    def OttieniBlocchiUx(self, uxreference):
        cats, _ = self.__OttieniBlocchi(uxreference, pageels=15)
        return cats or []

    def OttieniBlocchiFilm(self):
        catcodes24 = ["filmPiuVisti24H", "filmUltimiArrivi",
                      "tvodPiuNoleggiati", "chnlsMovieMostRecentParamsChannel"]
        catcodes15 = ["filmClustering", "multipleBlockFilm"]
        cats = []
        for catcode in catcodes24:
            catl, _ = self.__OttieniBlocchi(catcode, pageels=24)
            if catl:
                cats.extend(catl)
        for catcode in catcodes15:
            catl, _ = self.__OttieniBlocchi(catcode, pageels=15)
            if catl:
                cats.extend(catl)
        return cats

    def OttieniKids(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the kids list', 4)
        url = self.__createAZUrl(["Kids"], inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniGeneriKids(self):
        self.log('Trying to get the kids sections list', 4)
        return self.__getsectionsFromEntryID("5acfcb8323eec6000d64a6b3")

    def OttieniDocumentari(self, inonda=None, pageels=100, page=None):
        self.log('Trying to get the movie list', 4)
        url = self.__createAZUrl(["Documentari"], inonda=inonda, pageels=pageels, page=page)
        return self.__getElsFromUrl(url)

    def OttieniGeneriDocumentari(self):
        self.log('Trying to get the movie sections list', 4)
        return self.__getsectionsFromEntryID("5bfd17c423eec6001aec49f9")

    def OttieniProgrammiGenere(self, gid, pageels=100, page=None):
        self.log('Trying to get the programs from section id ' + gid, 4)
        uxreference = self.uxReferenceMapping[gid]
        url = self.__createRecoUrl(
            uxreference=uxreference, pageels=pageels, page=page or 1)
        entries, hasMore = self.__getElsFromUrlV2(url)
        if entries is not None:
            for entry in entries:
                if str(entry.get('programtype', '')).lower() == 'serie':
                    entry['seriesId'] = entry.get('seriesId') or entry.get('guid')
            if (uxreference == 'personToContentHomepage' and pageels > 0 and
                    len(entries) >= pageels):
                hasMore = True
        return entries, hasMore

    def OttieniStagioni(self, seriesId, sort=None, erange=None):
        self.log('Trying to get the seasons from series id {}'.format(seriesId), 4)
        if not seriesId:
            return []
        if not seriesId.startswith('http'):
            seriesId = ('http://data.entertainment.tv.theplatform.eu/entertainment/'
                        'data/Program/guid/2702976343/{}').format(seriesId)
        url = ('https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/'
               'mediaset-prod-tv-seasons-v2?')
        args = {'bySeriesId': seriesId}
        if sort:
            args['sort'] = sort
        if erange:
            args['range'] = erange
        return self.__getEntriesFromUrl(url, args)

    def OttieniVideoStagione(self, seasonId, sort=None, erange=None):
        self.log('Trying to get the videos from season {}'.format(seasonId), 4)
        url = ('https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/'
               'mediaset-prod-all-programs-v2?')
        args = {'byTvSeasonId': seasonId}
        if sort:
            args['sort'] = sort
        if erange:
            args['range'] = erange
        return self.__getEntriesFromUrl(url, args)

    def OttieniSezioniProgramma(self, brandId, sort=None, erange=None):
        self.log('Trying to get the sections from brand id {}'.format(brandId), 4)
        url = 'https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-all-brands?'
        args = {'byCustomValue': '{{brandId}}{{{brandId}}}'.format(brandId=brandId)}
        if sort:
            args['sort'] = sort
        if erange:
            args['range'] = erange
        return self.__getEntriesFromUrl(url, args)

    def OttieniVideoSezione(self, subBrandId, sort=None, erange=None):
        self.log('Trying to get the videos from section {}'.format(subBrandId), 4)
        url = 'https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-all-programs'
        args = {'byCustomValue': '{{subBrandId}}{{{subBrandId}}}'.format(subBrandId=subBrandId)}
        if sort:
            args['sort'] = sort
        if erange:
            args['range'] = erange
        return self.__getEntriesFromUrl(url, args)

    def OttieniCanaliLive(self, sort=None, erange=None):
        self.log('Trying to get the live channels list', 4)
        url = ('https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/'
               'mediaset-prod-all-stations-v2?')
        args = {}
        if sort:
            args['sort'] = sort
        if erange:
            args['range'] = erange
        return self.__getEntriesFromUrl(url, args)

    def Cerca(self, query, section=None, pageels=100, page=None):
        variables = {
            'after': None,
            'first': min(pageels, 24),
            'property': 'search',
            'query': query,
            'uxReference': 'main',
            'variant': None,
        }
        extensions = {
            'persistedQuery': {
                'version': 1,
                'sha256Hash': self.GRAPHQL_SEARCH_HASH,
            }
        }
        headers = {
            'x-m-platform': 'WEB',
            'x-m-property': 'MPLAY',
            'x-m-app-version': '1.3.0-h1',
            'User-Agent': self.USERAGENT,
            'Referer': 'https://mediasetinfinity.mediaset.it/',
        }
        url = self.__create_url(self.GRAPHQL_URL, {
            'extensions': json.dumps(extensions, separators=(',', ':')),
            'variables': json.dumps(variables, separators=(',', ':')),
        })
        response = self.SESSION.get(url, headers=headers)
        if not response.ok:
            self.log('Mediaset search failed with HTTP status {}'.format(response.status_code), 4)
            return None, False
        data = response.json()
        if data.get('errors'):
            self.log('Mediaset search returned a GraphQL error', 4)
            return None, False

        cards = []
        seen = set()

        def gather_cards(value):
            if isinstance(value, dict):
                if value.get('__typename') in ('SeriesItem', 'VideoItem') and value.get('guid'):
                    if value['guid'] not in seen:
                        seen.add(value['guid'])
                        cards.append(value)
                for child in value.values():
                    gather_cards(child)
            elif isinstance(value, list):
                for child in value:
                    gather_cards(child)

        gather_cards(data.get('data', {}))
        programs = []
        for card in cards:
            title = card.get('cardTitle')
            if not title:
                continue
            is_series = card.get('__typename') == 'SeriesItem'
            is_movie = (card.get('editorialType') or '').lower() == 'movie'
            if section == 'CWSEARCHBRAND' and not is_series:
                continue
            if section == 'CWSEARCHMOVIE' and not is_movie:
                continue
            if section in ('CWSEARCHCLIP', 'CWSEARCHEPISODE') and is_series:
                continue
            if is_series:
                programs.append({
                    'title': title,
                    'seriesId': card['guid'],
                    'description': card.get('cardText', ''),
                })
            else:
                programs.append({
                    'title': title,
                    'guid': card['guid'],
                    'programType': 'movie' if is_movie else 'episode',
                    'description': card.get('cardText', ''),
                    'media': [{'pid': card['guid']}],
                })
        return programs, False

    def OttieniGuidaTV(self, chid, start, finish):
        self.log(('Trying to get the tv guide from {} channel '
                  'starting {} finishing {}').format(chid, str(start), str(finish)), 4)
        args = {'byCallSign': chid, 'byListingTime': '{s}~{f}'.format(s=str(start), f=str(finish))}
        url = ('https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/'
               'mediaset-prod-all-listings-v2?')
        res = self.__getEntriesFromUrl(url, args)
        if not isinstance(res, list):
            self.log('Mediaset TV guide request did not return listing data', 4)
            return {}
        return res[0] if res else {}

    def OttieniProgrammiLive(self, sort=None):
        self.log('Trying to get the live programs', 4)
        now = staticutils.get_timestamp()
        args = {'byListingTime': '{s}~{f}'.format(s=str(now - 1001), f=str(now))}
        if sort:
            args['sort'] = sort
        url = self.__createMediasetUrl(
            "https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-all-listings-v2?",
            pageels=None, page=None, args=args, passkeys=False)
        return self.__getEntriesFromUrl(url)

    def OttieniLiveStream(self, guid):
        self.log('Trying to get live and rewind channel program of id {}'.format(guid), 4)
        url = 'https://static3.mediasetplay.mediaset.it/apigw/nownext/{}.json'.format(guid)
        data = self.getJson(url)
        if not isinstance(data, dict) or not data.get('isOk'):
            self.log('Mediaset live channel request did not return valid data', 4)
            return []
        response = data.get('response')
        if not isinstance(response, dict):
            self.log('Mediaset live channel response did not contain station data', 4)
            return []
        stations = response.get('stations', {})
        if isinstance(stations, dict):
            station = next(iter(stations.values()), None)
        elif isinstance(stations, list):
            station = next(iter(stations), None)
        else:
            station = None
        if not isinstance(station, dict):
            self.log('Mediaset live channel response did not contain station data', 4)
            return []
        result = station.copy()
        for key in ('currentListing', 'nextListing', 'publicUrl'):
            if key in response:
                result[key] = response[key]
        return [result]

    def OttieniInfoDaGuid(self, guid):
        self.log('Trying to get info from guid ' + guid, 4)
        url = ('https://feed.entertainment.tv.theplatform.eu/f/PR1GhC/mediaset-prod-all-programs/'
               'guid/-/{guid}').format(guid=guid)
        data = self.__getThePlatformJson(url)
        if data and 'isException' not in data:
            return data
        return False

    def OttieniDatiVideo(self, pid, live=False, url=None):
        self.log('Trying to get video data from pid ' + str(pid), 4)
        if pid and str(pid).endswith('-restart'):
            live = True
        if not live and not url:
            payload = {
                'contentId': pid,
                'streamType': 'VOD',
                'delivery': 'Streaming',
                'createDevice': True,
                'overrideAppName': self.PLAYBACK_APP_NAME,
            }
            # il sito usa playback v3.0 su services-ott-prod-fe; la v2.0 resta come ripiego
            data = {}
            selector = None
            for url in ('https://services-ott-prod-fe.mediaset.net/ita/playback/v3.0/'
                        'check?sid={}'.format(self.__sid),
                        'https://api-ott-prod-fe.mediaset.net/PROD/play/'
                        'playback/check/v2.0?sid={}'.format(self.__sid)):
                try:
                    response = self.SESSION.post(url, json=payload)
                except Exception:  # pylint: disable=broad-except
                    continue
                if not response.ok:
                    self.log('Playback request failed with HTTP status {}'.format(
                        response.status_code), 4)
                    continue
                try:
                    data = response.json()
                except ValueError:
                    continue
                selector = (data.get('response') or {}).get('mediaSelector')
                if data.get('isOk') and selector and selector.get('url'):
                    self.lastPlaybackService = data.get('service') or url
                    break
            if not data.get('isOk') or not selector or not selector.get('url'):
                self.log('Playback request did not return a playable media selector', 4)
                return None

            stream_args = {
                key: selector[key]
                for key in ('format', 'formats', 'assetTypes', 'balance',
                            'auto', 'tracking', 'delivery', 'publicUrl')
                if key in selector
            }
            stream_args['auth'] = self.__beToken
            stream_url = selector['url'] + '?' + urlencode(stream_args)
            stream_format = selector.get('format') or selector.get('formats', '').split(',')[0]
            asset_types = str(selector.get('assetTypes') or '').lower()
            result = {
                'url': stream_url,
                'pid': selector['url'].rstrip('/').rsplit('/', 1)[-1],
                'type': ('video/mp4' if stream_format == 'MPEG4' else
                         'application/vnd.apple.mpegurl' if stream_format == 'M3U' else
                         'application/dash+xml'),
                'security': 'widevine' in asset_types,
            }
            if stream_format == 'MPEG4':
                return result

            # theplatform rifiuta l'header 'Authorization: Bearer' della sessione Mediaset
            # ("Authorization type is not 'Basic'"): il token va solo nel parametro auth
            media_response = self.SESSION.get(selector['url'], params=stream_args,
                                              headers={'Authorization': None})
            if not media_response.ok:
                self.log('Media selector request failed with HTTP status {}'.format(
                    media_response.status_code), 4)
                return None
            try:
                root = ET.fromstring(media_response.content)
            except ET.ParseError:
                self.log('Media selector did not return a valid SMIL document', 4)
                return None

            def local(node):
                return node.tag.rsplit('}', 1)[-1]

            def param(node, name):
                return next((n.attrib.get('value', '') for n in node.iter()
                             if local(n) == 'param' and n.attrib.get('name') == name), None)

            ref = next((n for n in root.iter() if local(n) == 'ref'), None)
            if ref is None:
                self.log('Media selector SMIL did not contain a stream reference', 4)
                return None
            exception = param(ref, 'exception')
            if exception:
                # es. contenuto riservato agli utenti registrati, geoblocco, ecc.
                self.log('Media selector returned exception: {}'.format(exception), 4)
                detail = []
                for name in ('responseCode', 'isException'):
                    val = param(ref, name)
                    if val:
                        detail.append('{}={}'.format(name, val))
                for att in ('title', 'abstract'):
                    if ref.attrib.get(att):
                        detail.append('{}={}'.format(att, ref.attrib[att][:200]))
                detail.append('loggato={} profilo={} sid={} token={}'.format(
                    self.isLoggedIn, 'si' if self.__persona else 'no',
                    'si' if self.__sid else 'no', len(self.__beToken or '')))
                detail.append('servizio={}'.format(getattr(self, 'lastPlaybackService', '?')))
                detail.append('check={}'.format(','.join(sorted(
                    k for k in (data.get('response') or {}).keys()))[:200]))
                return {'url': '', 'pid': result['pid'], 'type': '',
                        'security': False, 'exception': exception,
                        'detail': '; '.join(detail)}
            src = ref.attrib.get('src')
            if not src:
                video = next((n for n in root.iter()
                              if local(n) == 'video' and n.attrib.get('src')), None)
                src = video.attrib['src'] if video is not None else ''
            if not src:
                self.log('Media selector SMIL did not contain a stream url', 4)
                return None
            # l'url restituito e' il manifest vero (MPD/M3U8), non il selettore SMIL
            result['url'] = src
            result['type'] = ref.attrib.get('type', result['type'])
            result['security'] = ref.attrib.get('security') == 'commonEncryption'
            tracking = param(ref, 'trackingData')
            if tracking:
                for part in tracking.split('|'):
                    key, separator, value = part.partition('=')
                    if separator and key == 'pid':
                        result['pid'] = value
                        break
            return result

        return self.__dati_da_smil(url or (
            'https://link.theplatform.eu/s/PR1GhC/' + ('' if live else 'media/') + pid))

    def __dati_da_smil(self, url):
        """Dirette e 'ricomincia': il selettore theplatform risponde con un SMIL.
        Il token di Mediaset va nel parametro auth (non nell'header Authorization)."""
        params = {'auto': 'true', 'balance': 'true', 'format': 'SMIL',
                  'formats': 'MPEG-DASH,MPEG4,M3U', 'tracking': 'true',
                  'assetTypes': 'HD,browser,widevine,geoIT|geoNo:HD,browser,geoIT|geoNo:HD,'
                                'geoIT|geoNo:SD,browser,widevine,geoIT|geoNo:SD,browser,geoIT|'
                                'geoNo:SD,geoIT|geoNo'}
        if self.__beToken:
            params['auth'] = self.__beToken
        base, _, query = url.partition('?')
        for parte in query.split('&'):
            chiave, sep, valore = parte.partition('=')
            if sep and chiave not in params:
                params[chiave] = valore
        res = {'url': '', 'pid': base.rstrip('/').rsplit('/', 1)[-1], 'type': '',
               'security': False}
        try:
            risposta = self.SESSION.get(base, params=params, headers={'Authorization': None})
        except Exception as exc:  # pylint: disable=broad-except
            res['exception'] = 'rete'
            res['detail'] = type(exc).__name__
            return res
        if not risposta.ok:
            res['exception'] = 'HTTP {}'.format(risposta.status_code)
            res['detail'] = 'smil {}'.format(base.split('/s/')[-1][:80])
            return res
        try:
            root = ET.fromstring(risposta.content)
        except ET.ParseError:
            res['exception'] = 'risposta non SMIL'
            res['detail'] = risposta.text[:120].replace('\n', ' ')
            return res

        def local(node):
            return node.tag.rsplit('}', 1)[-1]

        def param(node, name):
            return next((n.attrib.get('value', '') for n in node.iter()
                         if local(n) == 'param' and n.attrib.get('name') == name), None)

        ref = next((n for n in root.iter() if local(n) == 'ref'), None)
        if ref is None:
            video = next((n for n in root.iter()
                          if local(n) == 'video' and n.attrib.get('src')), None)
            if video is None:
                res['exception'] = 'SMIL senza flusso'
                return res
            ref = video
        eccezione = param(ref, 'exception')
        if eccezione:
            res['exception'] = eccezione
            res['detail'] = '{} token={}'.format(
                (ref.attrib.get('abstract') or ref.attrib.get('title') or '')[:150],
                'si' if self.__beToken else 'no')
            return res
        res['url'] = ref.attrib.get('src', '')
        tipo = ref.attrib.get('type', '')
        if not tipo:
            low = res['url'].lower().split('?')[0]
            tipo = ('application/vnd.apple.mpegurl' if low.endswith('.m3u8') else
                    'video/mp4' if low.endswith('.mp4') else 'application/dash+xml')
        res['type'] = tipo
        res['security'] = ref.attrib.get('security') == 'commonEncryption'
        tracking = param(ref, 'trackingData')
        if tracking:
            for part in tracking.split('|'):
                key, separator, value = part.partition('=')
                if separator and key == 'pid':
                    res['pid'] = value
                    break
        return res

    def ManifestSenzaProtezione(self, url, ua=None):
        """True se il manifest DASH non contiene dati di protezione (flusso in chiaro)."""
        try:
            res = self.SESSION.get(url, timeout=10, headers={
                'Authorization': None, 'user-agent': ua or self.SESSION.headers.get('user-agent')})
        except Exception:  # pylint: disable=broad-except
            return False
        if not res.ok:
            return False
        testo = res.text
        kids = set(k.replace('-', '').lower() for k in re.findall(
            r'default_KID\s*=\s*"([0-9a-fA-F-]{32,36})"', testo))
        flussi = []
        self.flussoSenzaChiave = False
        for blocco in re.findall(r'<AdaptationSet\b(.*?)</AdaptationSet>', testo, re.S):
            testa = blocco.split('>', 1)[0]
            tipo = re.search(r'(?:contentType|mimeType)="([^"]+)"', blocco)
            lingua = re.search(r'\blang="([^"]+)"', testa)
            ruolo = re.search(r'<Role[^>]*value="([^"]+)"', blocco)
            protezioni = blocco.count('<ContentProtection')
            con_chiave = 'default_KID' in blocco or 'default_KID' in testa
            if protezioni and not con_chiave:
                self.flussoSenzaChiave = True
            if len(flussi) >= 2 and protezioni:
                # dal terzo flusso protetto in poi (es. seconda lingua audio di Canale 5 e
                # Rete 4) Kodi non riesce a ricavare i dati per sbloccare la diretta
                self.flussoSenzaChiave = True
            flussi.append('{}[{}{}{},prot{}{}]'.format(
                tipo.group(1) if tipo else '?', lingua.group(1) if lingua else '-',
                ',' if ruolo else '', ruolo.group(1) if ruolo else '', protezioni,
                ',kid' if con_chiave else ',senza-kid'))
        self.ultimoManifest = 'protezione={} pssh={} kid={} chiavi={} periodi={} flussi={}'.format(
            testo.count('ContentProtection'), testo.count('pssh'),
            testo.count('default_KID'), len(kids), testo.count('<Period'),
            ' '.join(flussi) or testo.count('<AdaptationSet'))
        return '<MPD' in testo and 'ContentProtection' not in testo and 'pssh' not in testo

    def OttieniWidevineAuthUrl(self, uid):
        return (
            'https://widevine.entitlement.theplatform.eu/wv/web/ModularDrm/getRawWidevineLicense?'
            'releasePid={pid}&account=http://access.auth.theplatform.com/data/Account/'
            '2702976343&schema=1.0&token={token}').format(pid=uid, token=self.__beToken)

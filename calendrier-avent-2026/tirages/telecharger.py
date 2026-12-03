#!/usr/bin/env python3
"""Télécharge les commentaires Instagram via l'API Agorapulse (remplace les exports CSV manuels).

    python3 telecharger.py                       # tous les commentaires du 07/11 au 30/11/2026 23:59 (Bruxelles)
    python3 telecharger.py --depuis 2026-11-07 --jusqua 2026-12-01

La clé API n'est pas dans ce script : en session Claude elle est ajoutée par le proxy ; ailleurs,
la passer dans la variable d'environnement AGORAPULSE_API_KEY.
Résultat : exports/api/commentaires.jsonl (un commentaire par ligne) + exports/api/posts.csv (récapitulatif par post).
"""
import argparse, collections, csv, datetime, json, os, sys, time, urllib.parse, urllib.request, zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 'https://api.agorapulse.com/v1.0/inbox/organizations/{org}/workspaces/{ws}/items'
BXL = zoneinfo.ZoneInfo('Europe/Brussels')


def get(url, params):
    req = urllib.request.Request(url + '?' + urllib.parse.urlencode(params, doseq=True),
                                 headers={'X-API-KEY': os.environ.get('AGORAPULSE_API_KEY', 'proxy-injected'),
                                          'Accept': 'application/json'})
    for essai in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 3 * 2 ** essai)); continue
            sys.exit(f"Erreur API {e.code} : {e.read()[:300]!r}")
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3 * 2 ** essai)
    sys.exit("API Agorapulse injoignable après plusieurs essais.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--org', default='448879'); ap.add_argument('--ws', default='348783')
    ap.add_argument('--profil', default='instagram_287279', help="profil Agorapulse (Éditions Le Lombard, Instagram)")
    ap.add_argument('--depuis', default='2026-11-07'); ap.add_argument('--jusqua', default='2026-12-01',
                    help="date exclue : 2026-12-01 = jusqu'au 30/11 23:59:59 heure de Bruxelles")
    ap.add_argument('--sortie', default='api', help="sous-dossier de exports/ (ex. facebook/api)")
    a = ap.parse_args()
    utc = lambda d: datetime.datetime.fromisoformat(d).replace(tzinfo=BXL).astimezone(datetime.timezone.utc)
    since, until = utc(a.depuis), utc(a.jusqua) - datetime.timedelta(seconds=1)
    out_dir = os.path.join(HERE, 'exports', *a.sortie.split('/')); os.makedirs(out_dir, exist_ok=True)
    url = BASE.format(org=a.org, ws=a.ws)
    params = {'profileUids': a.profil, 'types': ['organicComment', 'reelComment'], 'order': 'ASC', 'limit': 25,
              'since': since.strftime('%Y-%m-%dT%H:%M:%S.000Z'), 'until': until.strftime('%Y-%m-%dT%H:%M:%S.000Z')}
    vus, n_pages, offset = {}, 0, None
    tmp = os.path.join(out_dir, 'commentaires.jsonl.part')
    with open(tmp, 'w', encoding='utf-8') as f:
        while True:
            d = get(url, dict(params, **({'offset': offset} if offset else {})))
            items = d.get('items', [])
            for it in items:
                if it['id'] in vus: continue
                vus[it['id']] = 1
                f.write(json.dumps(it, ensure_ascii=False) + '\n')
            n_pages += 1
            if n_pages % 40 == 0:
                print(f"  {len(vus)} commentaires… ({items[-1]['creationDate'] if items else ''})", flush=True)
            if len(items) < 25 or not d.get('offset') or d['offset'] == offset: break
            offset = d['offset']
    os.replace(tmp, os.path.join(out_dir, 'commentaires.jsonl'))
    # récapitulatif par post
    posts = collections.defaultdict(lambda: {'n': 0, 'top': 0, 'users': set(), 'min': None, 'max': None, 'url': ''})
    for l in open(os.path.join(out_dir, 'commentaires.jsonl'), encoding='utf-8'):
        it = json.loads(l); p = posts[it.get('postId') or it.get('parentId')]
        p['n'] += 1; p['top'] += it.get('parentId') == it.get('postId'); p['users'].add((it.get('creator') or {}).get('name'))
        p['min'] = min(p['min'] or it['creationDate'], it['creationDate']); p['max'] = max(p['max'] or '', it['creationDate'])
        p['url'] = (it.get('networkLink') or '').split('/c/')[0]
    with open(os.path.join(out_dir, 'posts.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(['post_id', 'url', 'commentaires', 'dont_premier_niveau', 'comptes', 'premier', 'dernier'])
        for pid, p in sorted(posts.items(), key=lambda kv: kv[1]['min']):
            w.writerow([pid, p['url'], p['n'], p['top'], len(p['users']), p['min'], p['max']])
    print(f"{len(vus)} commentaires sur {len(posts)} posts, téléchargés le "
          f"{datetime.datetime.now(BXL):%d/%m/%Y %H:%M} (heure de Bruxelles).")


if __name__ == '__main__':
    main()

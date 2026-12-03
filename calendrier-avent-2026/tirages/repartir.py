#!/usr/bin/env python3
"""Répartit exports/api/commentaires.jsonl en un fichier par jour du concours : exports/jour01.csv … jour24.csv

Les posts du concours sont listés dans posts_concours.csv (jour;url). Seuls les commentaires de premier niveau
sont gardés (les réponses à un commentaire ne sont pas des participations). Dates en heure de Bruxelles.
"""
import collections, csv, datetime, json, os, sys, zoneinfo
HERE = os.path.dirname(os.path.abspath(__file__))
BXL = zoneinfo.ZoneInfo('Europe/Brussels')
FB = 'facebook' in sys.argv[1:]          # python3 repartir.py facebook
SRC = os.path.join(HERE, 'exports', *(['facebook'] if FB else []))
# Instagram : clé = code du post dans l'URL ; Facebook : clé = identifiant du post
jours = {(r['post_id'] if FB else r['url'].rstrip('/').split('/')[-1]): int(r['jour'])
         for r in csv.DictReader(open(os.path.join(HERE, 'posts_concours_facebook.csv' if FB else 'posts_concours.csv'),
                                      encoding='utf-8'), delimiter=';')}
par_jour = collections.defaultdict(list)
for l in open(os.path.join(SRC, 'api', 'commentaires.jsonl'), encoding='utf-8'):
    it = json.loads(l)
    code = it.get('postId') if FB else (it.get('networkLink') or '').split('/c/')[0].rstrip('/').split('/')[-1]
    cr = it.get('creator') or {}
    if FB and cr.get('name') == (it.get('profile') or {}).get('name'): continue      # commentaires de la page elle-même
    # Facebook : deux personnes peuvent porter le même nom, on identifie donc par nom + identifiant
    qui = f"{cr.get('name') or ''} [{cr.get('id')}]" if FB else (cr.get('name') or '')
    if code not in jours or it.get('parentId') != it.get('postId') or it.get('removed'): continue
    d = datetime.datetime.fromisoformat(it['creationDate'].replace('Z', '+00:00')).astimezone(BXL)
    par_jour[jours[code]].append((it['creationDate'], it['id'], f"{d:%d/%m/%Y %H:%M}",
                                  qui, it.get('text') or '', it.get('networkLink') or ''))
for j in sorted(jours.values()):
    rows = sorted(par_jour.get(j, []))
    with open(os.path.join(SRC, f'jour{j:02d}.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter=';'); w.writerow(['id', 'date', 'compte', 'texte', 'url'])
        for _, i, d, u, t, url in rows: w.writerow([i, d, u, t, url])
    print(f"jour {j:2d} : {len(rows):5d} commentaires, {len({r[3].lower() for r in rows}):5d} comptes")

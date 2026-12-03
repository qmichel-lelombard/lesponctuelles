#!/usr/bin/env python3
"""Contacte les gagnants via l'API Agorapulse : réponse publique sous le commentaire gagnant et/ou message privé.

    python3 contacter.py public            # aperçu (rien n'est envoyé)
    python3 contacter.py public --envoyer  # envoi réel
    python3 contacter.py prive --jours 20,21,22,23,24 --envoyer

Chaque envoi est noté dans resultats/envois.csv : un message déjà parti n'est jamais renvoyé.
"""
import argparse, csv, datetime, json, os, sys, time, urllib.error, urllib.request, zoneinfo
HERE = os.path.dirname(os.path.abspath(__file__))
URL = 'https://api.agorapulse.com/v1.0/inbox/organizations/448879/workspaces/348783/profiles/{profil}/reply'
PROFILS = {'instagram': 'instagram_287279', 'facebook': 'facebook_651851'}
TEXTES = {
    'public': "Bravo {qui} 🎉 Vous avez été tiré(e) au sort et remportez le lot du jour {jour} de notre Calendrier de "
              "l'Avent (Avant !) 🎁 Envoyez-nous un message privé pour recevoir votre lot. Attention aux faux comptes : "
              "nous ne vous contacterons que depuis {nous}.",
    'prive': "Bonjour ! Félicitations, vous avez été tiré(e) au sort et remportez le lot du jour {jour} de notre Calendrier "
             "de l'Avent (Avant !) 🎁 Pour vous l'envoyer, merci de nous communiquer ici vos nom, prénom, adresse postale "
             "complète et un numéro de téléphone ou une adresse e-mail (pour le livreur). Vos coordonnées ne serviront "
             "qu'à l'envoi du lot. L'équipe du Lombard",
}
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('mode', choices=['public', 'prive'])
ap.add_argument('--reseau', choices=['instagram', 'facebook'], default='instagram')
ap.add_argument('--jours', help="jours à traiter, séparés par des virgules (défaut : tous)")
ap.add_argument('--envoyer', action='store_true', help="envoi réel (sinon simple aperçu)")
a = ap.parse_args()
jours = {int(j) for j in a.jours.split(',')} if a.jours else None
fb = a.reseau == 'facebook'
RES = os.path.join(HERE, 'resultats', *(['facebook'] if fb else []))
journal = os.path.join(RES, 'envois.csv')
faits = set()
if os.path.exists(journal):
    faits = {(r['jour'], r['mode']) for r in csv.DictReader(open(journal, encoding='utf-8')) if r['statut'] in ('200', '202')}
gagnants = [r for r in csv.DictReader(open(os.path.join(RES, 'gagnants.csv'), encoding='utf-8'))
            if r['rang'] == 'gagnant' and (not jours or int(r['jour']) in jours)]
neuf = not os.path.exists(journal)
for r in sorted(gagnants, key=lambda r: int(r['jour'])):
    if (r['jour'], a.mode) in faits:
        print(f"jour {r['jour']:>2} @{r['compte']} : déjà envoyé, ignoré"); continue
    if fb:      # Facebook : pas de @pseudo, on s'adresse à la personne par son nom ; identifiant = post_commentaire
        nom = r['compte'].split(' [')[0]
        msg = TEXTES[a.mode].format(qui=nom, jour=r['jour'], nous='la page Le Lombard')
        post, cid = r['url_commentaire'].split('facebook.com/')[1].split('?comment_id=')
        item = f"{post}_{cid}"
    else:
        msg = TEXTES[a.mode].format(qui='@' + r['compte'], jour=r['jour'], nous='@lelombard')
        item = r['url_commentaire'].rstrip('/').split('/c/')[-1]
    if not a.envoyer:
        print(f"[aperçu] jour {r['jour']:>2} {r['compte']} (commentaire {item}) :\n   {msg}"); continue
    req = urllib.request.Request(URL.format(profil=PROFILS[a.reseau]), method='POST', data=json.dumps(
        {'itemId': item, 'message': msg, 'privateReply': a.mode == 'prive'}).encode(),
        headers={'X-API-KEY': os.environ.get('AGORAPULSE_API_KEY', 'proxy-injected'), 'Content-Type': 'application/json',
                 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            code, body = resp.status, resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        code, body = e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:
        code, body = 0, repr(e)
    with open(journal, 'a', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        if neuf: w.writerow(['jour', 'compte', 'mode', 'statut', 'date', 'reponse']); neuf = False
        w.writerow([r['jour'], r['compte'], a.mode, code,
                    f"{datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Brussels')):%d/%m/%Y %H:%M}", body[:500]])
    print(f"jour {r['jour']:>2} {r['compte']} : {code} {body[:160]}", flush=True)
    time.sleep(2)

#!/usr/bin/env python3
"""Tirage au sort parmi les commentaires d'un post Instagram (export CSV Agorapulse).

    python3 tirage.py exports/jour01.csv --jour 1 --simulation      # contrôle des participations, sans tirer
    python3 tirage.py exports/jour01.csv --jour 1                   # tirage officiel + procès-verbal

Règles par défaut (modifiables par options) :
  - une seule chance par compte, quel que soit le nombre de commentaires ;
  - le commentaire doit mentionner au moins un autre compte (ni soi-même, ni l'organisateur) ;
  - le compte organisateur et les comptes de --exclure ne participent pas ;
  - les gagnants des jours déjà tirés sont exclus (les suppléants restent éligibles) ;
  - date limite : 30/11/2026 23:59 (heure de Bruxelles), tirage refusé avant la clôture ;
  - les réponses à un commentaire (colonne « Replies ») ne comptent pas comme participation.

Le tirage est reproductible : le procès-verbal note la graine aléatoire et l'empreinte du fichier ;
relancer avec --graine <valeur> sur le même fichier redonne exactement le même résultat.
"""
import argparse, csv, datetime, hashlib, io, os, random, re, secrets, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MENTION = re.compile(r'@([A-Za-z0-9_.]+)')


def lire_export(path):
    raw = open(path, encoding='utf-8-sig', newline='').read()
    i = raw.find('Post ID;')
    if i < 0:
        sys.exit("En-tête « Post ID;… » introuvable : ce n'est pas un export de commentaires Agorapulse.")
    out = []
    for r in csv.DictReader(io.StringIO(raw[i:]), delimiter=';'):
        m = re.match(r'^\[[^\]]*\] \([^)]*\): "(.*)"$', r['Item Content'] or '', re.S)
        out.append({
            'user': (r['Username'] or '').strip().lower(),
            'date': datetime.datetime.strptime(r['Date'][:16], '%d/%m/%Y %H:%M'),   # heure de l'export (CET)
            'texte': m.group(1) if m else (r['Item Content'] or ''),
            'url': r['Item URL'],
        })
    return out


def mentions(c, organisateur):
    """Comptes mentionnés, hors organisateur et hors auteur du commentaire."""
    ms = {m.lower().rstrip('.') for m in MENTION.findall(c['texte'])}
    return ms - {organisateur, c['user'], ''}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv')
    ap.add_argument('--jour', help="numéro du jour (pour le nom du procès-verbal et le registre)")
    ap.add_argument('--gagnants', type=int, default=1)
    ap.add_argument('--suppleants', type=int, default=3)
    ap.add_argument('--organisateur', default='lelombard')
    ap.add_argument('--mentions-min', type=int, default=1, help="nombre minimum de comptes mentionnés (0 = pas requis)")
    ap.add_argument('--date-limite', default='30/11/2026 23:59',
                    help='"JJ/MM/AAAA HH:MM" (heure de Bruxelles) : commentaires postés après cette heure ignorés')
    ap.add_argument('--forcer', action='store_true', help="tirer même si le concours n'est pas encore clos")
    ap.add_argument('--chance-par-commentaire', action='store_true',
                    help="une chance par commentaire valide au lieu d'une par compte")
    ap.add_argument('--exclure', default='', help="comptes exclus, séparés par des virgules (équipe, etc.)")
    ap.add_argument('--garder-gagnants-precedents', dest='exclure_gagnants_precedents', action='store_false',
                    help="n'exclut pas les gagnants déjà inscrits dans resultats/gagnants.csv (exclus par défaut)")
    ap.add_argument('--graine', help="graine aléatoire (pour rejouer un tirage à l'identique)")
    ap.add_argument('--simulation', action='store_true', help="statistiques seulement, aucun tirage")
    a = ap.parse_args()

    org = a.organisateur.lower().lstrip('@')
    coms = lire_export(a.csv)
    exclus = {u.strip().lower().lstrip('@') for u in a.exclure.split(',') if u.strip()} | {org}
    registre = os.path.join(HERE, 'resultats', 'gagnants.csv')
    deja = set()
    if a.exclure_gagnants_precedents and os.path.exists(registre):
        deja = {r['compte'] for r in csv.DictReader(open(registre, encoding='utf-8')) if r['rang'] == 'gagnant'}
    limite = datetime.datetime.strptime(a.date_limite, '%d/%m/%Y %H:%M') if a.date_limite else None

    rejets = {'compte exclu (organisateur, équipe)': 0, 'déjà gagnant un autre jour': 0,
              'posté après la date limite': 0, f'moins de {a.mentions_min} compte(s) mentionné(s)': 0}
    valides = []
    for c in coms:
        if c['user'] in exclus: rejets['compte exclu (organisateur, équipe)'] += 1
        elif c['user'] in deja: rejets['déjà gagnant un autre jour'] += 1
        elif limite and c['date'] > limite: rejets['posté après la date limite'] += 1
        elif len(mentions(c, org)) < a.mentions_min: rejets[f'moins de {a.mentions_min} compte(s) mentionné(s)'] += 1
        else: valides.append(c)

    par_compte = {}
    for c in valides: par_compte.setdefault(c['user'], []).append(c)
    # liste triée = ordre indépendant de l'export ; une entrée par compte, ou par commentaire si demandé
    urne = sorted((c['user'] for c in valides) if a.chance_par_commentaire else par_compte)

    lignes = [f"Fichier : {os.path.basename(a.csv)}",
              f"Empreinte SHA-256 : {hashlib.sha256(open(a.csv, 'rb').read()).hexdigest()}",
              f"Commentaires dans l'export : {len(coms)} (de {len({c['user'] for c in coms})} comptes)",
              f"Période : du {min(c['date'] for c in coms):%d/%m/%Y %H:%M} au {max(c['date'] for c in coms):%d/%m/%Y %H:%M}",
              "Commentaires écartés :"]
    lignes += [f"  - {k} : {v}" for k, v in rejets.items() if v]
    lignes += [f"Commentaires valides : {len(valides)}",
               f"Comptes participants : {len(par_compte)}",
               f"Chances dans l'urne : {len(urne)} ({'une par commentaire' if a.chance_par_commentaire else 'une par compte'})"]
    print('\n'.join(lignes))
    if a.simulation:
        print("\nSimulation : aucun tirage effectué."); return
    if limite and not a.forcer:
        import zoneinfo
        now = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Brussels')).replace(tzinfo=None)
        if now <= limite:
            sys.exit(f"\nLe concours est ouvert jusqu'au {a.date_limite} : des participations peuvent encore arriver.\n"
                     "Refais l'export après la clôture, puis relance (ou --forcer pour tirer quand même).")
    n = a.gagnants + a.suppleants
    if len(par_compte) < n:
        sys.exit(f"Pas assez de participants ({len(par_compte)}) pour {n} tirages.")

    graine = a.graine or secrets.token_hex(16)
    rng = random.Random(graine)
    tires = []
    while len(tires) < n:                       # tirages successifs sans remise (un compte ne sort qu'une fois)
        u = rng.choice(urne)
        if u not in tires: tires.append(u)

    quand = datetime.datetime.now().strftime('%d/%m/%Y %H:%M')
    res = []
    for k, u in enumerate(tires):
        rang = 'gagnant' if k < a.gagnants else 'suppléant'
        c = par_compte[u][0]
        res.append((rang, u, c))
    pv = [f"# Procès-verbal de tirage au sort – Calendrier de l'Avent (Avant !) 2026" + (f" – jour {a.jour}" if a.jour else ''),
          '', f"Tirage effectué le {quand}.", '', '## Participations', ''] + [f"- {l}" if not l.startswith('  ') else l for l in lignes]
    pv += ['', '## Règles appliquées', '',
           f"- {'Une chance par commentaire valide' if a.chance_par_commentaire else 'Une seule chance par compte'}",
           f"- Mention d'au moins {a.mentions_min} autre(s) compte(s) exigée" if a.mentions_min else "- Mention non exigée",
           f"- Date limite : {a.date_limite}" if a.date_limite else "- Pas de date limite",
           f"- Comptes exclus : {', '.join('@' + e for e in sorted(exclus))}",
           "- Gagnants des jours précédents exclus" if a.exclure_gagnants_precedents else "- Gagnants des jours précédents non exclus",
           '', '## Résultat', '']
    for k, (rang, u, c) in enumerate(res, 1):
        pv.append(f"{k}. **{rang}** : @{u} — commentaire du {c['date']:%d/%m/%Y %H:%M} : « {c['texte'][:200]} » ({c['url']})")
    pv += ['', '## Vérification', '',
           f"Graine aléatoire : `{graine}`. Urne = comptes participants triés par ordre alphabétique ; tirages successifs "
           "sans remise avec le générateur Mersenne Twister de Python (`random.Random(graine).choice`).",
           f"Pour rejouer : `python3 tirage.py {os.path.basename(a.csv)} --graine {graine}` avec les mêmes options.", '']
    os.makedirs(os.path.join(HERE, 'resultats'), exist_ok=True)
    nom = f"pv_jour{int(a.jour):02d}.md" if a.jour else f"pv_{datetime.datetime.now():%Y%m%d_%H%M}.md"
    out = os.path.join(HERE, 'resultats', nom)
    if os.path.exists(out):
        if not a.graine:
            sys.exit(f"\n{nom} existe déjà : ce jour a déjà été tiré. Supprime le fichier pour refaire un tirage.")
        print(f"\nVérification avec la graine {graine} (rien n'est enregistré, {nom} existe déjà) :")
        for rang, u, c in res: print(f"  {rang:9s} @{u}")
        return
    open(out, 'w', encoding='utf-8').write('\n'.join(pv))
    neuf = not os.path.exists(registre)
    with open(registre, 'a', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        if neuf: w.writerow(['jour', 'rang', 'compte', 'date_tirage', 'graine'])
        for rang, u, _ in res: w.writerow([a.jour or '', rang, u, quand, graine])
    print('\nRésultat :')
    for rang, u, c in res: print(f"  {rang:9s} @{u}  — « {c['texte'][:80]} »")
    print(f"\nProcès-verbal : {out}")


if __name__ == '__main__':
    main()

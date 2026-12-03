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


CHAMPS = ['jour', 'rang', 'compte', 'profil', 'commentaire', 'date_commentaire', 'url_commentaire', 'participants',
          'date_tirage', 'graine', 'fichier', 'sha256', 'pv']


def ecrire_recap(res_dir, lignes, test=False, pre='@', suffixe=''):
    """Liste des gagnants (Excel + Markdown) avec profil Instagram et preuve du tirage."""
    lignes = sorted(lignes, key=lambda r: (int(r['jour'] or 0), r['rang'] != 'gagnant'))
    supp = {}
    for r in lignes:
        if r['rang'] != 'gagnant': supp.setdefault(r['jour'], []).append(pre + r['compte'])
    gagnants = [r for r in lignes if r['rang'] == 'gagnant']
    titre = ("TEST SANS VALEUR – " if test else "") + "Gagnants du Calendrier de l'Avent (Avant !) 2026" + suffixe
    md = [f"# {titre}", '', '| Jour | Gagnant | Profil | Commentaire gagnant | Participants | Tirage | Graine | Suppléants |',
          '|---|---|---|---|---|---|---|---|']
    for r in gagnants:
        md.append(f"| {r['jour']} | {pre}{r['compte']} | {r['profil']} | [{r['date_commentaire']}]({r['url_commentaire']}) | "
                  f"{r['participants']} | {r['date_tirage']} | `{r['graine']}` | {', '.join(supp.get(r['jour'], []))} |")
    md += ['', "Preuve : chaque tirage a son procès-verbal (`pv_jourNN.md`) avec l'empreinte SHA-256 de l'export et la graine "
           "aléatoire, qui permettent de rejouer le tirage à l'identique."]
    open(os.path.join(res_dir, 'gagnants.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    path = os.path.join(res_dir, 'gagnants.xlsx')
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        return os.path.join(res_dir, 'gagnants.md')
    wb = Workbook(); ws = wb.active; ws.title = 'Gagnants'
    cols = ['Jour', 'Gagnant', 'Profil Instagram', 'Commentaire gagnant', 'Date du commentaire', 'Lien du commentaire',
            'Comptes participants', 'Date du tirage', 'Graine aléatoire', 'Fichier exporté', 'Empreinte SHA-256',
            'Procès-verbal', 'Suppléants (dans l\'ordre)']
    if test: ws.append(['TEST SANS VALEUR']); ws['A1'].font = Font(bold=True, color='C12D2E')
    ws.append(cols)
    for c in ws[ws.max_row]: c.font = Font(bold=True)
    for r in gagnants:
        ws.append([int(r['jour']) if r['jour'].isdigit() else r['jour'], pre + r['compte'], r['profil'], r['commentaire'],
                   r['date_commentaire'], r['url_commentaire'], int(r['participants']), r['date_tirage'], r['graine'],
                   r['fichier'], r['sha256'], r['pv'], ', '.join(supp.get(r['jour'], []))])
        for col in (3, 6):
            cell = ws.cell(row=ws.max_row, column=col)
            if not cell.value: continue
            cell.hyperlink = cell.value; cell.font = Font(color='0563C1', underline='single')
    for i, w in enumerate([6, 26, 44, 60, 18, 60, 12, 18, 36, 16, 68, 16, 60], 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
    wb.save(path)
    return path


def lire_export(path, reseau='instagram'):
    raw = open(path, encoding='utf-8-sig', newline='').read()
    if raw.startswith('id;date;compte;texte;url'):          # extrait de l'API Agorapulse (repartir.py)
        norm = (lambda u: u.strip().lower()) if reseau == 'instagram' else (lambda u: u.strip())
        return [{'user': norm(r['compte']), 'date': datetime.datetime.strptime(r['date'], '%d/%m/%Y %H:%M'),
                 'texte': r['texte'], 'url': r['url']} for r in csv.DictReader(io.StringIO(raw), delimiter=';')]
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
    ap.add_argument('--reseau', choices=['instagram', 'facebook'], default='instagram',
                    help="facebook : résultats dans resultats/facebook/, comptes identifiés par nom + identifiant, "
                         "mention non vérifiable automatiquement (les identifications n'ont pas de @ dans le texte)")
    ap.add_argument('--gagnants', type=int, default=1)
    ap.add_argument('--suppleants', type=int, default=3)
    ap.add_argument('--organisateur', default='lelombard')
    ap.add_argument('--mentions-min', type=int, default=None,
                    help="nombre minimum de comptes mentionnés (0 = pas requis ; défaut : 1 sur Instagram, 0 sur Facebook)")
    ap.add_argument('--date-limite', default='30/11/2026 23:59',
                    help='"JJ/MM/AAAA HH:MM" (heure de Bruxelles) : commentaires postés après cette heure ignorés')
    ap.add_argument('--test', action='store_true',
                    help="tirage d'essai sans valeur : écrit dans resultats/test/, ne touche pas au registre officiel")
    ap.add_argument('--forcer', action='store_true', help="tirer même si le concours n'est pas encore clos")
    ap.add_argument('--chance-par-commentaire', action='store_true',
                    help="une chance par commentaire valide au lieu d'une par compte")
    ap.add_argument('--exclure', default='', help="comptes exclus, séparés par des virgules (équipe, etc.)")
    ap.add_argument('--garder-gagnants-precedents', dest='exclure_gagnants_precedents', action='store_false',
                    help="n'exclut pas les gagnants déjà inscrits dans resultats/gagnants.csv (exclus par défaut)")
    ap.add_argument('--graine', help="graine aléatoire (pour rejouer un tirage à l'identique)")
    ap.add_argument('--simulation', action='store_true', help="statistiques seulement, aucun tirage")
    a = ap.parse_args()

    fb = a.reseau == 'facebook'
    if a.mentions_min is None: a.mentions_min = 0 if fb else 1
    pre = '' if fb else '@'
    org = a.organisateur.lower().lstrip('@')
    coms = lire_export(a.csv, a.reseau)
    exclus = {u.strip().lower().lstrip('@') for u in a.exclure.split(',') if u.strip()} | {org}
    RES = os.path.join(HERE, 'resultats', *(['facebook'] if fb else []), *(['test'] if a.test else []))
    registre = os.path.join(RES, 'gagnants.csv')
    deja = set()
    if a.exclure_gagnants_precedents and os.path.exists(registre):
        # gagnants des jours PRÉCÉDENTS uniquement : le rejeu d'un jour retrouve ainsi la même urne qu'au tirage
        avant = lambda j: (not (a.jour or '').isdigit() or not j.isdigit()) and j != (a.jour or '') or \
                          (j.isdigit() and (a.jour or '').isdigit() and int(j) < int(a.jour))
        deja = {r['compte'] for r in csv.DictReader(open(registre, encoding='utf-8'))
                if r['rang'] == 'gagnant' and avant(r['jour'])}
    limite = datetime.datetime.strptime(a.date_limite, '%d/%m/%Y %H:%M') if a.date_limite else None

    rejets = {'compte exclu (organisateur, équipe)': 0, 'déjà gagnant un jour précédent': 0,
              'posté après la date limite': 0, f'moins de {a.mentions_min} compte(s) mentionné(s)': 0}
    valides = []
    for c in coms:
        if c['user'] in exclus: rejets['compte exclu (organisateur, équipe)'] += 1
        elif c['user'] in deja: rejets['déjà gagnant un jour précédent'] += 1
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
    if limite and not a.forcer and not a.test:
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

    import zoneinfo
    quand = datetime.datetime.now(zoneinfo.ZoneInfo('Europe/Brussels')).strftime('%d/%m/%Y %H:%M') + ' (heure de Bruxelles)'
    res = []
    for k, u in enumerate(tires):
        rang = 'gagnant' if k < a.gagnants else 'suppléant'
        c = par_compte[u][0]
        res.append((rang, u, c))
    sha = hashlib.sha256(open(a.csv, 'rb').read()).hexdigest()
    pv = [("# TEST SANS VALEUR – " if a.test else "# ") + "Procès-verbal de tirage au sort – Calendrier de l'Avent (Avant !) 2026"
          + (" – Facebook" if fb else '') + (f" – jour {a.jour}" if a.jour else ''),
          '', f"Tirage effectué le {quand}.", '', '## Participations', ''] + [f"- {l}" if not l.startswith('  ') else l for l in lignes]
    pv += ['', '## Règles appliquées', '',
           f"- {'Une chance par commentaire valide' if a.chance_par_commentaire else 'Une seule chance par compte'}",
           f"- Mention d'au moins {a.mentions_min} autre(s) compte(s) exigée" if a.mentions_min else
           ("- Mention d'un ami : non vérifiable automatiquement sur Facebook (identifications sans @ dans le texte), "
            "à contrôler sur le commentaire du gagnant ; à défaut, le suppléant suivant est retenu" if fb else "- Mention non exigée"),
           f"- Date limite : {a.date_limite}" if a.date_limite else "- Pas de date limite",
           f"- Comptes exclus : {', '.join(pre + e for e in sorted(exclus))}",
           "- Gagnants des jours précédents exclus" if a.exclure_gagnants_precedents else "- Gagnants des jours précédents non exclus",
           '', '## Résultat', '']
    for k, (rang, u, c) in enumerate(res, 1):
        qui = u if fb else f"[@{u}](https://www.instagram.com/{u}/)"
        pv.append(f"{k}. **{rang}** : {qui} — commentaire du {c['date']:%d/%m/%Y %H:%M} : « {c['texte'][:200]} » ({c['url']})")
    pv += ['', '## Vérification', '',
           f"Graine aléatoire : `{graine}`. Urne = comptes participants triés par ordre alphabétique ; tirages successifs "
           "sans remise avec le générateur Mersenne Twister de Python (`random.Random(graine).choice`).",
           f"Pour rejouer : `python3 tirage.py {'exports/facebook/' if fb else 'exports/'}{os.path.basename(a.csv)} --jour {a.jour or ''}{' --reseau facebook' if fb else ''} --graine {graine}` avec les mêmes options.", '']
    os.makedirs(RES, exist_ok=True)
    nom = f"pv_jour{int(a.jour):02d}.md" if a.jour else f"pv_{datetime.datetime.now():%Y%m%d_%H%M}.md"
    out = os.path.join(RES, nom)
    if os.path.exists(out) and not a.test:
        if not a.graine:
            sys.exit(f"\n{nom} existe déjà : ce jour a déjà été tiré. Supprime le fichier pour refaire un tirage.")
        print(f"\nVérification avec la graine {graine} (rien n'est enregistré, {nom} existe déjà) :")
        for rang, u, c in res: print(f"  {rang:9s} {pre}{u}")
        return
    open(out, 'w', encoding='utf-8').write('\n'.join(pv))
    anciens = []
    if os.path.exists(registre):
        anciens = [r for r in csv.DictReader(open(registre, encoding='utf-8')) if not (a.test and r['jour'] == (a.jour or ''))]
    for rang, u, c in res:
        anciens.append({'jour': a.jour or '', 'rang': rang, 'compte': u, 'profil': '' if fb else f'https://www.instagram.com/{u}/',
                        'commentaire': c['texte'], 'date_commentaire': f"{c['date']:%d/%m/%Y %H:%M}", 'url_commentaire': c['url'],
                        'participants': str(len(par_compte)), 'date_tirage': quand, 'graine': graine,
                        'fichier': os.path.basename(a.csv), 'sha256': sha, 'pv': nom})
    with open(registre, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS); w.writeheader(); w.writerows(anciens)
    recap = ecrire_recap(RES, anciens, a.test, pre, ' – Facebook' if fb else '')
    print('\nRésultat :')
    for rang, u, c in res: print(f"  {rang:9s} {pre}{u}  — « {c['texte'][:80]} »")
    print(f"\nProcès-verbal : {out}\nListe des gagnants : {recap}")


if __name__ == '__main__':
    main()

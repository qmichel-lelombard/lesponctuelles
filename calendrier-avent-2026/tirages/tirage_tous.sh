#!/bin/sh
# Tire tous les jours dont l'export est présent : exports/jour01.csv … exports/jour24.csv
# Les options passées au script sont transmises à chaque tirage (ex. ./tirage_tous.sh --exclure-gagnants-precedents)
cd "$(dirname "$0")"
for f in exports/jour[0-9][0-9].csv; do
  [ -f "$f" ] || continue
  n=$(basename "$f" .csv | sed 's/jour0*//')
  if [ -f "resultats/pv_jour$(printf %02d "$n").md" ]; then echo "Jour $n : déjà tiré, ignoré."; continue; fi
  echo "===== Jour $n ====="
  python3 tirage.py "$f" --jour "$n" "$@"
done

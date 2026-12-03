#!/bin/sh
# Tire tous les jours dont l'export est présent, dans l'ordre (jour 1 → 24). Les jours déjà tirés sont ignorés.
#   ./tirage_tous.sh                 Instagram : exports/jour01.csv … jour24.csv
#   ./tirage_tous.sh facebook        Facebook  : exports/facebook/jour01.csv … (résultats dans resultats/facebook/)
# Les autres options sont transmises à chaque tirage (ex. ./tirage_tous.sh facebook --suppleants 5)
cd "$(dirname "$0")"
EXP=exports; RES=resultats; OPT=""
if [ "$1" = "facebook" ]; then EXP=exports/facebook; RES=resultats/facebook; OPT="--reseau facebook"; shift; fi
for f in $EXP/jour[0-9][0-9].csv; do
  [ -f "$f" ] || continue
  n=$(basename "$f" .csv | sed 's/jour0*//')
  if [ -f "$RES/pv_jour$(printf %02d "$n").md" ]; then echo "Jour $n : déjà tiré, ignoré."; continue; fi
  echo "===== Jour $n ====="
  python3 tirage.py "$f" --jour "$n" $OPT "$@"
done

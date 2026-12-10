#!/bin/bash
# Runs behind the stats board (tools/board_data.py): both decklists, about an hour in all.
cd "$(dirname "$0")/.."
B=data/board
for d in decklist_gex.txt decklist.txt; do
  k=$( [ $d = decklist.txt ] && echo goldwyn || echo gex )
  python3 tools/hand_stats.py $d -n 40000 --pilot plan --out $B/hand_$k.json > $B/hand_$k.log 2>&1; echo "hand $k done"
  python3 tools/card_value.py $d -n 40000 --pilot rule > $B/value_rule_$k.txt 2>/dev/null; echo "value rule $k done"
  python3 tools/card_value.py $d -n 6000 --pilot plan > $B/value_plan_$k.txt 2>/dev/null; echo "value plan $k done"
  python3 tools/hand_stats.py $d -n 5000 --pilot mc --out $B/handmc_$k.json > $B/handmc_$k.log 2>&1; echo "mc $k done"
done
echo ALLDONE

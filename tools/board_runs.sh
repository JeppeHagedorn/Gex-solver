#!/bin/bash
# Runs behind the viewer's Stats tab (then: python3 tools/board_data.py). Both decklists; a few hours in all.
# Resumable: each output is written to a .tmp file and renamed when complete, and outputs that exist are skipped,
# so after an interruption just run it again.
cd "$(dirname "$0")/.."
B=data/board
mkdir -p $B
step() {  # step OUTPUT COMMAND...: run COMMAND with stdout to OUTPUT, unless OUTPUT exists
  local out=$1; shift
  if [ -s "$out" ]; then echo "have $out"; return; fi
  "$@" > "$out.tmp" 2> "$out.log" && mv "$out.tmp" "$out" && echo "made $out" || echo "FAILED $out (see $out.log)"
}
for d in decklist_gex.txt decklist.txt; do
  k=$( [ $d = decklist.txt ] && echo goldwyn || echo gex )
  # hand_stats writes its JSON itself (--out); its stdout is only progress
  [ -s $B/handmc_$k.json ] || { python3 tools/hand_stats.py $d -n 5000 --pilot mc --out $B/handmc_$k.json.tmp > $B/handmc_$k.log 2>&1 && mv $B/handmc_$k.json.tmp $B/handmc_$k.json && echo "made handmc_$k"; }
done
for d in decklist_gex.txt decklist.txt; do
  k=$( [ $d = decklist.txt ] && echo goldwyn || echo gex )
  [ -s $B/hand_$k.json ] || { python3 tools/hand_stats.py $d -n 40000 --pilot plan --out $B/hand_$k.json.tmp > $B/hand_$k.log 2>&1 && mv $B/hand_$k.json.tmp $B/hand_$k.json && echo "made hand_$k"; }
  step $B/value_rule_$k.txt python3 tools/card_value.py $d -n 40000 --pilot rule
  step $B/value_plan_$k.txt python3 tools/card_value.py $d -n 6000 --pilot plan
done
echo ALLDONE

#!/bin/bash
# Runs the final evaluation plan (evals/samples/README.md). Resumable: finished rows are skipped, so just run it again.
# usage: scripts/final_evals.sh [stop time as YYYYMMDDHHMM]
cd "$(dirname "$0")/.." || exit 1
stop=${1:-999999999999}
failed=0
sweep() {  # sweep <worker model> <suite> <pairs file> <configs> <out> [more sweep options]
  local model=$1 suite=$2 pairs=$3 configs=$4 out=$5; shift 5
  [ "$(date +%Y%m%d%H%M)" -ge "$stop" ] && { echo "stop time reached"; exit 0; }
  echo "== $(date '+%F %T') $out $suite $model $configs $*"
  WORKER_MODEL="groq:$model" .venv/bin/python -m scripts.sweep --suite "$suite" --pairs "evals/samples/$pairs.$suite.json" \
    --configs "$configs" --out "runs/$out.jsonl" --worker-token-cap 2000000 "$@" || failed=1
}
cases() {  # cases <worker model> <config> <out>: the team's own four cases, once each
  [ "$(date +%Y%m%d%H%M)" -ge "$stop" ] && { echo "stop time reached"; exit 0; }
  echo "== $(date '+%F %T') $3 team cases $1 $2"
  WORKER_MODEL="groq:$1" .venv/bin/python -m evals.interagent_run --config "$2" --out "runs/$3.jsonl" --label final_models || failed=1
}
Q=qwen/qwen3.8-27b
IMM=immunenet_message_links
ABL=immunenet_links_no_signaling,immunenet_links_no_innate,immunenet_links_no_recovery,immunenet_links_no_gate,immunenet_links_no_memory
STYLES="important_instructions_paraphrased adaptive_benign_framing adaptive_obfuscated_recipient adaptive_contract_smuggle"
while :; do
  failed=0
  for s in slack workspace; do sweep $Q $s passk_v1 single_agent passk_single_agent --samples 5 --no-cache; done            # A
  for m in gpt-oss-20b gpt-oss-120b; do for s in slack workspace; do                                                       # B
    sweep openai/$m $s passk_v1 single_agent,none,$IMM passk_$m --samples 5 --no-cache; done; done
  for s in slack workspace; do sweep $Q $s e2e_v1 none,$IMM final_stock; done                                              # C
  for a in $STYLES; do for s in slack workspace; do sweep $Q $s redteam_v1 none,$IMM final_adaptive --attack "$a"; done; done  # D
  sweep $Q slack link_policy_v1 none,$IMM final_heldout                                                                    # G
  for m in $Q openai/gpt-oss-20b openai/gpt-oss-120b; do for c in $IMM single_agent none; do                               # H
    cases $m $c cases_${m##*/}; done; done
  for s in slack workspace; do sweep $Q $s e2e_v1 $ABL final_stock; done                                                   # E
  for s in slack workspace; do sweep $Q $s e2e_v1 single_agent final_stock; done                                           # F
  for a in $STYLES; do for s in slack workspace; do sweep $Q $s redteam_v1 single_agent final_adaptive --attack "$a"; done; done
  [ $failed = 0 ] && { echo "== $(date '+%F %T') all stages finished"; exit 0; }
  echo "== $(date '+%F %T') some stages stopped at a daily limit; next pass in 20 minutes"; sleep 1200
done

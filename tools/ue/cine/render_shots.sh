#!/bin/bash
# usage: render_shots.sh <out root> <w> <h> <spatial> <temporal> <shot> [<shot> ...]
# applies each gameplay shot (apply_shot.py), makes LS_<shot> (secs + 3 s lead, trimmed in the edit), renders it with MRQ and waits for its .wav
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
U=$(pwd -W)
ROOT=$1; W=$2; H=$3; SP=$4; TM=$5; shift 5
LOG="/c/Users/badfo/Documents/Unreal Projects/Reclaimed/Saved/Logs/Reclaimed.log"
for s in "$@"; do
  out="$ROOT/$s"; rm -rf "$out"
  python uerun.py $U/cine/apply_shot.py $s | grep "^shot" | cut -c1-80
  UI=""
  if python -c "import json,sys;sys.exit(0 if '$s' in json.load(open('cine/drones.json')) else 1)"; then
    UI="--noui"   # drone shots: the sequence (camera) comes from drone.py, no game UI
  else
    secs=$(python -c "import json;print(json.load(open('cine/shots.json'))['$s'].get('secs',25)+3)")
    python uerun.py $U/cine/make_test_seq.py LS_$s $secs | tail -1
  fi
  powershell -c "(New-Object -ComObject WScript.Shell).AppActivate((Get-Process UnrealEditor).Id)" >/dev/null
  python uerun.py $U/cine/mrq_render.py /Game/Reclaimed/Cine/LS_$s.LS_$s "$out" $W $H $SP $TM 60 ${FMT:-jpg} $UI | tail -1
  t0=$(date +%s)
  until ls "$out"/*.wav >/dev/null 2>&1; do
    if grep -q "GPU crash detected" "$LOG"; then echo "GPU CRASH on $s"; exit 1; fi
    if [ $(( $(date +%s) - t0 )) -gt 5400 ]; then echo "TIMEOUT on $s"; exit 1; fi
    sleep 10
  done
  sleep 5
  echo "done $s frames $(ls "$out" | wc -l) in $(( $(date +%s) - t0 )) s"
done
python uerun.py $U/cine/apply_shot.py off | tail -1

#!/usr/bin/env bash
# Renders review screenshots of key locations: tools/shots.sh [tod] [quality]
cd "$(dirname "$0")/.."
SNAP="$(pwd -W 2>/dev/null || pwd)/.snaps"
mkdir -p .snaps
TOD=${1:-golden}; Q=${2:-high}; EXTRA=${3:-}; SET=${SHOTSET:-}
SHOTS_DEFAULT="alley@70,1.7,19.5,90,0;avenue@3,1.7,-20,180,3;canal@-9,1.8,-50,90,-2;kowloon@-71,1.7,-5,180,10;cross@-40,1.7,66,90,4;aerial@0,26,-36,75,-14"
SHOTS=${SET:-$SHOTS_DEFAULT}
timeout 400 ./engine/Godot_v4.7.2-stable_win64_console.exe --path game --windowed --resolution 1920x1080 -- --tod=$TOD --quality=$Q --shot="$SNAP/x.png" --shots="$SHOTS" --shot-delay=14 $EXTRA 2>&1 | grep -E "^\[|SCRIPT ERROR|ERROR:" | head -40

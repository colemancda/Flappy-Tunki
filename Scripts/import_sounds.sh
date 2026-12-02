#!/bin/bash
# Converts the sound effects the game uses from Kenney's audio packs (CC0,
# kenney.nl) into FlappyTunki/Sounds under the game's names.
#
#   Scripts/import_sounds.sh [folder holding the packs] [output folder]
#
# The packs are Ogg Vorbis, which Apple's audio doesn't play, so each file is
# converted to AAC (.m4a) with ffmpeg, trimmed and faded where noted.
set -euo pipefail
ROOT="${1:-/Volumes/Crucial-2TB/Downloads}"
OUT="${2:-FlappyTunki/Sounds}"
command -v ffmpeg >/dev/null || { echo "ffmpeg is needed (brew install ffmpeg)"; exit 1; }
mkdir -p "$OUT"

PREVIEWS="Kenney Donation version 1b/Sounds previews"
# game name | file under ROOT | ffmpeg audio filter
SOUNDS="
flap|$PREVIEWS/Retro Sounds/jump_000.ogg|anull
score|$PREVIEWS/Retro Sounds/collect_000.ogg|anull
hit|$PREVIEWS/Retro Sounds/hit_002.ogg|anull
fall|$PREVIEWS/Retro Sounds/fall_000.ogg|atrim=0:1.2,afade=t=out:st=0.7:d=0.5
swoosh|$PREVIEWS/Whoosh Sounds/whoosh_medium_000.ogg|anull
best|$PREVIEWS/Retro Sounds/powerUp_000.ogg|anull
button|kenney_ui-audio/Audio/click1.ogg|anull
"

count=0
while IFS='|' read -r name file filter; do
  [ -z "$name" ] && continue
  ffmpeg -y -loglevel error -i "$ROOT/$file" -vn -af "$filter" -c:a aac -b:a 64k "$OUT/$name.m4a"
  count=$((count + 1))
done <<< "$SOUNDS"
echo "wrote $count sounds to $OUT"

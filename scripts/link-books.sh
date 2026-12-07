#!/usr/bin/env bash
# Put Cambridge IELTS 1-20 into books/ with one tidy layout per book:
#
#   books/cambridge-ielts-NN/
#     Cambridge IELTS NN.pdf        main book (+ .epub when there is one)
#     audio/                        listening tracks, original file names
#
# Files are HARD LINKS to the originals in ~/Downloads, not copies: they take no
# extra disk space, and they keep working even if the Downloads copy is deleted.
# If the two folders are ever on different disks, it falls back to copying.
#
#   ./scripts/link-books.sh               # build / refresh books/
#   SRC=/other/path ./scripts/link-books.sh
#
# Safe to run again: existing links are replaced.

set -euo pipefail

SRC="${SRC:-$HOME/Downloads/ielts/Cambridge IELTS (1-20)}"
DEST="$(cd "$(dirname "$0")/.." && pwd)/books"

[[ -d "$SRC" ]] || { echo "Source not found: $SRC" >&2; exit 1; }

# put <file under SRC> <path under DEST>
put() {
  local from="$SRC/$1" to="$DEST/$2"
  [[ -f "$from" ]] || { echo "  ! missing: $1" >&2; return 1; }
  mkdir -p "$(dirname "$to")"
  ln -f "$from" "$to" 2>/dev/null || cp -f "$from" "$to"
}

# audio <folder under SRC> <book dir> [subfolder under audio/]
# Links every .mp3 in the folder (keeping any sub-folders) into book/audio/.
audio() {
  local from="$SRC/$1" book="$2" sub="${3:-}" f rel
  while IFS= read -r -d '' f; do
    rel="${f#"$from"/}"
    put "${f#"$SRC"/}" "$book/audio/${sub:+$sub/}$rel"
  done < <(find "$from" -type f -iname '*.mp3' -print0)
}

b() { printf 'cambridge-ielts-%02d' "$1"; }

# Book 1-3: single PDF, a few loose mp3s
put "Cambridge IELTS 1/IELTS1.pdf"  "$(b 1)/Cambridge IELTS 01.pdf"
put "Cambridge IELTS 1/IELTS1.epub" "$(b 1)/Cambridge IELTS 01.epub"
for t in ielts11 ielts12 ielts21 ielts22; do put "Cambridge IELTS 1/$t.mp3" "$(b 1)/audio/$t.mp3"; done

put "Cambridge IELTS 2/ielts2.pdf" "$(b 2)/Cambridge IELTS 02.pdf"
for t in 01 02 03 04; do put "Cambridge IELTS 2/$t.mp3" "$(b 2)/audio/$t.mp3"; done

put "Cambridge IELTS 3/Cambridge IELTS 3.pdf" "$(b 3)/Cambridge IELTS 03.pdf"
for t in 1 2 3 4; do put "Cambridge IELTS 3/practics$t.mp3" "$(b 3)/audio/practics$t.mp3"; done

# Book 4: one PDF per test + answer key
for t in 1 2 3 4; do
  put "Cambridge IELTS 4/Cambridge IELTS4.0$t.pdf" "$(b 4)/Cambridge IELTS 04 - Test $t.pdf"
  audio "Cambridge IELTS 4/Test$t.MP3" "$(b 4)" "Test$t"
done
put "Cambridge IELTS 4/cambridge 4 ans key.pdf" "$(b 4)/Cambridge IELTS 04 - Answer Key.pdf"

# Book 5
put "Cambridge IELTS 5/Cambridge IELTS 5 with Answers.pdf" "$(b 5)/Cambridge IELTS 05.pdf"
for t in 1 2 3 4; do audio "Cambridge IELTS 5/Cambridge IELTS 5 with Answers-- Test$t" "$(b 5)" "Test$t"; done

# Book 6: one PDF per test (Test 3 PDF is not in the source) + answers
for t in 1 2 4; do put "Cambridge IELTS 6/Cambridge ielts 6 test$t.pdf" "$(b 6)/Cambridge IELTS 06 - Test $t.pdf"; done
put "Cambridge IELTS 6/Cambridge ielts6 Answers.pdf" "$(b 6)/Cambridge IELTS 06 - Answers.pdf"
audio "Cambridge IELTS 6/Cambridge.IELTS.6.Audio" "$(b 6)"

# Book 7-19: one main PDF + audio folder
put "Cambridge IELTS 7/Cambridge IELTS 7 (Book).pdf"               "$(b 7)/Cambridge IELTS 07.pdf"
audio "Cambridge IELTS 7/Audio" "$(b 7)"
put "Cambridge IELTS 8/Cambridge IELTS 8.pdf"                      "$(b 8)/Cambridge IELTS 08.pdf"
audio "Cambridge IELTS 8/CD1" "$(b 8)" CD1
audio "Cambridge IELTS 8/CD2" "$(b 8)" CD2
put "Cambridge IELTS 9/Cambridge IELTS 9.pdf"                      "$(b 9)/Cambridge IELTS 09.pdf"
audio "Cambridge IELTS 9/Cambridge IELTS 9 (Audio CDs)" "$(b 9)"
put "Cambridge IELTS 10/Cambridge IELTS 10.pdf"                    "$(b 10)/Cambridge IELTS 10.pdf"
audio "Cambridge IELTS 10/CD 1" "$(b 10)" CD1
audio "Cambridge IELTS 10/CD 2" "$(b 10)" CD2
put "Cambridge IELTS 11/Cambridge IELTS 11 - Clear PDF Version.pdf" "$(b 11)/Cambridge IELTS 11.pdf"
audio "Cambridge IELTS 11/Cambridge IELTS 11 - Audio" "$(b 11)"
put "Cambridge IELTS 12/Cambridge IELTS 12 PDF.pdf"                "$(b 12)/Cambridge IELTS 12.pdf"
audio "Cambridge IELTS 12/Audio" "$(b 12)"
put "Cambridge IELTS 13/IELTS Cambridge 13- pdf.pdf"               "$(b 13)/Cambridge IELTS 13.pdf"
for f in "$SRC/Cambridge IELTS 13"/*.mp3; do put "Cambridge IELTS 13/${f##*/}" "$(b 13)/audio/${f##*/}"; done
put "Cambridge IELTS 14/Cambridge IELTS 14.pdf"                    "$(b 14)/Cambridge IELTS 14.pdf"
put "Cambridge IELTS 14/Cambridge IELTS 14_Transcript.pdf"         "$(b 14)/Cambridge IELTS 14 - Transcripts.pdf"
for f in "$SRC/Cambridge IELTS 14"/*.mp3; do put "Cambridge IELTS 14/${f##*/}" "$(b 14)/audio/${f##*/}"; done
# Book 15: two editions. The .flac/.wav copies of test 2 track 1 are skipped (same as the .mp3).
put "Cambridge IELTS 15/cambridge_ielts_15.pdf"                    "$(b 15)/Cambridge IELTS 15 Academic.pdf"
put "Cambridge IELTS 15/Cambridge IELTS 15 Gen .pdf"               "$(b 15)/Cambridge IELTS 15 General Training.pdf"
put "Cambridge IELTS 15/Cambridge IELTS 15 Gen .epub"              "$(b 15)/Cambridge IELTS 15 General Training.epub"
audio "Cambridge IELTS 15/Audio" "$(b 15)"
put "Cambridge IELTS 16/Cambridge IELTS 16 (Academic).pdf"         "$(b 16)/Cambridge IELTS 16 Academic.pdf"
put "Cambridge IELTS 16/Cambridge IELTS 16 (Academic).epub"        "$(b 16)/Cambridge IELTS 16 Academic.epub"
audio "Cambridge IELTS 16/Cambridge IELTS 16-Audio" "$(b 16)"
put "Cambridge IELTS 17/Cambridge IELTS 17 (Academic).pdf"         "$(b 17)/Cambridge IELTS 17 Academic.pdf"
put "Cambridge IELTS 17/Cambridge IELTS 17 (Academic).epub"        "$(b 17)/Cambridge IELTS 17 Academic.epub"
audio "Cambridge IELTS 17/Cambridge IELTS 17 Listening Audios" "$(b 17)"
put "Cambridge IELTS 18/Cambridge IELTS 18.pdf"                    "$(b 18)/Cambridge IELTS 18.pdf"
put "Cambridge IELTS 18/Cambridge IELTS 18.epub"                   "$(b 18)/Cambridge IELTS 18.epub"
audio "Cambridge IELTS 18/AUDIO/Test 1- original exams"  "$(b 18)" "Test 1"
audio "Cambridge IELTS 18/AUDIO/Test  2- original exams" "$(b 18)" "Test 2"
audio "Cambridge IELTS 18/AUDIO/Test 3- original exams"  "$(b 18)" "Test 3"
audio "Cambridge IELTS 18/AUDIO/Test 4- original exams"  "$(b 18)" "Test 4"
put "Cambridge IELTS 19/Cambridge IELTS 19 Academic.pdf"           "$(b 19)/Cambridge IELTS 19 Academic.pdf"
put "Cambridge IELTS 19/Cambridge IELTS 19 Academic.epub"          "$(b 19)/Cambridge IELTS 19 Academic.epub"
audio "Cambridge IELTS 19/AUDIO" "$(b 19)"

# Book 20: one PDF per test
for t in 1 2 3 4; do
  put "Cambridge IELTS 20/IELTS 20 TEST $t.pdf" "$(b 20)/Cambridge IELTS 20 - Test $t.pdf"
  audio "Cambridge IELTS 20/IELTS 20 TEST $t" "$(b 20)" "Test $t"
done

echo "books/ ready: $(find "$DEST" -name '*.pdf' | wc -l) PDFs, $(find "$DEST" -name '*.epub' | wc -l) EPUBs, $(find "$DEST" -name '*.mp3' | wc -l) audio tracks"

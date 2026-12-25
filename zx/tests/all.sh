#!/bin/sh
# Builds both tapes, loads them in an emulated Spectrum and plays everything. About two minutes; `all.sh quick` leaves out the sabotage.
# Every line is one test. The exit code is not 0 when anything went wrong.
cd "$(dirname "$0")/.." || exit 1
PATH="$PWD/.venv/bin:$PATH"; T=build/traces; mkdir -p $T
python tools/build.py || exit 1
for m in 48 128 tap; do echo $m; done | xargs -P3 -L1 python tests/play.py > /dev/null || exit 1
wrong=0
run() { echo "$1" >> build/jobs.txt; }
: > build/jobs.txt; : > build/late.txt
run "python tests/test_walk.py sk"; run "python tests/test_walk.py en"; run "python tests/test_walk.py sk 128"; run "python tests/test_walk.py en 128"; run "python tests/test_walk.py en 'Didaktik M'"
run "python tests/test_rom.py"
for m in 48 128; do run "python tests/test_tape.py $m"; run "python tests/test_memory.py $m"; run "python tests/test_details.py $m"; done
run "python tests/test_save.py tape"; run "python tests/test_save.py keys 48 128 sk"; run "python tests/test_save.py keys 128 48 en"
run "python tests/test_save.py keys 128 128 sk"; run "python tests/test_save.py keys 'Didaktik M' 48 en"
run "python tests/test_stripes.py"; run "python tests/test_texts.py"; run "python tests/test_random.py"; run "python tests/test_sound.py"; run "python tests/test_sound.py 128"
for m in chip small title won; do run "python tests/test_music.py $m"; done
for i in 1 2 3; do run "python tests/test_keys.py $i"; done
run "python tests/test_field.py 2026-12-25 14 1"; run "python tests/test_field.py 2027-01-10 14 97"; run "python tests/test_field.py 2030-02-27 14 131"
run "node tests/trace.mjs build/web.mjs 2026-12-25 0 1 4000 0 en '{}' human > $T/human.json && python tests/test_session.py $T/human.json 2026-12-25 48 en"
run "node tests/trace.mjs build/web.mjs 2026-12-25 0 1 4000 0 en '{}' human > $T/human128.json && python tests/test_session.py $T/human128.json 2026-12-25 128 sk"
i=0
while read -r d l p s; do i=$((i + 1))
  run "node tests/trace.mjs build/web.mjs $d $l $p 6000 0 en '$s' > $T/game-$i.json && python tests/test_rules.py $T/game-$i.json $d $l '$s'$(case $i in 5|20|22|26) echo " && python tests/test_save.py game $T/game-$i.json $d $l '$s'";; esac)"
done < tests/games.txt
i=0
while read -r d l p s; do i=$((i + 1))
  run "node tests/trace.mjs build/web.mjs $d $l $p 1500 7 $s '{\"green\":1}' > $T/picture-$i.json && python tests/test_picture.py $T/picture-$i.json $d $l $([ "$s" = sk ] && echo sk) 1"
done < tests/pictures.txt
for l in sk en; do                                          # these need what the walks and the music leave behind
  echo "node tests/test_page.mjs build/walk-$l.json" >> build/late.txt
  if [ -f build/chips/zx.h ]; then echo "python tests/test_second.py $l" >> build/late.txt; else echo "no build/chips, the second emulator is left out"; fi
done
for list in build/jobs.txt build/late.txt; do python - $list <<'PY' || wrong=1
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
def job(line):
    done = subprocess.run(['bash', '-o', 'pipefail', '-c', line], capture_output=True, text=True)
    text = (done.stdout + (done.stderr if done.returncode else '')).strip().splitlines()
    print('ok   ' if not done.returncode else 'WRONG', line.split('tests/test_')[-1].replace('build/traces/', '').strip(), '|', text[-1][:200] if text else '', flush=True)
    return done.returncode
with ThreadPoolExecutor(6) as pool:
    sys.exit(any(list(pool.map(job, open(sys.argv[1]).read().splitlines()))))
PY
done
[ "$1" = quick ] || python tests/test_sabotage.py || wrong=1
[ $wrong = 0 ] && echo "everything is right" || echo "SOMETHING IS WRONG"
exit $wrong

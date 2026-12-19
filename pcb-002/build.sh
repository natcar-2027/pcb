#!/bin/sh
# Rebuild pcb-002 from gen.py.  Needs KiCad 10's Python (pcbnew).
#   PY=python-with-pcbnew ./build.sh            reuse the saved routing in route.ses
#   ROUTE=1 JAVA=java FREEROUTING=/path/freerouting.jar PY=... ./build.sh
#                                               autoroute again (needed after moving any part)
# Freerouting 2.1.0 is not deterministic and often leaves a few nets open: run
# verify.py afterwards and route again (or try another PASSES) until it passes.
set -e
cd "$(dirname "$0")"
PY=${PY:-python3}
$PY gen.py place
if [ "${ROUTE:-0}" = 1 ]; then
    $PY gen.py dsn
    rm -f route.ses
    ${JAVA:-java} -Djava.awt.headless=true -jar "$FREEROUTING" -de power.dsn -do route.ses -mp ${PASSES:-70} -mt 1 --gui.enabled=false
    rm -f power.dsn freerouting.json
fi
cp route.ses power.ses
$PY gen.py ses
rm -f power.ses

#!/bin/zsh
# Makes everything in hardware/ from design.py, and stops if KiCad finds a problem.
set -e
cd "$(dirname "$0")"
K=../kicad/motion_tracker
T=$(mktemp -d)
python3 make_sch.py
./kicad.sh sch erc --severity-all --exit-code-violations -o $T/erc.rpt $K.kicad_sch || { cat $T/erc.rpt; exit 1; }
./kicad.sh python make_pcb.py | grep -v "memory leak"
./kicad.sh python route.py | grep -v "memory leak"
./kicad.sh pcb drc --severity-all --schematic-parity --exit-code-violations -o $T/drc.rpt $K.kicad_pcb || { cat $T/drc.rpt; exit 1; }

./kicad.sh python export.py | grep -v "memory leak"
mkdir -p $T/g ../images
./kicad.sh pcb export gerbers --use-drill-file-origin --subtract-soldermask -l F.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts -o $T/g/ $K.kicad_pcb > $T/1 &
./kicad.sh pcb export drill --drill-origin plot --excellon-separate-th -o $T/g/ $K.kicad_pcb > $T/2 &
./kicad.sh sch export pdf -o ../schematic.pdf $K.kicad_sch > $T/3 &
./kicad.sh pcb render --side top -w 1600 --height 1050 --zoom 1.25 --quality basic -o ../images/board-top.png $K.kicad_pcb > $T/4 &
./kicad.sh pcb render --side bottom -w 1600 --height 1050 --zoom 1.25 --quality basic -o ../images/board-back.png $K.kicad_pcb > $T/5 &
wait
rm -f ../jlcpcb/motion_tracker-gerbers.zip
zip -qj ../jlcpcb/motion_tracker-gerbers.zip $T/g/*
unzip -l ../jlcpcb/motion_tracker-gerbers.zip

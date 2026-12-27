#!/bin/bash
# Step 2: the native Metal driver. WORK/metal holds NativeMetal (patched) and mesa at the commit named in metal/build.py.
set -euo pipefail; . "$(dirname "$0")/env.sh"; export PATH=$U/.cache/mesa-venv/bin:$PATH; M=$W/metal; cd $M/NativeMetal
# Check the command stream on the Mac first: no 7xx-only or protected registers.
T=$(mktemp -d); P=cpp/pm4-a650
for f in $P/src/*.cpp $P/tests/pm4_a650_test.cpp; do clang++ -std=c++20 -O1 -g -fsanitize=address,undefined -Wno-everything -Ischema/include -I$P/include \
  -Icpp/pm4-a740/third_party/mesa-registers/generated -c $f -o $T/$(basename $f).o & done; wait
clang++ -fsanitize=address,undefined $T/*.o -o $T/t; $T/t | tail -3
python3 $D/tools/ipados17/metal/build.py --metal-src $M/NativeMetal --mesa-src $M/mesa --mesa-build $M/mesa-build --out $M/out --cargo-target-dir $M/cargo-target
echo METAL_OK

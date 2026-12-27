#!/bin/bash
# Step 0: the boot firmware and menu. Run scripts/prepare-uefi.py first.
set -euo pipefail; . "$(dirname "$0")/env.sh"; python3.14 $D/tools/ipados17/build-firmware.py; echo FIRMWARE_OK

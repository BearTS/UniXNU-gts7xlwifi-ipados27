// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include <stdint.h>
// The iPadOS partition split off the tail of Android's userdata on the 128 GB SM-T970 (4096-byte LBAs on LUN 0).
// Keep in step with [userdata] in board.toml. Any other size or place is refused.
static constexpr char kDualBootPartition[] = "unixnu";
#ifdef UFS_TEST_FIRST_LBA   // host tests with a small synthetic disk only
static constexpr uint64_t kDualBootFirst = UFS_TEST_FIRST_LBA, kDualBootLast = UFS_TEST_LAST_LBA;
#else
static constexpr uint64_t kDualBootFirst = 13621760ULL, kDualBootLast = 31218431ULL;
#endif

static constexpr bool dualBootGeometry (uint64_t first, uint64_t last)
{
  return first == kDualBootFirst && last == kDualBootLast;
}

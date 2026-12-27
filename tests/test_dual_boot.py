"""Host checks for the dual-boot layout. Run: python3 -m unittest discover tests"""
from pathlib import Path
import importlib.util
import re
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
UFS = ROOT / 'drivers/ShengUfs'
# Android's own last block after the split, and the disk's last usable block.
ANDROID_FIRST, ANDROID_LAST, DISK_LAST = 3136000, 13621759, 31218682


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem.replace('-', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DualBootTest(unittest.TestCase):
    def setUp(self):
        self.board = tomllib.loads((ROOT / 'board.toml').read_text())
        self.first, self.last = (self.board['userdata'][k] for k in ('first_lba', 'last_lba'))

    def test_partition_values_agree(self):
        text = (UFS / 'DualBoot.h').read_text()
        self.assertIn(f'kDualBootFirst = {self.first}ULL, kDualBootLast = {self.last}ULL', text)
        self.assertEqual(self.first, ANDROID_LAST + 1)
        self.assertLessEqual(self.last, DISK_LAST)
        self.assertEqual((self.last - self.first + 1) * 4096, 72_075_968_512)
        log = load(ROOT / 'tools/read-boot-log.py')
        self.assertEqual(log.DEFAULT_FIRST_LBA, self.first)
        self.assertEqual(log.DEFAULT_FIRST_LBA + log.DEFAULT_SKIP + log.DEFAULT_COUNT - 1, self.last)

    def test_image_and_data_fit(self):
        root = load(ROOT / 'tools/ipados27/root27.py')
        self.assertEqual(root.PARTITION, (self.last - self.first + 1) * 4096)
        reserve = re.search(r'kDefaultReserveMiB = (\d+)', (UFS / 'NativeUfs.cpp').read_text())
        self.assertEqual(root.RESERVE, int(reserve.group(1)) << 20)
        self.assertTrue(root.fits(15_600_000_000))
        self.assertFalse(root.fits(45_000_000_000))

    def test_only_one_guarded_write_command(self):
        text = (UFS / 'RootCommands.h').read_text()
        self.assertEqual(text.count('{ 0x2a,'), 1)
        body = text[text.index('static IOReturn hostWrite4k ('):]
        self.assertRegex(body, r'^[^\n]*\n\{\n  if \(!hostOwned \(lba, blocks\)\) return kIOReturnNotPermitted;')
        for path in UFS.glob('*.[hc]*'):
            if path.name != 'RootCommands.h':
                self.assertNotIn('0x2a,', path.read_text(), path.name)
        self.assertNotIn('UFS_TEST_', ''.join(p.read_text() for p in UFS.glob('*.[hc]*') if p.name != 'DualBoot.h'))

    def test_boot_lines(self):
        menu = tomllib.loads((ROOT / 'docs/menu/unixnu-dualboot.toml').read_text())
        lines = [e['args'] for e in menu['entry'] if e['type'] == 'xnu'] + [' '.join(self.board['payload']['kernel_args'])]
        self.assertEqual(len(lines), 3)
        for line in lines:
            keys = [word.split('=')[0] for word in line.split()]
            self.assertLessEqual(len(line), 1000)
            self.assertEqual(len(keys), len(set(keys)))
            self.assertIn('data-persist=2', line.split())
            self.assertFalse({'data-reset', 'log-reserve', 't970-ufs-data'} & set(keys))

    def test_driver_host_tests(self):
        with tempfile.TemporaryDirectory() as temp:
            flags = ['-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-fsanitize=address,undefined']
            for name in ('RootCommands', 'RootLayout'):
                subprocess.run(['clang++', *flags, f'-I{ROOT}/tests/include', str(UFS / f'tests/{name}.cpp'), '-o', f'{temp}/{name}'], check=True)
                subprocess.run([f'{temp}/{name}'], check=True, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    unittest.main()

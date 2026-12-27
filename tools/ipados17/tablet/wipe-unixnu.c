// Discard the whole unixnu partition; refuses any device that is not exactly its size.
#include <stdio.h>
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
int main(int c, char **v) {
  uint64_t n = 0, r[2]; int fd = c == 2 ? open(v[1], O_RDWR | O_EXCL) : -1;
  if (fd < 0 || ioctl(fd, 0x80081272, &n) || n != 72075968512ull) { printf("refused %llu\n", (unsigned long long)n); return 1; }
  r[0] = 0; r[1] = n; if (ioctl(fd, 0x1277, r)) { perror("discard"); return 1; } fsync(fd); return 0;
}

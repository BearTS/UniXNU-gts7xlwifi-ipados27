# What we learned: iPadOS 17.7.11 on the SM-T970

Seen on one real tablet, 27 and 28 December 2026. "Cause" is used only where a fix or a log confirmed it.

## State

| Part | State |
| --- | --- |
| Start, touch, brightness | Works |
| Native Metal (`t970-nm=1`) | Works, clearly smoother than the metal2vulkan and Turnip path |
| Rotation | Works in all directions with the settings below |
| Wallpaper | Shows (PNG copy) |
| Add New Wallpaper screen | **Restarts the tablet.** Not solved |
| Split View, Slide Over | **Missing.** The switch is in Settings but the three dots never appear. Not looked into; the device tree we supply has few of the `/product` features a real iPad has, so start there |
| Wi-Fi, Bluetooth, sound | Drivers start. Joining a network, pairing and audible sound were not checked on this build |
| FairPlay apps (Netflix and others) | Do not work. They need Apple hardware keys this tablet does not have |

## Rotation

The panel is wired landscape (2800x1752), and iPadOS takes a panel's own direction as portrait. Turning only the touch or only the
picture is not enough. Three things have to agree:

1. **Picture.** `/chosen display-rotation` = 90 degrees. libMobileGestalt reads it as `main-screen-orientation` and QuartzCore turns the
   screen. It must be there before launchd starts. Without it the UI is a quarter turn off, and widgets overlap because a tall layout
   is put on a wide screen.
2. **Tilt.** Accelerometer axes `0x188`. The first guess, `0x1ac`, is upside down in x and y once the screen is turned.
3. **Touch.** No swap or mirror. An unturned screen needs `t970-touch-xform=5`.

`t970-rot=1` sets all three. Our first try set the property after an early `return` in `LegacyDisplayProbe.cpp`, so it never ran:
touch turned and the picture did not. The log row `screen turned 90` now shows that it was published.

UniXNU's odin3 port reports that every frame is refused with this property. That does not happen here: 891 of 891 frames accepted.

## Motion sensors

The accelerometer (lsm6dso) sits behind Qualcomm's sensor hub (SLPI). `t970-sensors=85` turns it on. Four things were needed:

1. **A file server.** The hub reads its settings over FastRPC, a job Android's `sscrpcd` does. `T970RpcFs.c` answers from memory with a
   pack of the tablet's own files (`make-sensor-pack.py`).
2. **Power.** Regulator L8 of the PM8150A (`ldoc8`, 1800 mV) must be on before the hub starts. Without it the hub crashes in
   `sns_thread_manager.c:437`. That looked like a slow file server, but 2,024 requests finished in under 2 seconds.
3. **Patience.** Asking for samples as soon as the sensor is found crashes the hub with "Max reset tried". Waiting 6 seconds
   (`t970-sensors-wait`) fixes it.
4. **GPIO 123** is the sensor's data-ready line. Leave it alone.

## Graphics

- Texture compression (UBWC) is off in native Metal by default; `nm-ubwc=1` turns it on. It was switched off while chasing sudden bus
  resets. It was not proven to cause them.
- The wallpaper is HEIC and iPadOS 17 cannot decode it here. The add-on carries a PNG made from the same system image.
- Opening Add New Wallpaper ends in a NoC (memory bus) error and a reset, with nothing in the kernel log. Compression, low memory
  and the HEIC decoder were each ruled out. Next to try, one at a time: `t970-gpu-unstick=0`, `pipa-gpu-perf=4`, `pipa-ddr-vote=0`.
- `t970-icon-memory.patch` raises the memory limit that kept Home Screen icons from being drawn.

## Boot and storage

- Samsung's bootloader repeats recovery until restart reason 0x14 is stored. `RestartReasonDxe` does that before each restart.
- The Power key arrives in the menu as scan code 0x80.
- Arguments for one menu entry must stay within 1023 bytes. `iPadOS 17` uses 1011.
- Baseband Guard on this Android stops root from writing `unixnu`. Write it from TWRP. `recovery` can be written from Android.
- `diag-export=240` keeps the log for `tools/read-boot-log.py`. `tools/ipados17/record-usb.py` records it live over USB.

## 17 or 27

iPadOS 27.0.1 also started on this tablet, but it was much slower and restarted by itself. Work on 27 moves to a separate NamiOS port.

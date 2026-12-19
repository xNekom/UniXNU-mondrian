# Key evidence: `clocks_on()` did run successfully once (2026-11-09 15:55)

> This is the decisive finding of the round-4 localisation; it corrects the direction assumed in the first 3 rounds.

## The evidence itself (`evidence/usblog-20261108-213652/console.log:240`)

```
PONG APFS: SystemOS UUID appeared; rechecking IOMedia
goodix: clocks stay off: 0 0x80000002 0x4220          ← clocks_on() ran to completion and printed
K60 USBLOG: st=2 ev=0 cfg=0 dtr=0 fl=0                ← USB has not enumerated yet (st=2)
goodix: no valid firmware version: 00 00...
Pong touch: Goodix initialization failed; normal UI boot continues
K60 USBLOG: bus reset                                 ← USB only starts enumerating after this
```

## Three key inferences

### Inference 1: the three CBCR reads in `clocks_on()` are **safe**
History proves `rd(GCC_QUP0_M_AHB_CBCR)` (`gcc+0x27004`), `rd(GCC_QUP0_S_AHB_CBCR)` (`gcc+0x27008`),
`rd(GCC_QUP0_SE4_CBCR)` (`gcc+0x274dc`) **executed without hanging**, and after returning false it fell through to bitbang safely.

### Inference 2: `clocks_on()` returning false **does not hang**, it reaches bitbang safely
The historical log proves it: `clocks stay off` → `no valid firmware version` (bitbang probe) →
`Goodix initialization failed; normal UI boot continues` → the system keeps booting.
**A perfect closed loop, no hang.**

### Inference 3: **a 0 log ≠ a hang in clocks_on**
This is the most important correction. The touch driver runs early in `bsd_init`, when **the USB console has not enumerated yet** (`st=2`).
So:
- **If it does not hang**: once USB is up it replays the ring and the log is visible (that is what history shows)
- **If it hangs**: USB never comes up and the log is 0 bytes — but **the hang can be anywhere**

## So the new investigation direction

| Earlier assumption | Current assessment |
|---|---|
| S1: the first read of CORE/CORE_2X hangs | **still possible** (no historical evidence for those two addresses), but not the only one |
| S2: io_supply_on writing RSC hangs | **still possible** |
| S3: geni_spi_init accessing the SE hangs | **still possible** |

**Key: add printfs that write into the ring at the earliest stage, instead of relying on the USB console.**

## What must be done next (the only correct path)

Add a printf before **every key step** of `pong_goodix_init()` and `touch_thread()`,
and **confirm those printfs are recorded in the ring and replayed later even if USB never comes up**.

The concrete markers (in order):
```c
pong_goodix_init() {
    printf("Pong touch: init entered\n");        ← marker 1
    ...
    if (!configuration()) {...}
    printf("Pong touch: configuration ok\n");     ← marker 2
    kernel_thread_start(touch_thread, ...);
}

touch_thread() {
    printf("Pong touch: thread entered\n");       ← marker 3 (key! tells whether the thread started)
    tlmm=ml_io_map(...);
    printf("Pong touch: io_map done\n");          ← marker 4
    if (!bring_up()) {...}
}

bring_up() {
    printf("Pong touch: bring_up entered\n");     ← marker 5
    gpio_output(PIN_RESET,...);
    printf("Pong touch: reset pin done\n");       ← marker 6
    if (clocks_on()) {
        printf("Pong touch: clocks_on returned true\n");  ← marker 7
        ...
        const char *problem=geni_spi_init(...);
        printf("Pong touch: geni_spi_init done: %s\n", problem?problem:"ok"); ← marker 8
```

**After boot, the last marker that appears is where it hung.**

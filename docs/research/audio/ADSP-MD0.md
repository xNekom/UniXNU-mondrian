# The address shape of md0: what the device writes in is a kernel VA, not a physical address

`mdevadd()` in `bsd/dev/memdev.c` receives a **page number**, and uses the number after `vmd0=` verbatim
as a kernel virtual address. Two places verbatim (the `CONFIG_MEMDEV_INSECURE` parse path, the same copy in the omap4 tree):

```c
dev = mdevadd(devid, base >> 12, (unsigned)size >> 12, phys);   /* Go add the device */
```

```c
printf("Added memory device md%x/rmd%x (%08X/%08X) at %016llX for %016llX\n",
    devid, devid, mdev[devid].mdBDev, mdev[devid].mdCDev, base << 12, (uint64_t)size << 12);
```

Measured on the board (the log before `usblog-20261113-124204`):

```
Added memory device md0/rmd0 (...) at FFFFFFF0083B5000 for FFFFFFF00A3B5000
```

So:

- the `vmd0` value the firmware passed in is `0xfffffff0083b5000`, i.e. **physical `0x83b5000` + the kernel segment
  offset `0xfffffff000000000`**;
- at `bsd_init` that VA **has no page-table mapping**, so a direct read gives `esr 0x96000004`
  (translation fault, level 0), `far 0x0010000fff0085b3`, with pc inside `k60_fat_open`;
- the correct approach is to subtract `0xfffffff000000000` from the `md0` value to get the physical address, then
  turn it into a readable kernel VA with `ml_io_map(phys, size)`, and only then hand it to the FAT reader.

The same `memdev.c` prints with `base << 12`, which proves it stores a VA page number rather than a physical page
number; the `mdPhys` flag is only set for physical memory disks such as `pmd0=`, and the board goes through `vmd0=`.

## The conversion must be done in units of pages

`mdevadd()`'s second argument is a page number, and `k60_adsp_note_window()` also receives page numbers
(measured `0xfffffff0083b5` and `0x2000`, the latter ×4096 = 32 MiB). Therefore:

```
phys_pages = va_pages - (0xfffffff000000000 >> 12)      /* = va_pages - 0xfffffff000000 */
phys       = phys_pages << 12
size_bytes = pages << 12
```

Shifting by `<< 12` first and then subtracting the byte constant underflows unsigned: that is exactly how the first
implementation got it wrong, producing `phys 0x10000fff0083b5`, with `ml_io_map` returning `0xfffffff8dd67b3b5` and then
`esr 0x96000010  far 0xfffffff8dd67b5b3`. Mixing page numbers with byte counts is the only trap at this layer.

## Large windows cannot use ml_io_map: io_submap is only 8 MiB

:



  goes through , so a 32 MiB ramdisk or a 51 MiB
ADSP carveout necessarily panics:



  goes through  (same file
:128), kernel_map is large enough, and it is the only workable mapping on this path.


## Large windows cannot use ml_io_map: io_submap is only 8 MiB

`osfmk/arm/io_map.c:65`:

```c
#define IO_MAP_SIZE            (8ul << 20)
```

`ml_io_map()` goes through `kmem_alloc(io_submap, ...)`, so a 32 MiB ramdisk or a 51 MiB
ADSP carveout necessarily panics:

```
K60PANICARGS kmem_alloc(0xfffffff16bfb9240, 33554432, 0x100021): failed with 3 @vm_kern.c:178
```

`ml_io_map_unmappable(phys, size, VM_WIMG_IO)` goes through `kmem_alloc(kernel_map, ...)` (same file
:128); kernel_map is large enough and it is the only workable mapping on this path.


## Mapping attributes: DDR must be cacheable, not device

The definitions in `osfmk/arm/memory_types.h`:

```c
#define VM_WIMG_DEFAULT  (VM_MEM_COHERENT)                                        // 0x2
#define VM_WIMG_IO       (VM_MEM_COHERENT | VM_MEM_NOT_CACHEABLE | VM_MEM_GUARDED) // 0x7
```

I first passed `0x4` as "IO space" (neither DEFAULT nor IO, only the GUARDED bit), so the attributes `pmap_map`
produced were illegal, and the very first read of the FAT boot signature was a **synchronous external abort**:

```
esr: 0x96000010   far: 0xfffffff90efbf1fe   (mapped base + 0x1FE)
```

The ramdisk and the ADSP carveout are both DDR, so the correct attribute is `VM_WIMG_DEFAULT` (0x2); only real
register/device windows use `VM_WIMG_IO` (0x7).

# Xiaomi Renoir device trees - Linux 7.3

Device tree sources for the Xiaomi Mi 11 Lite 5G (renoir), based on the
Qualcomm Snapdragon 780G (SM7350 / Shima) platform.

The Shima base device tree and Renoir board overlay are configured for the
Lahaina build target (CONFIG_ARCH_LAHAINA).

## Build

Use a matching Linux 7.3 kernel source tree. Place the kernel and devicetrees
checkouts alongside each other:

```
workspace/
|-- kernel/
`-- devicetrees/
```

Requirements: Bash, Clang and Python 3. The build uses the kernel's device tree
compiler and overlay tool when available; otherwise, a host C compiler, Flex
and Bison are required.

From the workspace directory:

```sh
bash devicetrees/tools/renoir/build-dt.sh
```

To specify a different kernel source or output directory, set KERNEL or OUT.
The CLANG, DTC and FDTOVERLAY variables can also specify tool executable paths.

## Build outputs

The standalone build writes to out-dt-renoir/ by default:

- shima.dtb - Shima base device tree.
- renoir-sm7350-overlay.dtbo - Renoir board overlay.
- renoir-merged.dtb - base device tree with the overlay applied.

The Kbuild target also provides shima-renoir-sm7350-overlay.dtb as the
combined device tree.

The raw DTB and DTBO files are not complete partition images. When integrating
them into a ROM, preserve its required device tree table format and entries.

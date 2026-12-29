# Xiaomi Renoir (SM7350/Shima) device trees for Linux 7.3

This release supports Renoir only. Its device tree is built from the Shima
base and Renoir overlay derived from the known 6.12 reference. The upstream
Qualcomm sources and binding examples remain available, but the Lahaina
Kbuild/Kleaf target selects only the Renoir DT artifacts.

The release cleanup changed the board selection, not the DT hardware graph.
The temporary Android boot tests use a v3 boot image containing the new kernel
and ramdisk; they retain the installed ROM vendor_boot and DTBO. Therefore
those tests are not hardware validation of the standalone DT artifacts here.
No phone access, partition write, vbmeta change or command-line change is part
of the DT build.

| Source | Exact provenance |
|---|---|
| Redwood 7.3 devicetrees (base of this branch) | 09512125a6627967cfba61ac0a37e377c6249671 |
| ianchb Renoir 6.12 devicetrees | ffb05ce6578bb3e848e698f1660b051aafde5e59 |
| ianchb SoC + embedded common reference kernel | 2def367fc074042753b206fcd03f5300bc1b29df |
| Redwood kernel before Renoir driver/binding ports | f9ce0f1bf1279b33824f85ce0f3ed1e955a28144 |

Only the 66-file recursive source closure for shima.dts and
renoir-sm7350-overlay.dtso is imported from the reference (831 kB rounded).
The board and SoC include each other normally, in qcom/renoir/ to avoid
shadowing the generic vendor files. Kbuild targets are registered under
the Renoir reference's CONFIG_ARCH_LAHAINA. The platform kernel needs genuine
clock/ICC implementations and their six Shima headers, and the secure CMA heap
type **and allocator** used for the secure display reservation. Changing a
numeric ID or using Yupik's device tree is not an alternative. Retaining a
firmware-facing WALT description does not enable a scheduler; configuration
remains the kernel build's responsibility.

## Build and reproduce

From the parent workspace containing kernel, modules and devicetrees:

    bash devicetrees/tools/renoir/build-dt.sh
    python3 devicetrees/tools/renoir/compare-reference.py out-dt-renoir
    python3 devicetrees/tools/renoir/source-coverage.py out-dt-renoir --kernel kernel --modules modules

The active Lahaina Kbuild emits shima.dtb, renoir-sm7350-overlay.dtbo and
shima-renoir-sm7350-overlay.dtb; the Kleaf Lahaina mapping lists only the base
and overlay. The standalone tool below also builds the offline merged DTB.

The build supports KERNEL, OUT (DT-specific output), CLANG (an executable, not
a directory), DTC and FDTOVERLAY overrides. It uses the target's built host
tools if present; otherwise it builds them from the same kernel with host C,
flex and bison (no second ARM64 kernel build). The compare step can fetch the
precise missing header blobs in a partial Git clone. It resolves vendor-over-
common includes and symlinks independently; it does not export the whole kernel.
If overriding DTC/FDTOVERLAY for the first command, export the same paths for
the comparison command.

| Verified file | Bytes | SHA-256 |
|---|---:|---|
| shima.dtb | 466850 | 38880ff4fae05764d941ba88bf0bb9016ea7b07acaa7ce37468dd54bfb28fd4d |
| renoir-sm7350-overlay.dtbo | 171609 | 23c17153b65870df041c2e4f061ed9cc24527d9ad3f268a988e069f876f4da0a |
| renoir-merged.dtb (offline comparison only) | 597705 | 429cfbc01f3e194d6f37b334ddd4a2bca5fec4e3e146513a8f0b29da70a18df5 |

All three matched byte-for-byte against a separate compilation of the
unmodified 6.12 sources with **their own** 31-entry external header closure.
345 base / 107 overlay dtc warnings also occur on the unmodified donor (these
are not a clean dt-schema result). The verifier parses the binaries, verifies
SoC 450/0x10000, Renoir overlay board 34/0 and Xiaomi 6/0, applies the overlay
with fdtoverlay, and checks the UFS and display SMMU routes, five K9 panel
variants, default panel, two TFA amplifiers, the disabled eMMC and PM8008J,
and SCM policy. The resulting graph has 3754 nodes and 17366 properties.

Raw DTB/DTBO are **not** partition images. Do not use Redwood's dtbo.img,
replace a multi-entry table with this lone overlay, or flash the merged test
blob. Integrating into a ROM requires verifying its own base/overlay table
selection, metadata, compression, retained other entries and boot header.

The compatible/source TSVs distinguish an explicit C match initializer from
a mere string, from no literal occurrence. Equivalent macro-based matches,
parent-owned subnodes, alternate compatible fallbacks and disabled build
options exist. Only a final artifact/module check and hardware test can confirm
an actual driver bind. Source coverage varies as other ported trees change.

## SCM policy (not an EDL guarantee)

Default uses exactly the reference /firmware/scm qcom,dload-mode = <&tcsr
0x13000>. The independent /soc/dload_mode node remains unchanged. No
qcom_scm.download_mode argument is added. An optional one-line patch lives
in patches/renoir/0001-optional-omit-scm-dload-property.patch; it is **not**
applied and is not needed for the reference-matching build.

On this *specific* platform 7.3 source, qcom_scm_find_dload_address tolerates a
missing property. qcom_scm_set_download_mode uses secure IO with an address,
else the SCM BOOT_SET_DLOAD_MODE service if available. The getter does not
have an equivalent fallback. Independently the /soc/dload_mode driver, if
built and bound, can invoke the setter at probe/panic/reboot depending on its
settings (drivers/power/reset/qcom-dload-mode.c). Thus removing a DT tuple is
not an EDL kill-switch. The optional branch was tested in an isolated temporary
source copy; use DT_SCM_POLICY=omit for verification and --expect-scm omit for
reference comparison in that copy only. The other entries are preserved;
removing an early phandle reference can renumber generated phandles, so the
comparison recompiles a separate reference with just that sole tuple omitted.

## Examples of hardware-specific 6.12 history retained

* 2e52d021, 3ae77fb8: RPMh regulators under apps DRV; GENI engine hierarchy.
* e9fdfa55, 6ab556e9: DDR/LLCC and shared EPSS L3 DCVS.
* ecd7d13b, d86e196a: QCA6490 PCIe resources and CNSS power sequencing.
* 2f7c5838, ab6f96be: WCD938x/TFA routes, stable codec I2C alias.
* 24feada1, 8a4ee237: display/UFS IOMMU layout and early splash mapping.
* 5909fdf7: disable unused PM8008J camera supply pair.
* ffb05ce6: secondary xHCI interrupter for USB audio.

These cases are why copying Redwood's M20 panels, storage PHY, audio codec
or WCN6750 board wiring simply on the basis of the SoC family is incorrect.

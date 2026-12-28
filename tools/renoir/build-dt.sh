#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Build only the Shima/Renoir pair. Never writes partitions or changes other boards.
set -euo pipefail
DT=$(cd "$(dirname "$0")/../.." && pwd)
TOP=$(dirname "$DT")
K=$(realpath -- "${KERNEL:-$TOP/kernel}")
OUT=$(realpath -m -- "${OUT:-$TOP/out-dt-renoir}")
CC=${CLANG:-clang}
mkdir -p "$OUT"
# Prefer the tools from the very same kernel that supplies the bindings.
DTC=${DTC:-$TOP/out/scripts/dtc/dtc}
FDTOVERLAY=${FDTOVERLAY:-$TOP/out/scripts/dtc/fdtoverlay}
if ! test -x "$DTC" || ! test -x "$FDTOVERLAY"; then
  S="$K/scripts/dtc"; B="$OUT/host"; mkdir -p "$B"
  test -f "$S/dtc.c" || { echo "missing target dtc sources: $S" >&2; exit 1; }
  flex -o "$B/dtc-lexer.lex.c" "$S/dtc-lexer.l"
  bison -d -o "$B/dtc-parser.tab.c" "$S/dtc-parser.y"
  args=(-O2 -DNO_YAML -I"$S" -I"$S/libfdt" -I"$B")
  objs=(dtc flattree fstree data livetree treesource srcpos checks util)
  src=(); for x in "${objs[@]}"; do src+=("$S/$x.c"); done
  "${HOSTCC:-cc}" "${args[@]}" "${src[@]}" "$B/dtc-lexer.lex.c" "$B/dtc-parser.tab.c" -o "$B/dtc"
  "${HOSTCC:-cc}" "${args[@]}" "$S/fdtoverlay.c" "$S/util.c" "$S"/libfdt/fdt*.c -o "$B/fdtoverlay"
  DTC="$B/dtc"; FDTOVERLAY="$B/fdtoverlay"
fi
# No donor fallback. The actual target must supply all driver-visible bindings.
for pair in 'shima.dts shima.dtb' 'renoir-sm7350-overlay.dtso renoir-sm7350-overlay.dtbo'; do
  read -r source object <<<"$pair"
  "$CC" -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
    -I"$DT/qcom/renoir" -I"$DT/qcom" -I"$K/include" \
    -I"$K/scripts/dtc/include-prefixes" -o "$OUT/$source.pp" "$DT/qcom/$source"
  "$DTC" -@ -I dts -O dtb -o "$OUT/$object" "$OUT/$source.pp" 2>"$OUT/$object.warnings" ||
    { cat "$OUT/$object.warnings" >&2; exit 1; }
done
"$FDTOVERLAY" -i "$OUT/shima.dtb" -o "$OUT/renoir-merged.dtb" "$OUT/renoir-sm7350-overlay.dtbo"
python3 "$DT/tools/renoir/verify-dt.py" "$OUT" --expect-scm "${DT_SCM_POLICY:-stock}"

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Find explicit OF matches and other exact references, not proof of binding."""
import argparse,csv,json,os,re
from collections import defaultdict
from pathlib import Path
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("out",type=Path)
ap.add_argument("--kernel",type=Path,required=True);ap.add_argument("--modules",type=Path,required=True)
a=ap.parse_args(); hits=defaultdict(set); literal=defaultdict(set)
nodes=list(csv.DictReader((a.out/"compatible-nodes.tsv").open(),delimiter="\t"))
enabled={n["compatible"].encode() for n in nodes if n["enabled_in_tree"]=="yes"}
quoted=re.compile(rb'"([^"\n]{1,128})"'); match=re.compile(rb'\.compatible\s*=\s*"([^"]{1,128})"')
for base,label in [(a.kernel/"drivers","kernel/drivers"),(a.kernel/"arch/arm64","kernel/arch/arm64"),(a.modules,"modules")]:
    for dirname,dirs,files in os.walk(base):
        dirs[:]=[d for d in dirs if d not in {".git","Documentation","testing","tests","unittests","selftests","out","dist"}]
        for n in files:
            if not n.endswith((".c",".h")):continue
            p=Path(dirname)/n
            if p.is_symlink():continue
            # Exact C strings only. Macro-generated match tables may not appear literally.
            data=p.read_bytes(); key=str(Path(label)/p.relative_to(base))
            if b'"' not in data:continue
            for v in set(quoted.findall(data)) & enabled: literal[v].add(key)
            if b"compatible" in data:
                for v in set(match.findall(data)) & enabled: hits[v].add(key)
def rank(typ):
    return "explicit_of_match" if hits[typ] else "other_literal" if literal[typ] else "not_seen_literal"
with (a.out/"compatible-source-coverage.tsv").open("w") as f:
    f.write("compatible\tsource_evidence\tpaths\n")
    for t in sorted(enabled):
        f.write(t.decode()+"\t"+rank(t)+"\t"+";".join(sorted(hits[t] or literal[t]))+"\n")
by_node=defaultdict(list)
for n in nodes:
    if n['enabled_in_tree']=='yes': by_node[n['path']].append(n['compatible'].encode())
counts={v:0 for v in ["explicit_of_match","other_literal","not_seen_literal"]}
for t in enabled: counts[rank(t)]+=1
ncounts=dict.fromkeys(counts,0)
with (a.out/"node-source-coverage.tsv").open("w") as f:
    f.write("path\tbest_source_evidence\tcompatible_chain\n")
    for n,types in sorted(by_node.items()):
        best=next((r for r in counts if any(rank(t)==r for t in types)))
        ncounts[best]+=1
        f.write(n+"\t"+best+"\t"+";".join(t.decode() for t in types)+"\n")
out={"scope":"source C/header text scan, not object/module/config/runtime evidence; child descriptions may not require a standalone driver","compatible_types":counts,"enabled_nodes_with_compatible":ncounts}
(a.out/"source-coverage.json").write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out))

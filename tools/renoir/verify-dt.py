#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Validate the actual base, overlay selectors, and applied Renoir hardware graph."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

def require(x, message):
    if not x:
        raise ValueError(message)

def cells(b):
    require(len(b) % 4 == 0, "truncated FDT cells")
    return list(struct.unpack(">%dI" % (len(b)//4), b))

def strings(b):
    return [s.decode("ascii") for s in b.rstrip(b"\x00").split(b"\x00")]

def fdt(blob):
    hdr = struct.unpack_from(">10I", blob)
    magic, size, off, st, _, version, _, _, stlen, slen = hdr
    require(magic == 0xd00dfeed and size <= len(blob) and
            off+slen <= size and st+stlen <= size and version >= 17, "invalid FDT")
    pos, end, paths, stack = off, off+slen, {}, []
    def z(start, stop):
        idx=blob.index(0,start,stop); return blob[start:idx].decode("ascii"),idx+1
    while pos < end:
        token=struct.unpack_from(">I",blob,pos)[0]; pos+=4
        if token == 1:
            name,pos=z(pos,end); pos=(pos+3)&~3
            path=stack[-1].rstrip("/")+"/"+name if stack else "/"
            require(path not in paths, "duplicate node "+path); paths[path]={}; stack.append(path)
        elif token == 2:
            stack.pop()
        elif token == 3:
            n,idx=struct.unpack_from(">II",blob,pos); pos+=8
            key,_=z(st+idx,st+stlen); require(pos+n<=end,"truncated property")
            require(key not in paths[stack[-1]], "duplicate property "+key)
            paths[stack[-1]][key]=blob[pos:pos+n]; pos=(pos+n+3)&~3
        elif token == 4:
            pass
        elif token == 9:
            require(not stack, "unexpected end of FDT"); return paths
        else: raise ValueError("invalid FDT token")
    raise ValueError("missing FDT_END")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--reference", type=Path, help="Independent build of the ianchb pair with 6.12 headers")
    ap.add_argument("--expect-scm", choices=["stock","omit"], default="stock")
    args=ap.parse_args()
    names=["shima.dtb","renoir-sm7350-overlay.dtbo","renoir-merged.dtb"]
    blobs=[(args.out/n).read_bytes() for n in names]
    base,ov,hw=map(fdt,blobs)
    require(cells(base["/"]["qcom,msm-id"])==[450,65536],"wrong Shima base MSM ID")
    require(cells(ov["/"]["qcom,msm-id"])==[450,65536] and cells(ov["/"]["qcom,board-id"])==[34,0] and cells(ov["/"]["xiaomi,board-id"])==[6,0],"wrong Renoir overlay selectors")
    def symbol(name):
        return strings(hw["/__symbols__"][name])[0]
    def props(name):
        return hw[symbol(name)]
    apps,ufs=props("apps_smmu"),props("ufshc_mem")
    appsph=cells(apps["phandle"])[0]
    require(strings(apps["compatible"])==["qcom,qsmmu-v500"],"wrong Apps SMMU binding")
    require(cells(ufs["iommus"])==[appsph,0x80,0],"wrong UFS SMMU specifier")
    require("qcom,ufs-phy-qmp-v4-lahaina" in strings(props("ufsphy_mem")["compatible"]),"wrong UFS PHY")
    require(any(x.get("iommus")==struct.pack(">3I",appsph,0x800,0x402) for x in hw.values()), "missing display SMMU stream")
    require(strings(props("sdhc_1")["status"])==["disabled"],"unused eMMC enabled")
    for s in ["pm8008j_chip","pm8008j_ldo"]:
        require(strings(props(s)["status"])==["disabled"],"unused second PM8008 enabled")
    panels=sorted(k for k in hw["/__symbols__"] if k.startswith("dsi_k9_") and k.endswith("_dsc_cmd"))
    require(len(panels)==5, "incomplete K9 panel set")
    require(any(x.get("qcom,dsi-default-panel")==props("dsi_k9_36_02_0a_dsc_cmd")["phandle"] for x in hw.values()), "wrong default K9 panel")
    require(sum(b"tfa,tfa98xx\0" in x.get("compatible",b"") for x in hw.values())==2,"wrong TFA stereo hardware")
    require(not any(s in blobs[2].lower() for s in [b"qcom,yupik\0",b"mdss_dsi_m20_",b"xiaomi,redwood\0"]),"Redwood identity in merged DT")
    scm=props("qcom_scm").get("qcom,dload-mode")
    require((cells(scm)==[cells(props("tcsr")["phandle"])[0],0x13000] if scm is not None else False) if args.expect_scm=="stock" else scm is None, "wrong selected SCM policy")
    require(b"qcom_scm.download_mode=" not in hw.get("/chosen",{}).get("bootargs",b""),"unexpected SCM command line override")
    def active(p):
        while p:
            if hw[p].get("status",b"okay\0") not in [b"okay\0",b"ok\0"]: return False
            p=p.rsplit("/",1)[0] or ("/" if p!="/" else "")
        return True
    matrix=[]
    for p,propset in sorted(hw.items()):
        if "compatible" in propset and not p.startswith("/__"):
            for typ in strings(propset["compatible"]):
                matrix.append((p,"yes" if active(p) else "no",typ))
    (args.out/"compatible-nodes.tsv").write_text("path\tenabled_in_tree\tcompatible\n"+"".join("\t".join(row)+"\n" for row in matrix))
    result={"scope":"offline FDT; no proof of driver binding, Android boot, or on-device test",
            "outputs":{n:{"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest()} for n,blob in zip(names,blobs)},
            "merged_nodes":len(hw),"merged_properties":sum(map(len,hw.values())),"k9_panels":panels,
            "scm_policy":args.expect_scm,"compatible_rows":len(matrix),"distinct_enabled_compatibles":len({t for p,e,t in matrix if e=="yes"})}
    if args.reference:
        for idx,name in enumerate(names):
            ref=fdt((args.reference/name).read_bytes()); candidate=[base,ov,hw][idx]
            require(candidate==ref, "target/reference differ in properties for "+name)
        result["reference_comparison"]="all nodes and all properties match the independently compiled, selected reference policy"
    (args.out/"validation.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recreate exact private QA asset alternatives from authorized local inputs; no upload or APK release."""
import argparse,hashlib,json,pathlib,sqlite3,subprocess,sys,zlib
import PIL,fontTools
P=pathlib.Path
ROOT=P(__file__).resolve().parents[1]
def sha(p):
    d=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):d.update(b)
    return d.hexdigest()
SOURCE={
"tools/audit_pinned_locale_names.py":"6b22c713d2a08bf002edebc20d67c696ac49ee4c112c302db4bf805394133c65",
"tools/repair_gto_locale_residuals.py":"1ebc33c7149695e24bb08795dd0337caacbab50b1a188476e3eb1a2231156175",
"tools/prepare_gto_original_ui_option.py":"5df073ca35f5df80ddbeb417da27e690b9d8675289f701c393c41fd19d030284",
"docs/GTO_V27_CREDITED_TEXTURE_SOURCE_INDEX.json":"1a8c6cbebc3b1113a83da44ede59f3d601736a21b787cbcf31e07800a634c521",
"tools/prepare_gto_locale_font_fallback.py":"50a96b682ab7a4202c076a83c153b5399f4a80d394f90b99f1699b4019f156ec",
"tools/repair_gto_menu_locale.py":"0c487237f7cfbf78484619782501ad1c87b92857737b35748742f5f3e7034105",
"tools/prepare_gto_reference_thumbnails.py":"0d165764a2e8104ab4a6a1bedb072095e62d32ed86ed4f43fc0d0fa8c777cdb6",
"tools/prepare_gto_reference_delta.py":"84264c168f9440e89e86cb5876e0fcb41c17ec8a2650426a35649d55a76079ea",
}
INPUT={"base":"c8848bfd271d97659e50a02ea41b7c5e1cfa611cf63085daed2a953e2cbb1035",
"delta":"ed3a0581c8b9a59d335a2b9bde8718447cd85408626a9487452615c20bf889f1",
"thai":"7c7ca57f69dc8b2a45e57e65ac57d266300a722d2a5c6a01efdc32e75425adca",
"logo":"986d9deea99b1132e9587bfa71702ebb951fd554d8f958041e2a186ff132f054",
"math_font":"8242bd1e55368b27e32455260754cf9aa58f3ad7ea80664b66c21f1b09910d6c",
"math_license":"075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"}
OUTPUT={
"pinned_names_QA_ONLY.cdb":"ca52a03a08a4d262bb04c882a0d806e2958b20972b46bab77e21843ac3343c9e",
"locale_residual_V2_QA_ONLY.cdb":"d6bd699c97f1d0ffe1492c2147d2652e3c68621ccfddb0f2451abc213efadfca",
"original_ui_V2_base_QA_ONLY.zip":"60aa75a294294810c2e040792bf05ef12b25f9eddbda1c602a1d1003efc60153",
"original_ui_V2_delta_QA_ONLY.zip":"71576b2866e23c827cb1296d15c2b74dd2c6677719a11e111ab3b4cdaacdfe1e",
"font_fallback_QA_ONLY.zip":"21df3df8ab54e90d54ef17b2a1892c7b4f9855d7658724e082ae56dcd4bf1d6a",
"menu_complete_V2_QA_ONLY.zip":"79eed68073387e7bf22990416b3f0f21968f109c1a72c6d08b7242b206091a70",
"reference_tiles_V2_QA_ONLY.zip":"0fda786d68ec0120c8f58a5b3d965efd6e5757534697383361d1b9c5cf9f9add",
"reference_delta_QA_ONLY.zip":"578ab45b0e147f5bcedb5029ad807cfaebf9934b105d6313e05a0ad309d2b903"}
def main():
    p=argparse.ArgumentParser()
    for k in ("base","delta","thai","logo","math-font","math-license","out"):p.add_argument("--"+k,type=P,required=True)
    a=p.parse_args()
    assert sys.version_info[:2]==(3,12) and PIL.__version__=="13.0.0" and fontTools.__version__=="4.61.1" and sqlite3.sqlite_version=="3.55.0" and zlib.ZLIB_VERSION=="1.4"
    for k,v in INPUT.items():assert sha(getattr(a,k))==v,k
    for k,v in SOURCE.items():assert sha(ROOT/k)==v,k
    out=a.out.resolve();assert not out.exists();out.mkdir(parents=True)
    log=[]
    def p(n):return out/n
    def run(script,args,expected):
        subprocess.run([sys.executable,str(ROOT/"tools"/script),*map(str,args)],check=True)
        for n in expected:
            actual=sha(p(n));assert actual==OUTPUT[n],(n,actual,OUTPUT[n])
            print("Exact recovered",n,actual,flush=True);log.append({"name":n,"sha256":actual,"bytes":p(n).stat().st_size})
    pin=p("pinned_names_QA_ONLY.cdb");loc=p("locale_residual_V2_QA_ONLY.cdb")
    ui=p("original_ui_V2_base_QA_ONLY.zip");delta=p("original_ui_V2_delta_QA_ONLY.zip")
    fonts=p("font_fallback_QA_ONLY.zip");menu=p("menu_complete_V2_QA_ONLY.zip");tiles=p("reference_tiles_V2_QA_ONLY.zip");merged=p("reference_delta_QA_ONLY.zip")
    run("audit_pinned_locale_names.py",["--base",a.base,"--delta",a.delta,"--thai",a.thai,"--report",p("pinned.json"),"--qa-overlay",pin,"--align-quoted-aliases"],[pin.name])
    run("repair_gto_locale_residuals.py",["--input",pin,"--output",loc,"--report",p("locale.json")],[loc.name])
    run("prepare_gto_original_ui_option.py",["--base",a.base,"--delta",a.delta,"--logo",a.logo,"--credit-index",ROOT/"docs/GTO_V27_CREDITED_TEXTURE_SOURCE_INDEX.json","--out-base",ui,"--out-delta",delta,"--report",p("ui.json")],[ui.name,delta.name])
    run("prepare_gto_locale_font_fallback.py",["--base",ui,"--locale",loc,"--math-font",a.math_font,"--math-license",a.math_license,"--out",fonts,"--report",p("fonts.json")],[fonts.name])
    run("repair_gto_menu_locale.py",["--base",fonts,"--out",menu,"--report",p("menu.json")],[menu.name])
    run("prepare_gto_reference_thumbnails.py",["--base",a.base,"--delta",a.delta,"--locale",loc,"--out",tiles,"--report",p("tiles.json")],[tiles.name])
    run("prepare_gto_reference_delta.py",["--delta",delta,"--tiles",tiles,"--locale",loc,"--out",merged,"--report",p("reference-delta.json")],[merged.name])
    report={"qa_only":True,"exact_output_count":len(log),"outputs":log,"no_delivery":True,
            "warning":"Private QA alternatives, not release, no device or rights approval. No upload or signing."}
    assert len(log)==len(OUTPUT)
    p("RECOVERY_EVIDENCE.json").write_text(json.dumps(report,indent=2)+"\n")
    print("PASS all eight exact private QA outputs recovered")
if __name__=="__main__":main()

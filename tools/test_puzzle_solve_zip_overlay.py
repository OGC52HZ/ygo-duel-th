# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local ZIP overlay regression. Synthetic bytes only; not an Android runtime test."""
import importlib.util, pathlib, sys, tempfile, types, zipfile, shutil
from pathlib import Path
root=Path(__file__).resolve().parent
target=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root/"android_gto_puzzle_solve_qa.py"
# Isolate the ZIP overlay from base generation, Android and PIL.
sys.modules["android_runtime_smoke"]=types.ModuleType("android_runtime_smoke")
modern=types.ModuleType("android_windbot_modern_qa")
modern.prepare=lambda base,prior,native:shutil.copyfile(base,prior)
sys.modules["android_windbot_modern_qa"]=modern
pil=types.ModuleType("PIL");pil.Image=pil.ImageChops=pil.ImageOps=None;sys.modules["PIL"]=pil
spec=importlib.util.spec_from_file_location("puzzle",target);qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)
qa.PUZZLE=root/"fixtures/QA_Original_OneTurn.lua"
if not qa.PUZZLE.is_file():qa.PUZZLE=root/"QA_Original_OneTurn.lua"
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp);base=tmp/"base.zip";out=tmp/"out.zip"
    original={
        "assets/index.txt":b"config\ndeck\n",
        "assets/filelist.txt":b"config\ndeck\nconfig/a.txt\ndeck/b.txt\n",
        "assets/indexu.txt":b"",
        "assets/filelistu.txt":b"",
        "assets/defaults/config/a.txt":b"a",
        "assets/defaults/deck/b.txt":b"b",
    }
    original["assets/defaults/config/strings.conf"]=b"!system 1701 x\n!system 1702 y\n!system 1157 z\n!system 42 keep\n"
    original.update({f"lib/arm64-v8a/libmock{i}.so":bytes([i])*2048 for i in range(8)})
    with zipfile.ZipFile(base,"w") as z:
        for name,b in original.items():z.writestr(name,b,compress_type=zipfile.ZIP_DEFLATED)
    baseline=base.read_bytes()
    qa.prepare(base,out,tmp)
    assert base.read_bytes()==baseline
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None and len(z.namelist())==len(original)+1
        assert z.read("assets/index.txt")==b"config\ndeck\npuzzles\n"
        assert z.read("assets/filelist.txt")==b"config\ndeck\npuzzles\nconfig/a.txt\ndeck/b.txt\npuzzles/QA_Original_OneTurn.lua\n"
        for n,b in original.items():
            if n not in {"assets/index.txt","assets/filelist.txt","assets/defaults/config/strings.conf"}:
                assert z.read(n)==b and z.getinfo(n).compress_type==zipfile.ZIP_DEFLATED
        assert z.read("assets/defaults/puzzles/QA_Original_OneTurn.lua")==qa.PUZZLE.read_bytes()
        assert z.read("assets/defaults/config/strings.conf")==b"!system 1701 QA VICTORY\n!system 1702 QA DEFEAT\n!system 1157 ATTACK\n!system 42 keep\n"
print("PASS synthetic ZIP regression: original input unchanged; 12 unrelated entries and compression preserved; manifests, three authored QA labels, fixture and CRC verified")

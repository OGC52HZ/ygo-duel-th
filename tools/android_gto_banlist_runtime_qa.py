#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native host selection and restriction handling using authored synthetic cards only."""
import argparse,hashlib,json,pathlib,time,tempfile,zipfile
from copy import copy
from PIL import Image,ImageChops
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
from android_windbot_integrated_qa import IDS
from android_windbot_deck_alias_qa import _ocr,_dropdown_row

def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/'stage.apk';modern.prepare(base,prior,native)
        prefix='assets/defaults/'
        listpath=prefix+'lflists/qa.lflist.conf'
        conf=prefix+'config/system.conf';strings=prefix+'config/strings.conf'
        rawlist=f'!QA LIMIT\n{IDS[0]} 0\n'.encode()
        with zipfile.ZipFile(prior) as q,zipfile.ZipFile(out,'w') as z:
            assert listpath not in q.namelist()
            for info in q.infolist():
                n=info.filename;b=q.read(n)
                if n==conf:
                    assert b'lastlflist =' not in b
                    b+=b'\nlastlflist = 0\nnoCheckDeckContent = 0\nnoCheckDeckSize = 0\n'
                elif n==strings:
                    assert b'!system 1407 QA STRING 1407\n' in b and b'!system 1219 QA STRING 1219\n' in b
                    b=b.replace(b'!system 1407 QA STRING 1407\n',b'!system 1407 QA FORBIDDEN %ls\n')
                    b=b.replace(b'!system 1219 QA STRING 1219\n',b'!system 1219 QA UNREADY\n')
                elif n=='assets/index.txt':
                    paths=set(b.decode().splitlines());paths.add('lflists');b=('\n'.join(sorted(paths))+'\n').encode()
                elif n=='assets/filelist.txt':
                    paths=set(b.decode().splitlines());paths|={'lflists','lflists/qa.lflist.conf'};b=('\n'.join(sorted(paths))+'\n').encode()
                z.writestr(copy(info),b)
            z.writestr(listpath,rawlist)
        with zipfile.ZipFile(out) as z:
            assert z.testzip() is None and z.read(listpath)==rawlist
            dirs=set(z.read('assets/index.txt').decode().splitlines())
            paths=set(z.read('assets/filelist.txt').decode().splitlines())
            actual={n[len(prefix):] for n in z.namelist() if n.startswith(prefix) and not n.endswith('/')}
            assert paths==dirs|actual and not dirs&actual
        print('PASS authored banlist fixture forbids exactly one synthetic stock-deck card; N/A control same deck')

def run(serial,api,page,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and int(a.text("getprop","ro.build.version.sdk"))==api
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("getconf","PAGE_SIZE")==str(page)
    assert 'arm64-v8a' in a.text('getprop','ro.product.cpu.abilist')
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    a.install(apk)
    def snap(name):
        p=out/(name+'.png');p.write_bytes(a.run('exec-out','screencap','-p').stdout)
        im=Image.open(p).convert('RGB');assert im.size==(1024,640);return im
    def tap(x,y,label,prev,minimum=300):
        a.shell('input','tap',str(x),str(y));time.sleep(2);im=snap(label)
        assert sum(max(c)>16 for c in ImageChops.difference(prev,im).getdata())>minimum, 'No observed change: '+label
        return im
    def wait_text(label,rect,expected,seconds=25,psm=7):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            im=snap(label);v=_ocr(im,rect,psm)
            if v==expected:return im
            time.sleep(1)
        raise AssertionError(('Expected exact actual UI label',expected,v))
    def menu_and_host(label):
        a.launch();a.wait_file('files/assets_copied',seconds=90)
        assert a.native_launch_observed()
        time.sleep(8);a.dismiss_immersive_intro()
        menu=snap(label+'-menu')
        green=sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())
        assert green>200000 and a.text('pidof',smoke.PKG)
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:menu=tap(562,367,label+'-dismissed',menu)
        lan=tap(510,280,label+'-lan',menu)
        return tap(735,137,label+'-host-settings',lan)
    try:
        host=menu_and_host('01-control')
        listrect=(465,137,595,159)
        assert _ocr(host,listrect)=='NA',('Fresh host default not N/A',_ocr(host,listrect))
        room=tap(635,505,'02-control-room',host)
        assert _ocr(room,(392,352,500,374))=='QA40','Wrong control deck'
        before=room.crop((519,185,540,205))
        a.shell('input','tap','490','312')
        ready=wait_text('03-control-ready',(442,301,539,324),'QAUNREADY')
        assert sum(max(c)>16 for c in ImageChops.difference(before,ready.crop((519,185,540,205))).getdata())>3
        print('PASS actual N/A (no banlist) host control accepts exact synthetic deck')
        # Stop only disposable test process to obtain fresh host screen, not user data.
        host=menu_and_host('04-restricted')
        assert _ocr(host,listrect)=='NA'
        opened=tap(609,148,'05-restricted-list',host,minimum=100)
        x,y=_dropdown_row(opened,(245,270,780,370),'QALIMIT')
        selected=tap(x,y,'06-restricted-selected',opened,minimum=100)
        assert _ocr(selected,listrect)=='QALIMIT','Actual host selection mismatch'
        room=tap(635,505,'07-restricted-room',selected)
        assert _ocr(room,(392,352,500,374))=='QA40','Wrong restricted deck'
        a.shell('input','tap','490','312')
        end=time.monotonic()+30
        while time.monotonic()<end:
            popup=snap('08-restricted-rejection')
            v=_ocr(popup,(300,220,724,420),6)
            if 'QAFORBIDDENQACARD000' in v:break
            time.sleep(1)
        else:raise AssertionError(('Expected exact forbidden synthetic card message not observed',v))
        assert a.text('pidof',smoke.PKG)
        print('PASS actual native host selected authored QA LIMIT and refused same deck with exact forbidden card message; N/A control accepted. No official list, external server, or physical test.')
    finally:
        try:snap('final')
        except Exception:pass
        a.debug_snapshot('banlist-control')
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest='mode',required=True)
    q=sp.add_parser('prepare');q.add_argument('base',type=pathlib.Path);q.add_argument('out',type=pathlib.Path);q.add_argument('native',type=pathlib.Path)
    q=sp.add_parser('run');q.add_argument('--serial',required=True);q.add_argument('--api',type=int,required=True);q.add_argument('--page',type=int,required=True);q.add_argument('--apk',type=pathlib.Path,required=True);q.add_argument('--out',type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=='prepare':prepare(a.base,a.out,a.native)
    else:run(a.serial,a.api,a.page,a.apk,a.out)
if __name__=='__main__':main()

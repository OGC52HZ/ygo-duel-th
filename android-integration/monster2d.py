#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Applies a small, opt-out visual extension to the pinned original client.
# No card assets are generated, downloaded, or included in this source patch.
from pathlib import Path
import sys,re
root=Path(sys.argv[1])
g=root/"deps/edopro/gframe"
j=root/"src/main/java/io.github.edo9300.edopro"
def edit(p, changes):
    s=p.read_text()
    for a,b in changes:
        assert s.count(a)==1,(str(p),a[:100],s.count(a))
        s=s.replace(a,b,1)
    p.write_text(s)

# One extra action in the actual open-source main menu; the legacy duel code is untouched.
edit(g/"menu_handler.h",[("\tSYNCHRONIZED_ELEMENT = 0x40000000,", "\tBUTTON_DMGX_FFA = 0x0010fffa,\n\tSYNCHRONIZED_ELEMENT = 0x40000000,")])
edit(g/"game.cpp",[
    ("wMainMenu = env->addWindow(Scale(mainMenuLeftX, 200, mainMenuRightX, 450)", "wMainMenu = env->addWindow(Scale(mainMenuLeftX, 200, mainMenuRightX, 485)"),
    ("wMainMenu->setRelativePosition(ResizeWin(mainMenuLeftX, 200, mainMenuRightX, 450))", "wMainMenu->setRelativePosition(ResizeWin(mainMenuLeftX, 200, mainMenuRightX, 485))"),
    ("\tdefaultStrings.emplace_back(btnLanMode, 1200);\n\toffset += 35;",
     "\tdefaultStrings.emplace_back(btnLanMode, 1200);\n\toffset += 35;\n#if EDOPRO_ANDROID\n\tenv->addButton(OFFSET(10, 30, 270, 60), wMainMenu, BUTTON_DMGX_FFA, L\"ดวล 3–4 คน\");\n\toffset += 35;\n#endif")
])
edit(g/"menu_handler.cpp",[
    ('#include "localtime.h"', '#include "localtime.h"\n#if EDOPRO_ANDROID\n#include "Android/porting_android.h"\n#endif'),
    ("\t\t\tcase BUTTON_LAN_MODE: {", "#if EDOPRO_ANDROID\n\t\t\tcase BUTTON_DMGX_FFA: {\n\t\t\t\tporting::launchFfa(\"\");\n\t\t\t\tbreak;\n\t\t\t}\n#endif\n\t\t\tcase BUTTON_LAN_MODE: {")
])
edit(g/"Android/porting_android.h",[("void openUrl(epro::path_stringview url);","void openUrl(epro::path_stringview url);\nvoid launchFfa(epro::path_stringview ignored);")])
edit(g/"Android/porting_android.cpp",[("JAVAVOIDSTRINGMETHOD(openUrl)","JAVAVOIDSTRINGMETHOD(openUrl)\nJAVAVOIDSTRINGMETHOD(launchFfa)")])
edit(j/"EpNativeActivity.java",[("\tpublic void openUrl(String url) {",'''    // Called only by the new button in the native main menu. No URI or external app.
    public void launchFfa(String ignored) {
        runOnUiThread(() -> {
            if (!isFinishing() && !isDestroyed()) {
                Intent intent = new Intent(this,io.github.edo9300.edopro.ffa.FfaRoomActivity.class);
                startActivity(intent);
            }
        });
    }

\tpublic void openUrl(String url) {''')])

# Render a two-dimensional billboard anchored to the real card position.
# A user-supplied transparent PNG takes priority; otherwise display the
# illustration region of the existing card texture. Never use a hidden card ID.
# Do not use animation or effect code to alter game state or hit boxes.
drawing='''void Game::DrawMisc() {
#if EDOPRO_ANDROID
    // DMGX: original card images remain on the field. This extra visual is
    // screen-facing and is projected from a point standing above that card.
    // A local opt-out marker keeps the ordinary field drawing available.
    static const bool dmgxSpriteEnabled = !device->getFileSystem()->existFile("config/monster2d.off");
    static std::unordered_map<uint32_t, bool> dmgxSpriteExists;
    if(dmgxSpriteEnabled) {
        auto* collision = device->getSceneManager()->getSceneCollisionManager();
        const auto screen = driver->getScreenSize();
        for(int who=0;who<2;++who) for(auto* card : dField.mzone[who]) {
            if(!card || !card->code || !(card->type & TYPE_MONSTER) ||
               !(card->position & POS_FACEUP) || card->is_moving || card->curAlpha<1)
                continue;
            const auto anchor = card->curPos + irr::core::vector3df(0.f,0.f,0.035f);
            const auto base = collision->getScreenCoordinatesFrom3DPosition(anchor);
            const auto top = collision->getScreenCoordinatesFrom3DPosition(anchor + irr::core::vector3df(0.f,0.f,0.95f));
            const auto left = collision->getScreenCoordinatesFrom3DPosition(anchor + irr::core::vector3df(-0.41f,0.f,0.f));
            const auto right = collision->getScreenCoordinatesFrom3DPosition(anchor + irr::core::vector3df(0.41f,0.f,0.f));
            if(base.X<0 || base.Y<0 || base.X>=static_cast<int>(screen.Width) || base.Y>=static_cast<int>(screen.Height))
                continue;
            const int maxw=std::max(12,std::abs(right.X-left.X));
            const int maxh=std::max(12,std::min(static_cast<int>(screen.Height)/5,
                std::max(std::abs(base.Y-top.Y),maxw)));
            irr::video::ITexture* sprite=nullptr;
            auto entry=dmgxSpriteExists.find(card->code);
            if(entry==dmgxSpriteExists.end() || entry->second) {
                const auto path=epro::format("pics/sprites/{}.png",card->code);
                if(entry==dmgxSpriteExists.end())
                    entry=dmgxSpriteExists.emplace(card->code,device->getFileSystem()->existFile(path.c_str())).first;
                if(entry->second) sprite=driver->getTexture(path.c_str());
            }
            const bool transparent=sprite!=nullptr;
            if(!sprite) sprite=imageManager.GetTextureCard(card->code,imgType::ART);
            if(!sprite || sprite==imageManager.tUnknown || sprite==imageManager.tCover[0] || sprite==imageManager.tCover[1]) continue;
            const auto size=sprite->getSize();
            const int sw=static_cast<int>(size.Width), sh=static_cast<int>(size.Height);
            if(sw<8 || sh<8) continue;
            // The fallback is a portrait illustration crop, not an extracted
            // or newly synthesized monster sprite.
            irr::core::recti src(0,0,sw,sh);
            if(!transparent)
                src=irr::core::recti(sw*9/100,sh*18/100,sw*91/100,sh*((card->type&TYPE_PENDULUM)?49:67)/100);
            if(src.getWidth()<=0 || src.getHeight()<=0) continue;
            const float aspect=static_cast<float>(src.getWidth())/src.getHeight();
            const int h=std::max(1,std::min(maxh,static_cast<int>(maxw/aspect)));
            const int w=std::max(1,static_cast<int>(h*aspect));
            const irr::core::recti dst(base.X-w/2,base.Y-h,base.X-w/2+w,base.Y);
            driver->draw2DImage(sprite,dst,src,nullptr,nullptr,true);
        }
    }
#endif
'''
edit(g/"drawing.cpp",[("void Game::DrawMisc() {",drawing)])

# The self-contained APK uses read-only private game data, not the old
# Android-wide storage permission. Display real progress on first installation.
edit(j/"MainActivity.java",[
    ("        progress.setCancelable(false);\n        progress.show();\n        new Thread(() -> {",
     '''        long knownLength=-1;
        if(bundled) try(android.content.res.AssetFileDescriptor afd=getAssets().openFd(INITIAL_PACK)){
            knownLength=afd.getLength();
        }catch(IOException ignored){}
        final long length=knownLength;
        if(length>0){
            progress.setProgressStyle(android.app.ProgressDialog.STYLE_HORIZONTAL);
            progress.setMax(100);
            progress.setProgress(0);
            progress.setProgressNumberFormat(null);
            progress.setIndeterminate(false);
        }
        progress.setCancelable(false);
        progress.show();
        new Thread(() -> {'''),
    ("                try(java.io.InputStream in = bundled?getAssets().open(INITIAL_PACK):getContentResolver().openInputStream(uri)){\n                    result=localeOnly?ZipGameImport.extractLocale(in,stage):ZipGameImport.extract(in,stage,voiceOnly);",
     '''                try(java.io.InputStream raw = bundled?getAssets().open(INITIAL_PACK):getContentResolver().openInputStream(uri);
                    java.io.InputStream in=length>0?new java.io.FilterInputStream(raw){
                        long consumed=0;int last=-1;
                        private void count(int n){
                            if(n<=0)return;
                            consumed+=n;
                            int percent=(int)Math.min(99L,100L*consumed/length);
                            if(percent!=last){last=percent;runOnUiThread(()->{
                                if(progress.isShowing())progress.setProgress(percent);
                            });}
                        }
                        @Override public int read()throws IOException{int x=super.in.read();if(x!=-1)count(1);return x;}
                        @Override public int read(byte[] b,int off,int len)throws IOException{int n=super.in.read(b,off,len);count(n);return n;}
                    }:raw){
                    result=localeOnly?ZipGameImport.extractLocale(in,stage):ZipGameImport.extract(in,stage,voiceOnly);'''),
    ("        if(requestCode==84){showLabStart();return;}",
     '''        if(requestCode==84){
            if(getIntent()!=null&&"org.dmgx.duel.multiplayerlab.intent.action.FFA".equals(getIntent().getAction())){
                parameter=new ArrayList<>();getWorkingDirectory();
            } else showLabStart();
            return;
        }'''),
    ("DMGX self-contained setup v24","DMGX self-contained setup v26")
])
# This is a private in-place upgrade, not a request to disable Play Protect.
# Disable the app debugging flag; still sign the verified artifact separately.
gradle=root/"build.gradle"
s=gradle.read_text()
assert s.count("versionCode 24")==1
s=s.replace("versionCode 24","versionCode 26").replace("41.0.2-lab-auto24","41.0.2-auto26")
s+="\nandroid { buildTypes { debug { debuggable false } } }\n"
gradle.write_text(s)
print("PASS DMGX v26 native menu, 2D projection, progress dialog, scoped storage launch patch")

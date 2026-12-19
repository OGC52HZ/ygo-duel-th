// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro;
import java.io.*;
import org.json.*;

/** Keep the imported local snapshot, and don't let Git clone delete its data or update the pinned core. */
final class SnapshotConfig {
    private SnapshotConfig() {}
    static void freeze(File root)throws IOException {
        try {
            for(String name:new String[]{"configs.json","user_configs.json"}){
                File f=new File(root,"config/"+name);if(!f.isFile())continue;
                if(f.length()>4*1024*1024)throw new IOException("Config too large");
                JSONObject json=new JSONObject(read(f));
                JSONArray repos=json.optJSONArray("repos");if(repos==null)continue;
                for(int i=0;i<repos.length();i++){
                    JSONObject r=repos.optJSONObject(i);if(r==null)continue;
                    String path=r.optString("repo_path","");
                    File dir=new File(root,path).getCanonicalFile();
                    if(path.isEmpty()||!dir.getPath().startsWith(root.getCanonicalPath()+File.separator)||!dir.isDirectory()){
                        r.put("should_read",false);continue;
                    }
                    r.put("not_git_repo",true);r.put("should_update",false);r.put("has_core",false);r.remove("core_path");
                    // Paths are resolved only within the imported repository directory.
                    for(String key:new String[]{"data_path","script_path","lflist_path","pics_path"}){
                        String rel=r.optString(key,"");
                        if(rel.isEmpty())continue;
                        File p=new File(dir,rel).getCanonicalFile();
                        if(!p.equals(dir)&&!p.getPath().startsWith(dir.getPath()+File.separator)){r.put("should_read",false);break;}
                    }
                }
                File backup=new File(f.getParentFile(),name+".preview-original");
                if(!backup.exists())copy(f,backup);
                File tmp=new File(f.getParentFile(),name+".preview-temp");
                try(Writer w=new OutputStreamWriter(new FileOutputStream(tmp),"UTF-8")){w.write(json.toString(2));}
                if(!tmp.renameTo(f)){tmp.delete();throw new IOException("Cannot save snapshot config");}
            }
        }catch(JSONException e){throw new IOException("Invalid repository configuration",e);}
    }
    private static String read(File f)throws IOException{
        try(InputStream in=new FileInputStream(f);ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1)out.write(b,0,n);String s=out.toString("UTF-8");return s.startsWith("\ufeff")?s.substring(1):s;}
    }
    private static void copy(File from,File to)throws IOException{
        try(InputStream in=new FileInputStream(from);OutputStream out=new FileOutputStream(to)){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1)out.write(b,0,n);}
    }
}

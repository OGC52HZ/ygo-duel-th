// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.*;
import java.util.*;

/** Read-only compatibility contract. Normal-only baseline or narrowly proven stock-effect profile; unsupported cards fail closed. */
public final class FfaPack {
    public static final String HEADER="DMGX_FFA_PACK_V1";
    public static final String CORE="efc21aa433b88cd35b7c37db4072a35c58d9d435";
    public static final String DOMAIN="1e6940f98bc866483bb5dc6dabf7648849ac97e8";
    public static final String LUA="75ea9ccbea7c4886f30da147fb67b693b2624c26";
    public static final String SCRIPTS="5caccbf54d7d27b5208bef3b7bf49936eafc203c";
    public static final String PROFILE="NORMAL_ONLY_V1";
    public static final String TESTED_PROFILE="TESTED_EFFECTS_V1";
    public static final String TESTED_PROFILE_V2="TESTED_EFFECTS_V2";
    public static final String TESTED_PROFILE_V3="TESTED_EFFECTS_V3";
    public static final String TESTED_PROFILE_V4="TESTED_EFFECTS_V4";
    public final String profile;
    private final Map<Integer,String[]> effects=new TreeMap<>();
    private final Map<Integer,int[]> requiredCards=new TreeMap<>();
    private String proofReportHash;
    private final File root;
    private final Map<String,String> hashes=new TreeMap<>();
    private final Set<Integer> cardIds=new TreeSet<>();
    public final byte[] fingerprint;
    private static MessageDigest digest() {
        try{return MessageDigest.getInstance("SHA-256");}catch(NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    private static String hex(byte[] b){StringBuilder s=new StringBuilder();for(byte x:b)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
    private static byte[] bounded(File f,long max)throws IOException{
        if(!f.isFile()||f.length()>max)throw new IOException("Missing or too large: "+f.getName());
        try(InputStream in=new FileInputStream(f);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1){if(out.size()+n>max)throw new IOException("Pack file exceeds bound");out.write(b,0,n);}return out.toByteArray();
        }
    }
    public FfaPack(File directory)throws IOException {
        root=directory.getCanonicalFile();
        byte[] manifest=bounded(file("ffa-pack.tsv"),4L*1024*1024);
        fingerprint=digest().digest(manifest);
        List<String> lines=Arrays.asList(new String(manifest,StandardCharsets.UTF_8).split("\\r?\\n"));
        List<String> prefix=Arrays.asList(HEADER,"core\t"+CORE,"domain\t"+DOMAIN,"lua\t"+LUA,"scripts\t"+SCRIPTS);
        if(lines.size()<=prefix.size()||!lines.subList(0,prefix.size()).equals(prefix))throw new IOException("FFA pack version mismatch");
        if(lines.get(prefix.size()).equals("profile\t"+PROFILE))profile=PROFILE;
        else if(lines.get(prefix.size()).equals("profile\t"+TESTED_PROFILE))profile=TESTED_PROFILE;
        else if(lines.get(prefix.size()).equals("profile\t"+TESTED_PROFILE_V2))profile=TESTED_PROFILE_V2;
        else if(lines.get(prefix.size()).equals("profile\t"+TESTED_PROFILE_V3))profile=TESTED_PROFILE_V3;
        else if(lines.get(prefix.size()).equals("profile\t"+TESTED_PROFILE_V4))profile=TESTED_PROFILE_V4;
        else throw new IOException("FFA pack profile mismatch");
        for(int i=prefix.size()+1;i<lines.size();i++){
            String[] p=lines.get(i).split("\\t",-1);
            if(p.length==3&&p[0].equals("file")&&p[2].matches("[0-9a-f]{64}")&&
                (p[1].equals("cards.cdb")||p[1].equals("config/languages/Thai/cardsTH.cdb")||p[1].matches("script/[A-Za-z0-9_+.-]+[.]lua"))){
                if(hashes.putIfAbsent(p[1],p[2])!=null)throw new IOException("Duplicate file");
            }else if(p.length==2&&p[0].equals("card")&&p[1].matches("[1-9][0-9]{0,9}")){
                try{if(!cardIds.add(Integer.parseInt(p[1])))throw new IOException("Duplicate ID");}catch(NumberFormatException e){throw new IOException("Invalid ID",e);}
            }else if(p.length==2&&p[0].equals("proof-report")&&tested()&&p[1].matches("[0-9a-f]{64}")){
                if(proofReportHash!=null)throw new IOException("Duplicate proof report");proofReportHash=p[1];
            }else if((p.length==6&&profile.equals(TESTED_PROFILE)||p.length==7&&dependentProfile())&&p[0].equals("effect")&&p[1].matches("[1-9][0-9]{0,9}")&&scenarioType(p[2])>0&&(profile.equals(TESTED_PROFILE_V4)||profile.equals(TESTED_PROFILE_V3)&&!p[2].endsWith("_V4")||profile.equals(TESTED_PROFILE_V2)&&!p[2].endsWith("_V3")&&!p[2].endsWith("_V4")||p[2].endsWith("_V1"))&&p[3].matches("[0-9a-f]{64}")&&p[4].matches("[0-9a-f]{64}")&&p[5].equals("3,4")){
                try{
                    int id=Integer.parseInt(p[1]);
                    if(effects.putIfAbsent(id,new String[]{p[2],p[3],p[4]})!=null)throw new IOException("Duplicate proof");
                    if(dependentProfile()){
                        int[] deps;
                        if(p[6].equals("-"))deps=new int[0];
                        else{
                            if(!p[6].matches("[1-9][0-9]{0,9}(,[1-9][0-9]{0,9}){0,2}"))throw new IOException("Invalid dependency IDs");
                            deps=Arrays.stream(p[6].split(",")).mapToInt(Integer::parseInt).toArray();
                            if(Arrays.stream(deps).distinct().count()!=deps.length||Arrays.stream(deps).anyMatch(x->x==id))throw new IOException("Duplicate/self dependency");
                        }
                        if(deps.length!=dependencyCount(p[2]))throw new IOException("Incomplete proof dependencies");
                        requiredCards.put(id,deps);
                    }
                }catch(NumberFormatException e){throw new IOException("Invalid proof ID",e);}
            }else throw new IOException("Unknown manifest row");
        }
        if(!hashes.containsKey("cards.cdb")||!hashes.containsKey("script/constant.lua")||!hashes.containsKey("script/utility.lua")||cardIds.isEmpty())throw new IOException("Incomplete pack");
        if(tested()&&(effects.isEmpty()||proofReportHash==null))throw new IOException("Tested profile requires proofs");
        for(Map.Entry<Integer,String[]> e:effects.entrySet()){
            if(!cardIds.contains(e.getKey())||!e.getValue()[2].equals(hashes.get("script/c"+e.getKey()+".lua")))
                throw new IOException("Missing effect script hash or card proof");
        }
        for(int[] deps:requiredCards.values())for(int id:deps)if(!cardIds.contains(id))throw new IOException("Unlisted proof dependency");
        for(String p:hashes.keySet()){
            if(p.matches("script/c[0-9]+[.]lua")){
                try{int id=Integer.parseInt(p.substring(8,p.length()-4));if(!effects.containsKey(id))throw new IOException("Unproven effect script");}
                catch(NumberFormatException e){throw new IOException("Invalid effect script ID",e);}
            }
            verify(p);
        }
    }
    public File file(String path)throws IOException{
        File f=new File(root,path).getCanonicalFile();
        if(!f.getPath().startsWith(root.getPath()+File.separator))throw new IOException("Invalid pack path");
        return f;
    }
    public boolean contains(String path){return hashes.containsKey(path);}
    public boolean permitted(int id,long type,long alias,long scope){
        // Canonical OCG/TCG Normal monsters (including Normal Tuners) only.
        // Do not silently resolve aliases or accept hidden/custom-only rows.
        return cardIds.contains(id)&&!effects.containsKey(id)&&alias==0&&(scope==1L||scope==2L||scope==3L)&&(type==0x11L||type==0x1011L);
    }
    private boolean dependentProfile(){return profile.equals(TESTED_PROFILE_V2)||profile.equals(TESTED_PROFILE_V3)||profile.equals(TESTED_PROFILE_V4);}
    private boolean tested(){return profile.equals(TESTED_PROFILE)||dependentProfile();}
    public int[] required(int id){int[] d=requiredCards.get(id);return d==null?new int[0]:d.clone();}
    private static int dependencyCount(String scenario){
        switch(scenario){case "NORMAL_SUMMON_SEARCH_V2":case "ATK_GRAVE_SEARCH_V4":case "DEF_GRAVE_SEARCH_V4":case "WARRIOR_DECK_SEARCH_V4":case "BATTLE_RECRUIT_V4":case "DISCARD_GY_RECOVERY_V4":case "WARRIOR_GY_RECOVERY_V4":return 1;case "FUSION_SPELL_V2":case "FUSION_NORMAL_BOSS_V2":return 3;case "SYNCHRO_NORMAL_BOSS_V2":case "XYZ_NORMAL_BOSS_V2":case "LINK_NORMAL_BOSS_V2":return 2;default:return 0;}
    }
    private static long scenarioType(String scenario){
        switch(scenario){
            case "SELF_DRAW_V1":case "GLOBAL_ALL_PLAYERS_FIELD_V1":return 2;
            case "SELF_EQUIP_ATK_V1":return 262146;
            case "TARGET_OPPONENT_SELECTION_CHAIN_V1":return 65538;
            case "REMOTE_CHAIN_DRAW_V1":return 4;
            case "NORMAL_SUMMON_SEARCH_V2":case "OPPONENT_CONDITION_SUMMON_V2":case "TRIBUTE_TARGET_DESTROY_V2":return 33;
            case "FLIP_TARGET_DESTROY_V2":return 2097185;
            case "GY_REVIVAL_V2":case "FUSION_SPELL_V2":return 2;
            case "BATTLE_ATK_MODIFIER_V2":return 65538;
            case "COUNTER_CHAIN_NEGATE_V2":return 1048580;
            case "FUSION_NORMAL_BOSS_V2":return 65;
            case "SYNCHRO_NORMAL_BOSS_V2":return 8193;
            case "XYZ_NORMAL_BOSS_V2":return 8388609;
            case "LINK_NORMAL_BOSS_V2":return 67108865;
            case "FACE_DOWN_TARGET_V3":return 65538;
            case "REMOTE_CHAIN_BOUNCE_V3":case "ATTACKING_SEAT_DESTRUCTION_V3":case "ATTACK_NEGATE_DAMAGE_V3":return 4;
            case "BATTLE_BANISH_V3":case "BATTLE_PROTECTION_TARGET_SELF_DESTRUCT_V3":case "DISCARD_SPECIAL_SUMMON_V3":return 33;
            case "ALL_SEAT_CONTINUOUS_BATTLE_V3":return 131076;
            case "DISCARD_REMOTE_NEGATE_V3":return 1048580;
            case "TEMP_CONTROL_RETURN_V3":return 2;
            case "POSITION_AND_TRIBUTE_CONTROL_V4":return 65538;
            case "CONTINUOUS_LINK_REVIVAL_V4":return 131076;
            case "ATK_GRAVE_SEARCH_V4":case "DEF_GRAVE_SEARCH_V4":case "DRAGON_TARGET_PROTECTION_V4":case "BATTLE_RECRUIT_V4":return 33;
            case "WARRIOR_DECK_SEARCH_V4":case "ADDITIONAL_NORMAL_LIMIT_V4":case "GLOBAL_ST_DESTROY_V4":case "GLOBAL_ST_RETURN_V4":case "GLOBAL_STAT_SWAP_V4":case "DISCARD_GY_RECOVERY_V4":case "WARRIOR_GY_RECOVERY_V4":return 2;
            case "BATTLE_DAMAGE_PROTECTION_V4":case "ATTACKER_TARGET_DESTROY_V4":case "GLOBAL_SUMMON_DESTROY_V4":case "SUMMON_DESTROY_BANISH_V4":case "SUMMON_TARGET_DESTROY_V4":return 4;
            case "ATTACK_NEGATE_END_V4":return 1048580;
            case "CROSS_OPPONENT_MULTI_BOUNCE_V4":return 2097185;
            default:return 0;
        }
    }
    public static String mechanicsHash(int id,long[] data){
        if(data==null||data.length!=9)throw new IllegalArgumentException("card mechanics row");
        StringBuilder row=new StringBuilder(Integer.toString(id));
        for(long x:data)row.append('\t').append(x);
        return hex(digest().digest(row.toString().getBytes(StandardCharsets.UTF_8)));
    }
    public boolean permitted(int id,long[] data){
        if(data==null||data.length!=9)return false;
        if(permitted(id,data[2],data[0],data[8]))return true;
        if(!tested()||data[0]!=0||!(data[8]==1||data[8]==2||data[8]==3))return false;
        String[] proof=effects.get(id);
        return proof!=null&&scenarioType(proof[0])==data[2]&&proof[1].equals(mechanicsHash(id,data));
    }
    public File verify(String path)throws IOException{
        String expected=hashes.get(path);
        if(expected==null)throw new IOException("Unlisted pack path: "+path);
        File f=file(path);MessageDigest md=digest();
        if(!f.isFile()||f.length()>512L*1024*1024)throw new IOException("Missing or oversized pack file");
        try(InputStream in=new FileInputStream(f)){byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1)md.update(b,0,n);}
        if(!hex(md.digest()).equals(expected))throw new IOException("Pack hash mismatch: "+path);
        return f;
    }
    public byte[] script(String filename)throws IOException{
        if(filename==null||!filename.matches("[A-Za-z0-9_+.-]+[.]lua"))throw new IOException("Unlisted script name");
        String path="script/"+filename, expected=hashes.get(path);
        if(expected==null)return null;
        byte[] result=bounded(file(path),8L*1024*1024);
        if(!hex(digest().digest(result)).equals(expected))throw new IOException("Pack script hash mismatch");
        return result;
    }
}

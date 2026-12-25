// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import java.io.*;
import java.net.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.net.ssl.*;

/** Actual native core over multiple encrypted loopback TCP clients, not a simulated duel. */
public final class FfaLanTest {
    private static int assertions;
    private static void check(boolean b,String msg){assertions++;if(!b)throw new AssertionError(msg);}
    private static final NativeFfa.Source SOURCE=new NativeFfa.Source(){
        public long[] readCard(int id){return new long[]{0,0,17,1000,1000,4,1,1};}
        public byte[] readScript(String n){
            // The core constructs a zero-code placeholder before its libraries are loaded.
            if(n.equals("c0.lua")) return null;
            String body;
            if(n.equals("constant.lua")) body="DMGX_FIXTURE_CONSTANT=1";
            else if(n.equals("utility.lua")) body="assert(DMGX_FIXTURE_CONSTANT==1); aux={}; function GetID() return self_table,self_code end";
            else if(n.matches("c[0-9]+[.]lua")) body="local s,id=GetID(); assert(s and id); function s.initial_effect(c) end";
            else return null;
            return body.getBytes(StandardCharsets.UTF_8);
        }
    };
    private static FfaLan.View view(FfaLan.Gate host,FfaLan.Client[] peers,int seat)throws Exception{
        return seat==0?host.poll(0):peers[seat].poll();
    }
    private static FfaLan.View submit(FfaLan.Gate host,FfaLan.Client[] peers,FfaLan.View v,int pick)throws Exception{
        List<Integer> selected=Collections.singletonList(pick);
        return v.seat==0?host.submit(0,v.state[6],selected):peers[v.seat].submit(v.state[6],selected);
    }
    private static int choice(FfaPrompt p,String label){for(int i=0;i<p.choices.size();i++)if(label.equals(p.choices.get(i).label))return i;throw new AssertionError("Missing "+label+" for "+p.kind);}
    private static int skip(FfaPrompt p){for(int i=0;i<p.choices.size();i++)if(p.kind==16&&p.choices.get(i).value==-1)return i;throw new AssertionError("Unexpected prompt "+p.kind);}
    private static void rejected(SSLContext context,FfaLan.Server server,String invite,String what)throws Exception{
        boolean reject=false;
        try(FfaLan.Client c=new FfaLan.Client("127.0.0.1",server.port(),FfaLan.Invite.parse(invite))){c.poll();}
        catch(IOException|GeneralSecurityException e){reject=true;}
        check(reject,what);
    }
    private static String mutate(String s,int part){String[] a=s.split("\\.");a[part]=(a[part].charAt(0)=='A'?"B":"A")+a[part].substring(1);return String.join(".",a);}
    private static void run(SSLContext ctx,X509Certificate cert,int n)throws Exception{
        int[][] main=new int[n][40],extra=new int[n][0];
        for(int i=0;i<n;i++)for(int j=0;j<40;j++)main[i][j]=100000001+i*100+j;
        long h=NativeFfa.create(SOURCE,n,new long[]{1,2,3,4},main,extra);
        FfaLan.Gate host=new FfaLan.Gate(h,n);
        FfaLan.Client[] peers=new FfaLan.Client[n];
        try(FfaLan.Server server=new FfaLan.Server(ctx,cert,host,n,new InetSocketAddress(InetAddress.getByName("127.0.0.1"),0))){
            String invite=server.invite(1);
            rejected(ctx,server,mutate(invite,1),"wrong pin rejected");
            rejected(ctx,server,mutate(invite,2),"wrong token rejected");
            byte[] wrongPack=new byte[32];wrongPack[0]=1;
            boolean rejectedPack=false;
            try(FfaLan.Client c=new FfaLan.Client("127.0.0.1",server.port(),FfaLan.Invite.parse(invite),wrongPack)){c.poll();}
            catch(IOException|GeneralSecurityException e){rejectedPack=true;}
            check(rejectedPack,"pack fingerprint mismatch rejected");
            for(int p=1;p<n;p++)peers[p]=new FfaLan.Client("127.0.0.1",server.port(),FfaLan.Invite.parse(server.invite(p)));
            rejected(ctx,server,invite,"duplicate seat rejected");
            for(int p=0;p<n;p++){
                FfaLan.View v=view(host,peers,p);check(v.seat==p,"seat");
                check(v.state[0]==n&&v.state[4]==(1<<n)-1,"seat topology");
                for(int k=0;k<n;k++)check(v.state[11+6*k]==8000,"independent LP");
                int off=11+6*n,c=v.state[off++];
                for(int i=0;i<c;i++,off+=8){
                    int owner=v.state[off],loc=v.state[off+1],id=v.state[off+4];
                    check(loc!=2||owner==p,"opponent hand never sent");
                    if(loc==2)check(id>=100000001+p*100&&id<100000041+p*100,"own hand visible");
                }
                check((p==0)==(v.prompt.length>0),"only active seat receives prompt");
            }
            boolean unauthorized=false;
            try{peers[1].submit(host.poll(0).state[6],Collections.singletonList(0));}catch(IOException e){unauthorized=true;}
            check(unauthorized,"remote cannot use host turn");
            FfaLan.View v=host.poll(0);
            FfaPrompt p=FfaPrompt.parse(v.prompt,v.state[10]);
            submit(host,peers,v,choice(p,"End Phase"));
            for(int k=0;k<4*n+8;k++){
                int[] s=host.poll(0).state;
                if(s[1]==1&&s[7]==1&&s[8]==11)break;
                int seat=s[7];check(seat>=0,"valid chain seat");v=view(host,peers,seat);
                p=FfaPrompt.parse(v.prompt,v.state[10]);submit(host,peers,v,skip(p));
            }
            v=peers[1].poll();check(v.state[1]==1&&v.state[7]==1,"turn reaches remote seat");
            p=FfaPrompt.parse(v.prompt,v.state[10]);check(p.kind==11,"remote main phase");
            int seq=v.state[6];
            submit(host,peers,v,choice(p,"อัญเชิญปกติ"));
            boolean stale=false;
            try{peers[1].submit(seq,Collections.singletonList(0));}catch(IOException e){stale=true;}
            check(stale,"stale remote submission rejected");
            for(int k=0;k<4*n+8;k++){
                int[] s=host.poll(0).state;
                if(s[7]==1&&s[8]==11)break;
                v=view(host,peers,s[7]);p=FfaPrompt.parse(v.prompt,v.state[10]);
                submit(host,peers,v,p.kind==18||p.kind==19?0:skip(p));
            }
            v=peers[1].poll();int o=11+6*n,count=v.state[o++];boolean placed=false;
            for(int k=0;k<count;k++,o+=8)if(v.state[o]==1&&v.state[o+1]==4&&v.state[o+3]==1&&v.state[o+4]>0)placed=true;
            check(placed,"actual remote normal summon on native field");
            boolean summonCue=false,turnCue=false;int prior=0;
            for(int j=0;j<v.cues.length;j+=3){
                check(v.cues[j]>prior&&v.cues[j+1]>=0&&v.cues[j+1]<FfaCueCatalog.count(),"bounded public sound cue");
                prior=v.cues[j];
                if(v.cues[j+1]==8&&v.cues[j+2]==1)summonCue=true;
                if(v.cues[j+1]==1&&v.cues[j+2]==1)turnCue=true;
            }
            check(summonCue&&turnCue,"remote receives real native summon and turn audio cues");
            check(FfaCueCatalog.name(1,1,1).equals("nextturn")&&FfaCueCatalog.name(1,1,0).equals("opponent_turn"),"relative seat audio");
            peers[1].close();for(int k=0;k<100&&server.connected(1);k++)Thread.sleep(20);
            check(!server.connected(1),"seat released on disconnect");
            peers[1]=new FfaLan.Client("127.0.0.1",server.port(),FfaLan.Invite.parse(invite));
            check(peers[1].poll().state[1]==1,"rejoin same active duel");
            System.out.println("PASS TLS FFA "+n+" seats: invite isolation, hidden hands, actual remote turn/summon, stale command rejection, reconnect");
        }finally{for(FfaLan.Client c:peers)if(c!=null)c.close();NativeFfa.close(h);}
    }
    public static void main(String[] args)throws Exception{
        char[] password="dmgx-ci-only".toCharArray();
        KeyStore ks=KeyStore.getInstance("PKCS12");
        try(InputStream in=new FileInputStream(args[0])){ks.load(in,password);}
        KeyManagerFactory km=KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());km.init(ks,password);
        SSLContext ctx=SSLContext.getInstance("TLS");ctx.init(km.getKeyManagers(),null,new SecureRandom());
        X509Certificate cert=(X509Certificate)ks.getCertificate("dmgx");
        run(ctx,cert,3);run(ctx,cert,4);
        System.out.println("PASS "+assertions+" TLS integration assertions");
    }
}

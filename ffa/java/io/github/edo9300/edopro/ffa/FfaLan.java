// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import java.io.*;
import java.net.*;
import java.security.*;
import java.security.cert.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicIntegerArray;
import javax.net.ssl.*;

/**
 * Host-authoritative FFA on a directly reachable TCP endpoint.
 * TLS 1.2/1.3, pinned ephemeral server certificate, one random secret per remote seat.
 * No public relay, discovery, UPnP, account, downloaded code or forwarding of raw core responses.
 */
public final class FfaLan {
    private FfaLan(){}
    private static final int MAGIC=0x444d4758, VERSION=4, POLL=1, SUBMIT=2;
    private static final int MAX_STATE=65536, MAX_PROMPT=65536, MAX_PICK=512;
    private static final SecureRandom RNG=new SecureRandom();
    private static byte[] random(){byte[] b=new byte[32];RNG.nextBytes(b);return b;}
    private static byte[] fingerprint(X509Certificate c)throws GeneralSecurityException{
        return MessageDigest.getInstance("SHA-256").digest(c.getEncoded());
    }
    private static byte[] exact(DataInputStream in,int n)throws IOException{byte[] b=new byte[n];in.readFully(b);return b;}
    private static String[] tls(String[] supported){
        List<String> ret=new ArrayList<>();
        for(String p:supported)if(p.equals("TLSv1.2")||p.equals("TLSv1.3"))ret.add(p);
        if(ret.isEmpty())throw new IllegalStateException("TLS 1.2 unavailable");
        return ret.toArray(new String[0]);
    }
    private static void hello(DataOutputStream out)throws IOException{out.writeInt(MAGIC);out.writeInt(VERSION);}
    private static void verifyHello(DataInputStream in)throws IOException{
        if(in.readInt()!=MAGIC||in.readInt()!=VERSION)throw new IOException("Incompatible FFA protocol");
    }
    private static String b64(byte[] b){return Base64.getUrlEncoder().withoutPadding().encodeToString(b);}
    private static byte[] decode(String s)throws IOException{
        try{byte[] b=Base64.getUrlDecoder().decode(s);if(b.length!=32)throw new IOException("Bad invite");return b;}
        catch(IllegalArgumentException e){throw new IOException("Bad invite",e);}
    }
    public static final class Invite{
        public final int seat; private final byte[] cert,secret;
        Invite(int s,byte[] c,byte[] t){seat=s;cert=c.clone();secret=t.clone();}
        public String encode(){return (seat+1)+"."+b64(cert)+"."+b64(secret);}
        public static Invite parse(String s)throws IOException{
            if(s==null||s.length()>120)throw new IOException("Invalid seat invitation");
            String[] p=s.trim().split("\\.",-1);
            if(p.length!=3||!p[0].matches("[234]"))throw new IOException("Invalid seat invitation");
            return new Invite(Integer.parseInt(p[0])-1,decode(p[1]),decode(p[2]));
        }
    }
    public static final class View{
        public final int seat;public final int[] state,cues;public final byte[] prompt;
        View(int p,int[] s,byte[] q,int[] c){seat=p;state=s;prompt=q;cues=c;}
    }
    /** Atomic core operations. Host seat 0 uses the same checks as a remote seat. */
    public static final class Gate{
        private final long handle;private final int seats;private final NativeFfa.Source source;
        public Gate(long h,int n){this(h,n,null);}
        public Gate(long h,int n,NativeFfa.Source src){if(n<3||n>4||h==0)throw new IllegalArgumentException();handle=h;seats=n;source=src;}
        public synchronized View poll(int seat){
            valid(seat);
            return new View(seat,NativeFfa.snapshot(handle,seat),NativeFfa.prompt(handle,seat),NativeFfa.cues(handle));
        }
        public synchronized View submit(int seat,int sequence,List<Integer> picks){
            valid(seat);
            View v=poll(seat);
            if(v.state[6]!=sequence||v.state[7]!=seat||v.prompt.length==0)throw new IllegalStateException("Stale or unauthorized choice");
            if(picks==null||picks.size()>MAX_PICK)throw new IllegalArgumentException("Invalid number of choices");
            FfaPrompt p=FfaPrompt.parse(v.prompt,v.state[10]);
            if(p.mode==7&&(picks.size()!=1||picks.get(0)==null||source==null||!p.isDeclarable(picks.get(0),source.readCard(picks.get(0)))))throw new IllegalArgumentException("Card does not match declaration");
            if(p.mode!=5&&p.mode!=7&&picks.stream().anyMatch(i->i==null||i<0||i>=p.choices.size()))throw new IllegalArgumentException("Unknown choice");
            NativeFfa.respond(handle,seat,sequence,p.response(picks));
            return poll(seat);
        }
        private void valid(int s){if(s<0||s>=seats)throw new IllegalArgumentException("Invalid seat");}
    }
    private static void writeView(DataOutputStream out,View v)throws IOException{
        if(v.state.length>MAX_STATE||v.prompt.length>MAX_PROMPT)throw new IOException("View exceeds protocol bounds");
        out.writeByte(0);out.writeInt(v.seat);out.writeInt(v.state.length);
        for(int x:v.state)out.writeInt(x);out.writeInt(v.prompt.length);out.write(v.prompt);
        if(v.cues.length>384||v.cues.length%3!=0)throw new IOException("Bad cue length");
        out.writeInt(v.cues.length);for(int x:v.cues)out.writeInt(x);out.flush();
    }
    private static View readView(DataInputStream in,int expected)throws IOException{
        int status=in.readUnsignedByte();if(status==1)throw new IOException(in.readUTF());
        if(status!=0||in.readInt()!=expected)throw new IOException("Unexpected view");
        int n=in.readInt();if(n<30||n>MAX_STATE)throw new IOException("Invalid view length");
        int[] s=new int[n];for(int i=0;i<n;i++)s[i]=in.readInt();
        if(s[0]<3||s[0]>4||expected>=s[0]||n<12+s[0]*6)throw new IOException("Bad room snapshot");
        int off=11+s[0]*6, count=s[off];
        if(count<0||count>MAX_STATE/8||n!=off+1+count*8)throw new IOException("Bad field snapshot");
        for(int i=0;i<count;i++){int x=off+1+i*8;if(s[x+1]==2&&s[x]!=expected)throw new IOException("Wrong hand visibility");}
        int q=in.readInt();if(q<0||q>MAX_PROMPT||(s[7]!=expected&&q!=0))throw new IOException("Bad prompt length");
        if(q==1)throw new IOException("Bad prompt");
        byte[] b=exact(in,q);if(q>0&&(b[1]&255)!=expected)throw new IOException("Bad prompt seat");
        int cn=in.readInt();if(cn<0||cn>384||cn%3!=0)throw new IOException("Bad cue length");
        int[] cues=new int[cn];int previous=0;
        for(int i=0;i<cn;i+=3){
            int serial=in.readInt(),key=in.readInt(),actor=in.readInt();
            if(serial<=previous||key<0||key>=35||actor<-1||actor>=s[0])throw new IOException("Invalid public cue");
            cues[i]=serial;cues[i+1]=key;cues[i+2]=actor;previous=serial;
        }
        return new View(expected,s,b,cues);
    }
    public static final class Server implements Closeable{
        private final SSLServerSocket listener;private final Gate gate;
        private final byte[] packHash;
        private final Invite[] invites;private final AtomicIntegerArray active;
        private final Set<SSLSocket> sockets=ConcurrentHashMap.newKeySet();
        private final ExecutorService pool=new ThreadPoolExecutor(0,8,30,TimeUnit.SECONDS,new SynchronousQueue<>(),r->{Thread t=new Thread(r,"DMGX-peer");t.setDaemon(true);return t;});
        private volatile boolean closed;
        private final Thread acceptThread;
        public Server(SSLContext tlsContext,X509Certificate cert,Gate g,int n,InetSocketAddress bind)throws IOException,GeneralSecurityException{
            this(tlsContext,cert,g,n,bind,new byte[32]);
        }
        public Server(SSLContext tlsContext,X509Certificate cert,Gate g,int n,InetSocketAddress bind,byte[] hash)throws IOException,GeneralSecurityException{
            if(hash==null||hash.length!=32)throw new IllegalArgumentException("Pack fingerprint");
            packHash=hash.clone();
            gate=g;invites=new Invite[n];active=new AtomicIntegerArray(n);
            byte[] fp=fingerprint(cert);
            for(int i=1;i<n;i++)invites[i]=new Invite(i,fp,random());
            listener=(SSLServerSocket)tlsContext.getServerSocketFactory().createServerSocket();
            listener.setEnabledProtocols(tls(listener.getSupportedProtocols()));listener.setNeedClientAuth(false);
            try{listener.bind(bind,8);}catch(IOException e){listener.close();throw e;}
            acceptThread=new Thread(this::accept,"DMGX-listener");acceptThread.setDaemon(true);acceptThread.start();
        }
        public int port(){return listener.getLocalPort();}
        public String invite(int seat){if(seat<=0||seat>=invites.length)throw new IllegalArgumentException();return invites[seat].encode();}
        public boolean connected(int seat){return seat==0||active.get(seat)!=0;}
        private void accept(){
            while(!closed){
                try{
                    SSLSocket s=(SSLSocket)listener.accept();sockets.add(s);
                    try{pool.execute(()->serve(s));}catch(RejectedExecutionException e){sockets.remove(s);s.close();}
                }catch(IOException e){if(!closed)close();return;}
            }
        }
        private void serve(SSLSocket socket){
            int seat=-1,claimed=-1;
            try(SSLSocket s=socket){
                s.setSoTimeout(8000);s.startHandshake();
                DataInputStream in=new DataInputStream(new BufferedInputStream(s.getInputStream()));
                DataOutputStream out=new DataOutputStream(new BufferedOutputStream(s.getOutputStream()));
                verifyHello(in);seat=in.readUnsignedByte();byte[] secret=exact(in,32);byte[] fingerprint=exact(in,32);
                if(seat<=0||seat>=invites.length||!MessageDigest.isEqual(fingerprint,packHash)||!MessageDigest.isEqual(secret,invites[seat].secret)||!active.compareAndSet(seat,0,1)){
                    out.writeByte(1);out.flush();return;
                }
                claimed=seat;out.writeByte(0);out.flush();s.setSoTimeout(30000);
                while(!closed){
                    int op=in.readUnsignedByte();View view;
                    try{
                        if(op==POLL)view=gate.poll(seat);
                        else if(op==SUBMIT){
                            int sequence=in.readInt(),num=in.readInt();
                            if(num<0||num>MAX_PICK)throw new IOException("Selection count exceeds limit");
                            List<Integer> choices=new ArrayList<>(num);for(int i=0;i<num;i++)choices.add(in.readInt());
                            view=gate.submit(seat,sequence,choices);
                        }else throw new IOException("Unsupported request");
                        writeView(out,view);
                    }catch(RuntimeException e){
                        out.writeByte(1);out.writeUTF("Choice rejected or engine unavailable");out.flush();
                    }
                }
            }catch(IOException ignored){}finally{
                if(claimed>=0)active.set(claimed,0);sockets.remove(socket);
            }
        }
        @Override public void close(){
            closed=true;try{listener.close();}catch(IOException ignored){}
            for(SSLSocket s:sockets)try{s.close();}catch(IOException ignored){}
            pool.shutdownNow();
        }
    }
    public static final class Client implements Closeable{
        private final SSLSocket socket;private final DataInputStream in;private final DataOutputStream out;
        public final int seat;
        public Client(String host,int port,Invite invite)throws IOException,GeneralSecurityException{
            this(host,port,invite,new byte[32]);
        }
        public Client(String host,int port,Invite invite,byte[] packHash)throws IOException,GeneralSecurityException{
            if(packHash==null||packHash.length!=32)throw new IllegalArgumentException("Pack fingerprint");
            if(port<1||port>65535||host==null||host.trim().isEmpty())throw new IOException("Invalid endpoint");
            X509TrustManager pin=new X509TrustManager(){
                public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
                public void checkClientTrusted(X509Certificate[] c,String a)throws CertificateException{throw new CertificateException("Not a server");}
                public void checkServerTrusted(X509Certificate[] chain,String a)throws CertificateException{
                    try{
                        if(chain==null||chain.length==0)throw new CertificateException("Missing certificate");
                        chain[0].checkValidity();
                        if(!MessageDigest.isEqual(fingerprint(chain[0]),invite.cert))throw new CertificateException("Room certificate mismatch");
                    }catch(GeneralSecurityException e){throw new CertificateException(e);}
                }
            };
            SSLContext ctx=SSLContext.getInstance("TLS");ctx.init(null,new TrustManager[]{pin},RNG);
            socket=(SSLSocket)ctx.getSocketFactory().createSocket();
            seat=invite.seat;
            try{
                socket.setEnabledProtocols(tls(socket.getSupportedProtocols()));
                socket.connect(new InetSocketAddress(host.trim(),port),8000);socket.setSoTimeout(10000);
                socket.startHandshake();
                in=new DataInputStream(new BufferedInputStream(socket.getInputStream()));
                out=new DataOutputStream(new BufferedOutputStream(socket.getOutputStream()));
                hello(out);out.writeByte(seat);out.write(invite.secret);out.write(packHash);out.flush();
                if(in.readUnsignedByte()!=0)throw new IOException("Seat rejected or already occupied");
            }catch(IOException|RuntimeException e){try{socket.close();}catch(IOException ignored){}throw e;}
        }
        public synchronized View poll()throws IOException{out.writeByte(POLL);out.flush();return readView(in,seat);}
        public synchronized View submit(int seq,List<Integer> picks)throws IOException{
            if(picks==null||picks.size()>MAX_PICK)throw new IOException("Invalid choice length");
            for(Integer v:picks)if(v==null||v<0)throw new IOException("Invalid choice index");
            out.writeByte(SUBMIT);out.writeInt(seq);out.writeInt(picks.size());for(int i:picks)out.writeInt(i);out.flush();return readView(in,seat);
        }
        @Override public void close(){try{socket.close();}catch(IOException ignored){}}
    }
}


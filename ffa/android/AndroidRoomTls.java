// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.math.BigInteger;
import java.net.Socket;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.*;
import javax.net.ssl.*;
import javax.security.auth.x500.X500Principal;

/** Each host session owns a short-lived non-exportable Android Keystore key. */
final class AndroidRoomTls implements AutoCloseable {
    final SSLContext context;
    final X509Certificate certificate;
    private final KeyStore ks;
    private final String alias;
    AndroidRoomTls() throws Exception {
        ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
        alias="dmgx-ffa-"+UUID.randomUUID();
        try {
            KeyPairGenerator g=KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_RSA,"AndroidKeyStore");
            long now=System.currentTimeMillis();
            g.initialize(new KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_SIGN|KeyProperties.PURPOSE_VERIFY)
                .setKeySize(2048)
                .setDigests(KeyProperties.DIGEST_SHA256,KeyProperties.DIGEST_SHA384,KeyProperties.DIGEST_SHA512)
                .setSignaturePaddings(KeyProperties.SIGNATURE_PADDING_RSA_PKCS1,KeyProperties.SIGNATURE_PADDING_RSA_PSS)
                .setCertificateSubject(new X500Principal("CN=DMGX FFA Room"))
                .setCertificateSerialNumber(new BigInteger(128,new SecureRandom()).add(BigInteger.ONE))
                .setCertificateNotBefore(new Date(now-300000))
                .setCertificateNotAfter(new Date(now+7L*86400000L)).build());
            g.generateKeyPair();
            certificate=(X509Certificate)ks.getCertificate(alias);
            final PrivateKey key=(PrivateKey)ks.getKey(alias,null);
            if(certificate==null||key==null)throw new KeyStoreException("Room key unavailable");
            certificate.checkValidity();certificate.verify(certificate.getPublicKey());
            X509ExtendedKeyManager km=new X509ExtendedKeyManager(){
                private boolean rsa(String type){return type!=null&&type.toUpperCase(Locale.ROOT).contains("RSA");}
                public String[] getClientAliases(String t,Principal[] p){return null;}
                public String chooseClientAlias(String[] t,Principal[] p,Socket s){return null;}
                public String[] getServerAliases(String t,Principal[] p){return rsa(t)?new String[]{alias}:null;}
                public String chooseServerAlias(String t,Principal[] p,Socket s){return rsa(t)?alias:null;}
                public String chooseEngineServerAlias(String t,Principal[] p,SSLEngine e){return rsa(t)?alias:null;}
                public X509Certificate[] getCertificateChain(String a){return alias.equals(a)?new X509Certificate[]{certificate}:null;}
                public PrivateKey getPrivateKey(String a){return alias.equals(a)?key:null;}
            };
            context=SSLContext.getInstance("TLS");context.init(new KeyManager[]{km},null,new SecureRandom());
        }catch(Exception e){try{ks.deleteEntry(alias);}catch(Exception ignored){}throw e;}
    }
    @Override public void close(){try{ks.deleteEntry(alias);}catch(Exception ignored){}}
}

#include "sqlite3.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#ifdef __ANDROID__
#include <android/log.h>
#define QA_INFO(...) __android_log_print(ANDROID_LOG_INFO,"DMGX_SQLITE_QA",__VA_ARGS__)
#define QA_ERROR(...) __android_log_print(ANDROID_LOG_ERROR,"DMGX_SQLITE_QA",__VA_ARGS__)
#else
#define QA_INFO(...) printf(__VA_ARGS__)
#define QA_ERROR(...) fprintf(stderr,__VA_ARGS__)
#endif

#define ROWS 25217
#define BASE 900100000
static const char expected_id[]="2021-06-18 18:36:39 5c9a6c06871cb9fe42814af9c039eb6da5427a6ec28f187af7ebfb62eafa66e5";
static void require(int b,const char* message) {
    if(!b){QA_ERROR("FAIL %s\n",message);exit(1);}
}
static void exec(sqlite3* db,const char* sql) {
    char* error=0;
    int rc=sqlite3_exec(db,sql,0,0,&error);
    if(rc!=SQLITE_OK){QA_ERROR("FAIL SQL %s: %s\n",sql,error?error:"?");sqlite3_free(error);exit(1);}
}
static void bind_int(sqlite3_stmt* st,int idx,int value){require(sqlite3_bind_int(st,idx,value)==SQLITE_OK,"bind int");}
static void bind_text(sqlite3_stmt* st,int idx,const char* value){require(sqlite3_bind_text(st,idx,value,-1,SQLITE_TRANSIENT)==SQLITE_OK,"bind UTF8");}
static sqlite3_stmt* prepare(sqlite3* db,const char* sql){sqlite3_stmt* s=0;require(sqlite3_prepare_v2(db,sql,-1,&s,0)==SQLITE_OK,"prepare");return s;}
static int64_t scalar(sqlite3* db,const char* sql){
    sqlite3_stmt* s=prepare(db,sql);require(sqlite3_step(s)==SQLITE_ROW,"scalar row");
    int64_t v=sqlite3_column_int64(s,0);require(sqlite3_step(s)==SQLITE_DONE,"scalar done");sqlite3_finalize(s);return v;
}
static void verify(sqlite3* db){
    require(scalar(db,"SELECT COUNT(*) FROM datas JOIN texts USING(id)")==ROWS,"joined card count");
    require(scalar(db,"SELECT COUNT(*) FROM datas")==ROWS && scalar(db,"SELECT COUNT(*) FROM texts")==ROWS,"record count");
    require(scalar(db,"SELECT COUNT(*) FROM datas WHERE id >= 900100000 AND id < 900125217")==ROWS,"ID bounds");
    sqlite3_stmt* chk=prepare(db,"PRAGMA integrity_check");
    require(sqlite3_step(chk)==SQLITE_ROW && strcmp((const char*)sqlite3_column_text(chk,0),"ok")==0,"integrity");
    sqlite3_finalize(chk);
    const int selected[]={0,ROWS/2,ROWS-1};
    for(int j=0;j<3;j++){
        int i=selected[j];char name[80],desc[128];
        snprintf(name,sizeof(name),"Synthetic Card %d",i);
        snprintf(desc,sizeof(desc),"ทดสอบเอฟเฟ็ค %d",i);
        sqlite3_stmt* s=prepare(db,"SELECT datas.id, name, desc, str1, str16, atk FROM datas JOIN texts USING(id) WHERE datas.id=?");
        bind_int(s,1,BASE+i);
        require(sqlite3_step(s)==SQLITE_ROW,"selected card row");
        require(sqlite3_column_int(s,0)==BASE+i,"ID exact");
        require(strcmp((const char*)sqlite3_column_text(s,1),name)==0,"English name exact");
        require(strcmp((const char*)sqlite3_column_text(s,2),desc)==0,"Thai desc exact");
        require(strcmp((const char*)sqlite3_column_text(s,3),"เลือกการ์ด")==0,"Thai prompt exact");
        require(strcmp((const char*)sqlite3_column_text(s,4),"ยืนยัน")==0,"last prompt exact");
        require(sqlite3_column_int(s,5)==1000+(i%10)*100,"card value");
        require(sqlite3_step(s)==SQLITE_DONE,"unique selected ID");
        sqlite3_finalize(s);
    }
    require(scalar(db,"SELECT COUNT(*) FROM texts WHERE id=900125217")==0,"nonexistent ID");
}
int sqlite_smoke(const char* path){
    require(strcmp(sqlite3_sourceid(),expected_id)==0,"source ID exact");
    require(strcmp(sqlite3_libversion(),"3.36.0")==0,"version");
    require(sqlite3_threadsafe()==1,"serialized compile option");
    QA_INFO("SQLite version=%s sourceid=%s\n",sqlite3_libversion(),sqlite3_sourceid());
    sqlite3* db=0;
    require(sqlite3_open_v2(path,&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,0)==SQLITE_OK,"create generated DB");
    exec(db,"CREATE TABLE datas(id INTEGER PRIMARY KEY,ot INTEGER,alias INTEGER,setcode INTEGER,type INTEGER,atk INTEGER,def INTEGER,level INTEGER,race INTEGER,attribute INTEGER,category INTEGER);");
    exec(db,"CREATE TABLE texts(id INTEGER PRIMARY KEY,name TEXT,desc TEXT,str1 TEXT,str2 TEXT,str3 TEXT,str4 TEXT,str5 TEXT,str6 TEXT,str7 TEXT,str8 TEXT,str9 TEXT,str10 TEXT,str11 TEXT,str12 TEXT,str13 TEXT,str14 TEXT,str15 TEXT,str16 TEXT);");
    exec(db,"BEGIN IMMEDIATE");
    sqlite3_stmt* data=prepare(db,"INSERT INTO datas VALUES(?,3,0,0,17,?,1000,4,1,1,0)");
    sqlite3_stmt* text=prepare(db,"INSERT INTO texts(id,name,desc,str1,str16) VALUES(?,?,?,?,?)");
    for(int i=0;i<ROWS;i++){
        char name[80],desc[128];
        snprintf(name,sizeof(name),"Synthetic Card %d",i);
        snprintf(desc,sizeof(desc),"ทดสอบเอฟเฟ็ค %d",i);
        bind_int(data,1,BASE+i);bind_int(data,2,1000+(i%10)*100);
        require(sqlite3_step(data)==SQLITE_DONE,"data insert");sqlite3_reset(data);sqlite3_clear_bindings(data);
        bind_int(text,1,BASE+i);bind_text(text,2,name);bind_text(text,3,desc);bind_text(text,4,"เลือกการ์ด");bind_text(text,5,"ยืนยัน");
        require(sqlite3_step(text)==SQLITE_DONE,"text insert");sqlite3_reset(text);sqlite3_clear_bindings(text);
    }
    sqlite3_finalize(data);sqlite3_finalize(text);exec(db,"COMMIT");
    verify(db);
    require(sqlite3_close(db)==SQLITE_OK,"close written DB");
    require(sqlite3_open_v2(path,&db,SQLITE_OPEN_READONLY,0)==SQLITE_OK,"readonly reopen");
    verify(db);
    require(sqlite3_exec(db,"INSERT INTO datas(id) VALUES(900999999)",0,0,0)==SQLITE_READONLY,"readonly gate");
    sqlite3_int64 n=0;unsigned char* buffer=sqlite3_serialize(db,"main",&n,0);
    require(buffer!=0 && n>0,"serialize");
    require(sqlite3_close(db)==SQLITE_OK,"close readonly file");
    require(sqlite3_open(":memory:",&db)==SQLITE_OK,"memory DB");
    require(sqlite3_deserialize(db,"main",buffer,n,n,SQLITE_DESERIALIZE_FREEONCLOSE|SQLITE_DESERIALIZE_READONLY)==SQLITE_OK,"deserialize");
    verify(db);
    require(sqlite3_close(db)==SQLITE_OK,"close memory DB");
    QA_INFO("PASS source SQLite generated rows=%d serialized_bytes=%lld exact English/Thai fields, readonly reopen, integrity and memory roundtrip\n",ROWS,(long long)n);
    return 0;
}
#ifndef SQLITE_SMOKE_LIBRARY
int main(int argc,char** argv){require(argc==2,"usage sqlite_smoke <absent generated output path>");return sqlite_smoke(argv[1]);}
#endif

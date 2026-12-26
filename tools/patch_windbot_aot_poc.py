#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Isolated WindBot NativeAOT Bionic compile experiment, not the Android app.
Exact public host-tested WindBot source; no media or private database.
Do not replace libWindbot.aar unless runtime, actual AI and all device gates pass.
"""
from pathlib import Path
import argparse
import re

PIN="bffe6b62679c8b2fafea8f59740e03a132517da4"
def once(s,a,b):
    if s.count(a)!=1:raise ValueError(f"Unexpected pinned source anchor: {a[:100]!r}: {s.count(a)}")
    return s.replace(a,b,1)
def change(path,old,new):
    s=path.read_text(encoding="utf-8-sig")
    path.write_text(once(s,old,new),encoding="utf8")

EXPORTS=r'''using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json.Serialization;
using YGOSharp.OCGWrapper;

namespace WindBot {
    /// Native host bridge experiment. Bounded UTF-8 inputs, no Java runtime
    /// dependency, no exceptions crossing an unmanaged boundary.
    public static unsafe class DmgxAotExports {
        static string Text(nint ptr, int length) {
            if (ptr==0 || length<1 || length>1024*1024) throw new ArgumentException("invalid UTF8 input");
            return new UTF8Encoding(false,true).GetString(new ReadOnlySpan<byte>((void*)ptr,length));
        }
        [UnmanagedCallersOnly(EntryPoint="dmgx_wb_init")]
        public static int Init(nint ptr,int length) {
            try { WindBot.InitAndroid(Text(ptr,length)); return 0; }
            catch(Exception e) { Console.Error.WriteLine(e.GetType().Name+": "+e.Message);return -1; }
        }
        [UnmanagedCallersOnly(EntryPoint="dmgx_wb_add_database")]
        public static int AddDatabase(nint ptr,int length) {
            try { NamedCardsManager.LoadDatabase(Text(ptr,length));return 0; }
            catch(Exception e) { Console.Error.WriteLine(e.GetType().Name+": "+e.Message);return -1; }
        }
        [UnmanagedCallersOnly(EntryPoint="dmgx_wb_database_count")]
        public static int Count() {
            try { return NamedCardsManager.GetAllCards().Count; }
            catch { return -1; }
        }
        [UnmanagedCallersOnly(EntryPoint="dmgx_wb_run")]
        public static int Run(nint ptr,int length) {
            try { WindBot.RunAndroid(Text(ptr,length));return 0; }
            catch(Exception e) { Console.Error.WriteLine(e.GetType().Name+": "+e.Message);return -1; }
        }
    }
    [JsonSerializable(typeof(global::WindBot.WindBot.LaunchData))]
    internal partial class DmgxLaunchJsonContext : JsonSerializerContext {}
}
'''
DIALOG_CONTEXT=r'''
namespace WindBot.Game.AI {
    [System.Text.Json.Serialization.JsonSerializable(typeof(DialogsData))]
    internal partial class DmgxDialogsJsonContext : System.Text.Json.Serialization.JsonSerializerContext {}
}
'''
def apply(root):
    # Keep the original source and existing CPU-host CI project intact in the
    # owner's branch. Work only on disposable checked-out dependency sources.
    net=root/"net8"
    project=net/"WindBot.csproj"
    exe=project.read_text(encoding="utf-8-sig")
    exe=once(exe,"<OutputType>Exe</OutputType>","<OutputType>Library</OutputType>\n    <NativeLib>Shared</NativeLib>\n    <AssemblyName>Windbot</AssemblyName>\n    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>\n    <PredefinedCulturesOnly>false</PredefinedCulturesOnly>\n    <JsonSerializerIsReflectionEnabledByDefault>false</JsonSerializerIsReflectionEnabledByDefault>\n    <TrimmerSingleWarn>false</TrimmerSingleWarn>")
    exe=once(exe,"<TargetFramework>net8.0</TargetFramework>","<TargetFramework>net10.0</TargetFramework>")
    exe=once(exe,'<PackageReference Include="Microsoft.Data.Sqlite" Version="8.0.0-preview.5.23280.1" />','<PackageReference Include="Microsoft.Data.Sqlite" Version="10.0.16" />')
    exe=once(exe,'<Compile Include="..\\Program.cs" />','<Compile Include="..\\WindBot.cs" />\n    <Compile Include="DmgxAotExports.cs" />')
    # Preserve executor type metadata, original explicit trimmer roots, and
    # current SQL+network implementation. No bot/deck behavior substituted.
    exe=once(exe,'<TrimmerRootDescriptor Include="DontTrimTypes.xml" />','<TrimmerRootDescriptor Include="DontTrimTypes.xml" />\n    <TrimmerRootAssembly Include="Windbot" />\n    <TrimmerRootAssembly Include="ExecutorBase" />')
    exe=once(exe,"\n</Project>",'\n<ItemGroup>\n    <LinkerArg Include="-Wl,-z,max-page-size=16384" />\n    <LinkerArg Include="-Wl,-z,common-page-size=16384" />\n  </ItemGroup>\n</Project>')
    (net/"WindBotAndroidAot.csproj").write_text(exe,encoding="utf8")
    (net/"DmgxAotExports.cs").write_text(EXPORTS,encoding="utf8")
    eb=net/"ExecutorBase.csproj"
    change(eb,"<TargetFramework>net8.0</TargetFramework>","<TargetFramework>net10.0</TargetFramework>")
    change(eb,'<PackageReference Include="Microsoft.Data.Sqlite" Version="8.0.0-preview.5.23280.1" />','<PackageReference Include="Microsoft.Data.Sqlite" Version="10.0.16" />')
    # NativeAOT's runtime serializer must not rely on dynamic code generation.
    wind=root/"WindBot.cs"
    change(wind,'''DataContractJsonSerializer serializer = new DataContractJsonSerializer(typeof(LaunchData));
                MemoryStream json = new MemoryStream(Encoding.Unicode.GetBytes(arg));
                LaunchData data = (LaunchData)serializer.ReadObject(json);''',
        'LaunchData data = System.Text.Json.JsonSerializer.Deserialize(arg, DmgxLaunchJsonContext.Default.LaunchData);')
    dialogs=root/"ExecutorBase/Game/Dialogs.cs"
    change(dialogs,'''DataContractJsonSerializer serializer = new DataContractJsonSerializer(typeof(DialogsData));
            using (FileStream fs = File.OpenRead(Path.Combine(Path.Combine(path, "Dialogs/"), dialogfilename + ".json")))
            {
                DialogsData data = (DialogsData)serializer.ReadObject(fs);''',
        '''using (FileStream fs = File.OpenRead(Path.Combine(Path.Combine(path, "Dialogs/"), dialogfilename + ".json")))
            {
                DialogsData data = System.Text.Json.JsonSerializer.Deserialize(fs, DmgxDialogsJsonContext.Default.DialogsData);''')
    dialogs.write_text(dialogs.read_text(encoding="utf8")+DIALOG_CONTEXT,encoding="utf8")
    print("Prepared isolated WindBot NativeAOT compile POC; no EDOPro integration, no actual Android AI claim")
def main():
    p=argparse.ArgumentParser();p.add_argument("windbot",type=Path);a=p.parse_args()
    apply(a.windbot)
if __name__=="__main__":main()

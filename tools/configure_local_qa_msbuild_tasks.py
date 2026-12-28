"""Documented .NET CLI project-specific UsingTask configuration, same task implementation."""
import os,sys
from pathlib import Path
p=Path(sys.argv[1]);s=p.read_text()
assert s.endswith('\n</Project>\n') and 'LocalQaTaskExecution' not in s
dll=Path(os.environ['NUGET_PACKAGES'])/'microsoft.net.illink.tasks/10.0.16/tools/net/ILLink.Tasks.dll'
# Package is restored by original dotnet publish before tasks execute.
patch='''  <!-- LocalQaTaskExecution: same SDK task assembly, in process on dotnet CLI. -->\n  <UsingTask TaskName="ComputeManagedAssemblies" AssemblyFile="'''+str(dll)+'''" Override="true" Runtime="NET" Condition="'$(MSBuildRuntimeType)' == 'Core'" />\n  <UsingTask TaskName="ILLink" AssemblyFile="'''+str(dll)+'''" Override="true" Runtime="NET" Condition="'$(MSBuildRuntimeType)' == 'Core'" />\n'''
p.with_suffix('.csproj.before-local-qa').write_text(s)
p.write_text(s[:-len('</Project>\n')]+patch+'</Project>\n')

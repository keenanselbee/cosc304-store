const fs=require('node:fs'),path=require('node:path');
const {spawn,execFile,execFileSync}=require('node:child_process');
const {promisify}=require('node:util');
const execute=promisify(execFile);
const file=path.resolve(process.argv[2]);
// Default to the approved one-minute checkpoint; longer diagnostics are explicit.
const seconds=Number(process.argv[4]||60);
if(!Number.isInteger(seconds)||seconds<10||seconds>1800)throw Error('Use a 10-1800 second check');
const fixture=JSON.parse(fs.readFileSync(file,'utf8'));
if(!/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project)||path.dirname(file)!==path.resolve('tmp',fixture.project))throw Error('Use a generated disposable manifest');
const probeNetwork=process.env.GRUK_PROBE_NETWORK||'host';
if(!['host','linux'].includes(probeNetwork))throw Error('GRUK_PROBE_NETWORK must be host or linux');
const services=['sqlserver','app','scheduler','renderer'];
const samples=[];
let measured=false,running=false,finished=false,output='';
let observer,observerOutput,observerDone,observerStarted=false;
const observation=seconds>=60;
const evidencePrefix=process.env.GRUK_CHECK_PREFIX||'auction-capacity';
if(!/^auction-capacity(?:-[a-z0-9-]+)?$/.test(evidencePrefix))throw Error('Invalid evidence prefix');
const liveEvidence=fs.createWriteStream(`tmp/${evidencePrefix}-live-${process.argv[3]}-resources.jsonl`);
function record(sample){samples.push(sample);liveEvidence.write(JSON.stringify(sample)+'\n');}
const memoryScript=`import json
from pathlib import Path
root=Path('/sys/fs/cgroup')
names=('memory.current','memory.peak','memory.swap.current','memory.events')
result={name:(root/name).read_text().strip() for name in names}
result['workers']={}
for pid in Path('/proc/1/task/1/children').read_text().split():
 try:
  result['workers'][pid]={line.split(':',1)[0]:line.split(':',1)[1].strip() for line in Path('/proc',pid,'status').read_text().splitlines() if line.startswith(('VmRSS:','VmSwap:'))}
 except FileNotFoundError: pass
print(json.dumps(result))`;
function observe(){
 if(!observation||observerStarted)return;
 observerStarted=true;
 const root=path.dirname(file),override=path.join(root,'observer.json');
 fs.writeFileSync(override,JSON.stringify({services:{setup:{cpuset:'0-3',mem_limit:'64m',
  environment:{GRUK_REHEARSAL_ID:fixture.project},
  volumes:[path.resolve('scripts/observe-auction-capacity.py')+':/checks/observe.py:ro']}}}));
 observerOutput=fs.createWriteStream(`tmp/${evidencePrefix}-observer-${process.argv[3]}.jsonl`);
 observer=spawn('docker',['compose','-p',fixture.project,'--env-file',path.join(root,'.env.production'),
  '-f','compose.production.yaml','-f',path.join(root,'override.json'),'-f',override,
  'run','--rm','--no-deps','--name',fixture.project+'-observer','-T','setup',
  'python','/checks/observe.py',String(seconds+10)],{stdio:['ignore','pipe','pipe']});
 observer.stdout.pipe(observerOutput,{end:false});
 const errors=fs.createWriteStream(`tmp/${evidencePrefix}-observer-${process.argv[3]}.log`);
 observer.stderr.pipe(errors,{end:false});
 observerDone=new Promise(resolve=>observer.on('exit',code=>{observerOutput.end();errors.end();resolve(code);}));
}
async function sample(){
  if(!measured||running||finished)return;
  running=true;
  try{
    const result=await execute('docker',['stats','--no-stream','--format','{{json .}}',...services.map(s=>fixture.project+'-'+s+'-1'),
      ...(observerStarted?[fixture.project+'-observer']:[])]);
    const memory=await execute('docker',['exec',fixture.project+'-app-1','python','-c',memoryScript]);
    record({time:new Date().toISOString(),services:result.stdout.trim().split('\n').map(JSON.parse),web_memory:JSON.parse(memory.stdout)});
  }catch(error){record({error:error.code||'stats failed'});}
  finally{running=false;}
}
const probeArgs=[file,process.argv[3]||'100',String(seconds),process.argv[5]||'4'];
if(!['none','0'].includes(process.env.GRUK_PROBE_DEEDS) && process.env.GRUK_PROBE_WEB_TIMING==='1'){
  // Explain any competition between image responses and bidding without
  // changing production thread/connection limits or adding SQL work.
  const app=JSON.parse(execFileSync('docker',['inspect',fixture.project+'-app-1','--format','{{json .}}'],{encoding:'utf8'}));
  if(app.Config.Labels['com.docker.compose.project']!==fixture.project||app.Image!==fixture.image)throw Error('Unexpected diagnostic app');
  const root=path.dirname(file),overrideFile=path.join(root,'override.json');
  const override=JSON.parse(fs.readFileSync(overrideFile,'utf8'));
  const command=[...app.Config.Cmd];
  if(command[0]!=='sh'||command[1]!=='-c'||!command[2].includes('exec gunicorn'))throw Error('Unexpected production launcher');
  command[2]+=' --config /checks/measure-web.py';
  Object.assign(override.services.app,{command,environment:{GRUK_REHEARSAL_ID:fixture.project}});
  override.services.app.volumes.push(path.resolve('scripts/measure-auction-web.py')+':/checks/measure-web.py:ro');
  fs.writeFileSync(overrideFile,JSON.stringify(override,null,2));
  execFileSync('docker',['compose','-p',fixture.project,'--profile','auction','--env-file',path.join(root,'.env.production'),
    '-f','compose.production.yaml','-f',overrideFile,'up','-d','--no-build','--wait','app'],{stdio:'pipe'});
  execFileSync('node',['scripts/rehearse-auction-production.cjs','refresh',file],{stdio:'pipe'});
}
let binary='node',args=['scripts/probe-auction-http.cjs',...probeArgs];
if(probeNetwork==='linux'){
  // Only the generated app namespace is permitted; the HTTP identity marker is
  // checked again before any account writes. Never accept an arbitrary host.
  const app=JSON.parse(execFileSync('docker',['inspect',fixture.project+'-app-1','--format','{{json .}}'],{encoding:'utf8'}));
  if(app.Config.Labels['com.docker.compose.project']!==fixture.project||app.Image!==fixture.image||!app.State.Running)throw Error('Disposable app identity mismatch');
  const evidence=path.resolve('tmp',fixture.project,'http-evidence');fs.mkdirSync(evidence,{recursive:true});
  const linuxRoot='/checks/tmp/'+fixture.project;
  binary='docker';args=['run','--rm','--name',fixture.project+'-load','--network','container:'+app.Id,
    '--cpuset-cpus','4-5','--memory','256m','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
    '--mount','type=bind,source='+path.resolve('scripts')+',target=/checks/scripts,readonly',
    '--mount','type=bind,source='+path.dirname(file)+',target='+linuxRoot+',readonly',
    '--mount','type=bind,source='+evidence+',target=/checks/evidence',
    '-e','GRUK_PROBE_LINUX_PROJECT='+fixture.project,
    '-e','GRUK_PROBE_FRESH_CONNECTIONS='+(process.env.GRUK_PROBE_FRESH_CONNECTIONS||''),
    '-e','GRUK_PROBE_DEEDS='+(process.env.GRUK_PROBE_DEEDS||'normal'),
    'node:26.4.0-bookworm-slim@sha256:ec82d089a8ae2cf02628da7b34ea57dc357b24db724d557fe2d240e6beb659c1',
    'node','/checks/scripts/probe-auction-http.cjs',linuxRoot+'/manifest.json',...probeArgs.slice(1)];
}
const timer=setInterval(sample,5000);
const child=spawn(binary,args,{stdio:['ignore','pipe','pipe']});
child.stdout.on('data',data=>{const text=data.toString();output+=text;process.stdout.write(text);if(text.includes('Measuring ')){measured=true;sample();observe();}});
child.stderr.on('data',data=>process.stderr.write(data));
child.on('exit',async code=>{
  clearInterval(timer);finished=true;
  if(observer){try{await execute('docker',['stop','--time','3',fixture.project+'-observer']);}catch(_){} await observerDone;}
  while(running)await new Promise(resolve=>setTimeout(resolve,100));
  await new Promise(resolve=>liveEvidence.end(resolve));
  const destination=fixture.experimental_web_threads_per_worker ? `tmp/auction-renderer-threads${fixture.experimental_web_threads_per_worker}-resources.json` : 'tmp/auction-renderer-resources.json';
  fs.writeFileSync(destination,JSON.stringify({project:fixture.project,image:fixture.image,
    scope:'Resource samples during HTTP measurement; local four-CPU rehearsal, not live host acceptance',
    observer:observation?'Read-only SQL observer shares CPUs 0-3 and has a separate 64 MiB limit, using the absent tunnel reservation; sampled waits do not prove exact lock/tick distributions':null,samples},null,2));
  process.exitCode=code===0?0:1;
});

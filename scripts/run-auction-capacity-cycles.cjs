const fs=require('node:fs'),path=require('node:path');
const {spawn,execFile}=require('node:child_process'),{promisify}=require('node:util');
const execute=promisify(execFile);
const image=process.argv[2];
const sizes=process.argv[3]?[Number(process.argv[3])]:[50,100];
if(sizes.some(size=>![50,100].includes(size)))throw Error('Use an exact image ID and optional customer count 50 or 100');
const seconds=Number(process.argv[4]||60);
if(!Number.isInteger(seconds)||seconds<60||seconds>1800)throw Error('Use a 60-1800 second measurement');
const prefix=process.env.GRUK_CHECK_PREFIX||'auction-capacity';
if(!/^auction-capacity(?:-[a-z0-9-]+)?$/.test(prefix))throw Error('Invalid evidence prefix');
if(!/^sha256:[a-f0-9]{64}$/.test(image))throw Error('Use the exact verified image');
async function command(binary,args){return (await execute(binary,args,{maxBuffer:8*1024*1024})).stdout.trim();}
async function load(file,customers){
 return new Promise((resolve,reject)=>{
  const output=fs.createWriteStream(`tmp/${prefix}-sustained-${customers}.log`);
  const child=spawn('node',['scripts/run-renderer-load.cjs',file,String(customers),String(seconds)],{stdio:['ignore','pipe','pipe']});
  child.stdout.pipe(output,{end:false});child.stderr.pipe(output,{end:false});
  child.on('error',reject);child.on('exit',code=>{output.end(()=>resolve(code));});
 });
}
(async()=>{
 for(const customers of sizes){
  console.log(`Starting ${customers}-customer, ${seconds}-second checkpoint measurement.`);
  const output=await command('node',['scripts/rehearse-auction-production.cjs','start',image]);
  const file=path.resolve(output.match(/Manifest: (.+)$/m)[1]);
  const fixture=JSON.parse(fs.readFileSync(file,'utf8'));
  assertFixture(file,fixture);
  try {
  // Read-only timing wrappers; no additional SQL, clock changes or altered
  // scheduler behavior. The same image, grants, health check and caps remain.
  const root=path.dirname(file),overrideFile=path.join(root,'override.json');
  const override=JSON.parse(fs.readFileSync(overrideFile,'utf8'));
  Object.assign(override.services.scheduler,{environment:{GRUK_REHEARSAL_ID:fixture.project},
   command:['python','/checks/measure-scheduler.py','run'],
   volumes:[path.resolve('scripts/measure-auction-scheduler.py')+':/checks/measure-scheduler.py:ro']});
  fs.writeFileSync(overrideFile,JSON.stringify(override,null,2));
  await command('docker',['compose','-p',fixture.project,'--profile','auction','--env-file',path.join(root,'.env.production'),
   '-f','compose.production.yaml','-f',overrideFile,'up','-d','--no-build','--wait','scheduler']);
  fixture.measurement='Read-only timing wrapper around production scheduler functions, plus sampled SQL/container telemetry';
  fs.writeFileSync(file,JSON.stringify(fixture,null,2));
  fs.copyFileSync(file,`tmp/${prefix}-sustained-${customers}-manifest.json`);
  console.log(`Measuring project ${fixture.project}.`);
   const code=await load(file,customers);
   if(code!==0)process.exitCode=1;
   fs.copyFileSync('tmp/auction-renderer-resources.json',`tmp/${prefix}-sustained-${customers}-resources.json`);
   const containers=[];
   for(const service of ['sqlserver','app','scheduler','renderer']){
    const data=JSON.parse(await command('docker',['inspect',fixture.project+'-'+service+'-1','--format','{{json .}}']));
    const record={service,image:data.Image,cpu_set:data.HostConfig.CpusetCpus,memory_limit:data.HostConfig.Memory,
     status:data.State.Status,health:data.State.Health?.Status,oom_killed:data.State.OOMKilled,restarts:data.RestartCount};
    if(service==='renderer')record.resources=JSON.parse(await command('docker',['exec',fixture.project+'-renderer-1','python','-c',
     "import json; from pathlib import Path; c=Path('/sys/fs/cgroup'); files=list(Path('/var/cache/gruk-deeds').glob('*.image')); print(json.dumps(dict(peak_bytes=int((c/'memory.peak').read_text()),swap_bytes=int((c/'memory.swap.current').read_text()),memory_stat=(c/'memory.stat').read_text(),events=(c/'memory.events').read_text(),cache_files=len(files),cache_bytes=sum(f.stat().st_size for f in files))))"]));
    containers.push(record);
   }
   fs.writeFileSync(`tmp/${prefix}-sustained-${customers}-services.json`,JSON.stringify({image,probe_exit:code,containers},null,2));
   const logs=await execute('docker',['logs',fixture.project+'-app-1'],{maxBuffer:8*1024*1024});
   fs.writeFileSync(`tmp/${prefix}-sustained-${customers}-web.log`,logs.stdout+logs.stderr);
   const schedulerLogs=await execute('docker',['logs',fixture.project+'-scheduler-1'],{maxBuffer:8*1024*1024});
   fs.writeFileSync(`tmp/${prefix}-sustained-${customers}-scheduler.jsonl`,schedulerLogs.stdout);
   const finalOverride=path.join(root,'final-check.json');
   fs.writeFileSync(finalOverride,JSON.stringify({services:{setup:{environment:{GRUK_REHEARSAL_ID:fixture.project},
    volumes:[path.resolve('scripts/finish-auction-capacity.py')+':/checks/final.py:ro']}}}));
   const finalSql=await command('docker',['compose','-p',fixture.project,'--profile','auction','--env-file',path.join(root,'.env.production'),
    '-f','compose.production.yaml','-f',overrideFile,'-f',finalOverride,'run','--rm','--no-deps','-T','setup','python','/checks/final.py']);
   fs.writeFileSync(`tmp/${prefix}-sustained-${customers}-sql.json`,JSON.stringify(JSON.parse(finalSql),null,2));
   console.log(`Completed ${customers}-customer measurement; probe exit ${code}. Evidence retained.`);
  }finally{console.log(await command('node',['scripts/rehearse-auction-production.cjs','stop',file]));}
 }
})().catch(error=>{console.error(error.message);process.exitCode=1;});
function assertFixture(file,fixture){
 if(!/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project)||path.dirname(file)!==path.resolve('tmp',fixture.project)||fixture.image!==image)throw Error('Unexpected rehearsal identity');
}

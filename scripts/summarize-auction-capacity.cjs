const fs=require('node:fs');
const prefix=process.argv[2]||'auction-capacity';
if(!/^auction-capacity(?:-[a-z0-9-]+)?$/.test(prefix))throw Error('Invalid evidence prefix');
function read(file){const b=fs.readFileSync(file);return b.toString(b[0]===255&&b[1]===254?'utf16le':'utf8').replace(/^\uFEFF/,'');}
function stats(values){const a=[...values].sort((x,y)=>x-y);return {count:a.length,mean:a.reduce((s,x)=>s+x,0)/a.length,p95:a[Math.ceil(a.length*.95)-1],max:a.at(-1)};}
function mib(value){const m=value.match(/^([\d.]+)([KMGT]?i?B)/);return m?Number(m[1])*({B:1/1048576,KiB:1/1024,MiB:1,GiB:1024,TiB:1048576,MB:1000000/1048576,GB:1000000000/1048576}[m[2]]||1):0;}
for(const size of [100,50]){
 const file=`tmp/${prefix}-sustained-${size}-resources.json`;
 if(!fs.existsSync(file))continue;
 const resources=JSON.parse(read(file));
 const valid=resources.samples.filter(x=>x.services);
 const byService={};
 for(const sample of valid)for(const service of sample.services){
  const name=service.Name.replace(resources.project+'-','').replace(/-1$/,'');
  (byService[name]||=[]).push(parseFloat(service.CPUPerc));
 }
 const result={customers:size,combined_cpu_percent_of_budget:stats(valid.map(x=>x.services.reduce((s,v)=>s+parseFloat(v.CPUPerc),0)/4)),
  combined_memory_mib:stats(valid.map(x=>x.services.reduce((s,v)=>s+mib(v.MemUsage),0))),service_cpu:Object.fromEntries(Object.entries(byService).map(([k,v])=>[k,stats(v)]))};
 const telemetry=`tmp/${prefix}-observer-${size}${prefix==='auction-capacity'&&size===100?'-final':''}.jsonl`;
 if(fs.existsSync(telemetry)){
  const rows=read(telemetry).split(/\r?\n/).filter(Boolean).map(line=>JSON.parse(line));
  const observedLocks=rows.filter(x=>x.locks.waiting).map(x=>x.locks.maxObservedWaitMs);
  const first=rows[0],last=rows.at(-1),elapsed=(Date.parse(last.room.observedAt+'Z')-Date.parse(first.room.observedAt+'Z'))/1000;
  result.observed={samples:rows.length,elapsed_seconds:elapsed,heartbeat_age_ms:stats(rows.map(x=>x.room.heartbeatAgeMs)),
    positive_wait_samples_ms:stats(observedLocks),observer_query_ms:stats(rows.map(x=>x.query_ms)),
    oldest_deed_ms:Math.max(...rows.map(x=>x.deeds.oldestMs||0)),maximum_pending:Math.max(...rows.map(x=>x.deeds.pending||0)),
    maximum_failed:Math.max(...rows.map(x=>x.deeds.failed||0)),
    sql_batches_per_second:(last.sql_batches.batchRequests-first.sql_batches.batchRequests)/elapsed,
    cached_statement_executions_per_second:(last.cached_sql_statements.cachedStatementExecutions-first.cached_sql_statements.cachedStatementExecutions)/elapsed,
    observer_mean_cpu_percent:(last.observer_cpu_seconds-first.observer_cpu_seconds)/elapsed*100,
    observer_max_rss_mib:last.observer_max_rss_kib/1024};
 }
 const scheduler=`tmp/${prefix}-sustained-${size}-scheduler.jsonl`;
 if(fs.existsSync(scheduler)){
  const first=Date.parse(valid[0].time),last=Date.parse(valid.at(-1).time);
  const ticks=read(scheduler).split(/\r?\n/).filter(Boolean).map(JSON.parse).filter(row=>row.epoch_ms>=first&&row.epoch_ms<=last);
  result.scheduler={tick_ms:stats(ticks.map(row=>row.tick_ms)),phase_due_lag_ms:stats(ticks.flatMap(row=>row.phase_due.map(action=>action.lag_ms))),failed_ticks:ticks.filter(row=>!row.passed).length};
 }
 const memory=valid.filter(row=>row.web_memory);
 if(memory.length){
  result.web_memory={current_mib:stats(memory.map(row=>Number(row.web_memory['memory.current'])/1048576)),
    peak_mib:Math.max(...memory.map(row=>Number(row.web_memory['memory.peak'])/1048576)),
    maximum_swap_mib:Math.max(...memory.map(row=>Number(row.web_memory['memory.swap.current'])/1048576)),
    worker_pids:[...new Set(memory.flatMap(row=>Object.keys(row.web_memory.workers)))],last_events:memory.at(-1).web_memory['memory.events']};
 }
 fs.writeFileSync(`tmp/${prefix}-sustained-${size}-summary.json`,JSON.stringify(result,null,2));
 console.log(JSON.stringify(result));
}

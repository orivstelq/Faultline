import {difference,EFFECTS,JOBS,ORDERS,SETTLEMENTS,EVENTS} from './model.mjs';
import {inspectHistory,MAX_HISTORY} from './history.mjs';

function tuples(db,query,fields){return db.prepare(query).all().map(row=>fields.map(field=>row[field]))}
export function independentObserver(scope,{history=true,expectedDeliveries=EVENTS.length,effects=EFFECTS,jobs=JOBS,orders=ORDERS,settlements=SETTLEMENTS}={}){
  return store=>store.snapshot(()=>{
    const db=store.db;
    const run=db.prepare('SELECT scope,watermark,received FROM run').get();
    const columns=['tenant','operation','action','version','quantity'];
    const observedEffects=tuples(db,'SELECT tenant,operation,action,version,quantity FROM effects',columns);
    const observedJobs=tuples(db,'SELECT tenant,operation,action,version,quantity FROM jobs',columns);
    const observedOrders=tuples(db,'SELECT tenant,order_id,version,status,quantity FROM orders',['tenant','order_id','version','status','quantity']);
    const observedSettlements=tuples(db,'SELECT tenant,operation,accepted FROM settlements',['tenant','operation','accepted']);
    const a=difference(effects,observedEffects), b=difference(jobs,observedJobs), c=difference(orders,observedOrders), d=difference(settlements,observedSettlements);
    const result={received:run.received,effects:observedEffects.length,jobs:observedJobs.length,total:observedOrders.reduce((sum,row)=>sum+row[4],0),missing_effects:a.missing,unexpected_effects:a.unexpected,job_errors:b.missing+b.unexpected,order_errors:c.missing+c.unexpected,settlement_errors:d.missing+d.unexpected,settled:run.received===expectedDeliveries};
    if(history){
      const entries=db.prepare('SELECT sequence,scope,total FROM history ORDER BY sequence LIMIT ?').all(MAX_HISTORY+1);
      result.history=inspectHistory({scope:run.scope,expectedScope:scope,watermark:run.watermark,terminal:result.settled,serialized:true,entries});
    }
    return result;
  });
}

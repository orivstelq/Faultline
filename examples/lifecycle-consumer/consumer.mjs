import {DatabaseSync} from 'node:sqlite';
import {readFileSync, existsSync} from 'node:fs';
import {createServer} from 'node:http';
import {EventEmitter} from 'node:events';

const migration=readFileSync(new URL('migration.sql',import.meta.url),'utf8');
const validAlias=value=>typeof value==='string'&&/^[A-Za-z0-9-]{1,48}$/.test(value);
function validEvent(e){return e&&Object.keys(e).sort().join(',')==='action,event_id,operation,order,quantity,tenant,version'&&[e.tenant,e.event_id,e.operation,e.order].every(validAlias)&&['create','update','cancel'].includes(e.action)&&Number.isInteger(e.version)&&e.version>=1&&e.version<=10&&Number.isInteger(e.quantity)&&e.quantity>=0&&e.quantity<=8}

export class Store {
  constructor(path,scope,{reopen=false}={}){
    if(reopen!==existsSync(path))throw Error('Refusing unexpected database lifecycle');
    this.db=new DatabaseSync(path);
    this.db.exec('PRAGMA busy_timeout=1500; PRAGMA synchronous=FULL; PRAGMA journal_mode=WAL');
    if(!reopen){this.db.exec(migration);this.db.prepare('INSERT INTO run VALUES (?,0,0)').run(scope)}
    this.scope=scope;
    if(this.db.prepare('SELECT scope FROM run').get()?.scope!==scope){this.db.close();throw Error('Run scope mismatch')}
  }
  close(){this.db.close()}
  tx(action){this.db.exec('BEGIN IMMEDIATE');try{const result=action();this.db.exec('COMMIT');return result}catch(e){this.db.exec('ROLLBACK');throw e}}
  snapshot(action){this.db.exec('BEGIN');try{const result=action();this.db.exec('COMMIT');return result}catch(e){this.db.exec('ROLLBACK');throw e}}
  recordHistory(){
    // The counter and actual committed state row are written together while
    // holding SQLite's write transaction lock. Rollback rolls both back.
    const {watermark}=this.db.prepare('UPDATE run SET watermark=watermark+1 WHERE scope=? RETURNING watermark').get(this.scope);
    const {total}=this.db.prepare('SELECT coalesce(sum(quantity),0) AS total FROM orders').get();
    this.db.prepare('INSERT INTO history VALUES (?,?,?)').run(watermark,this.scope,total);
  }
  effect(e,operation=e.operation){
    const args=[e.tenant,operation,e.action,e.version,e.quantity];
    this.db.prepare('INSERT INTO effects VALUES (?,?,?,?,?)').run(...args);
    this.db.prepare('INSERT INTO jobs VALUES (?,?,?,?,?)').run(...args);
  }
  deliver(e,mode){
    let compensate=false;
    this.tx(()=>{
      this.db.prepare('UPDATE run SET received=received+1 WHERE scope=?').run(this.scope);
      const fresh=this.db.prepare('INSERT OR IGNORE INTO receipts VALUES (?,?)').run(e.tenant,e.event_id).changes===1;
      if(!fresh){
        if(mode==='double-drop'&&e.tenant==='tenant-A'&&e.operation==='update'){this.effect(e);this.recordHistory()}
        if(mode==='duplicate-job'&&e.tenant==='tenant-A'&&e.operation==='update'){this.db.prepare('INSERT INTO jobs VALUES (?,?,?,?,?)').run(e.tenant,e.operation,e.action,e.version,e.quantity);this.recordHistory()}
        return;
      }
      if(this.db.prepare('INSERT OR IGNORE INTO decisions VALUES (?,?)').run(e.tenant,e.operation).changes!==1)return;
      const existing=this.db.prepare('SELECT version,status FROM orders WHERE tenant=? AND order_id=?').get(e.tenant,e.order);
      const accepted=mode==='stale-update'&&e.operation==='stale'||(e.action==='create'?!existing&&e.version===1:existing?.status==='open'&&e.version===existing.version+1);
      this.db.prepare('INSERT INTO settlements VALUES (?,?,?)').run(e.tenant,e.operation,accepted?1:0);
      if(!accepted)return;
      let quantity=e.action==='cancel'?0:e.quantity;
      if(mode==='transient'&&e.tenant==='tenant-A'&&e.operation==='update'){quantity=10;compensate=true}
      this.db.prepare('INSERT INTO orders VALUES (?,?,?,?,?) ON CONFLICT(tenant,order_id) DO UPDATE SET version=excluded.version,status=excluded.status,quantity=excluded.quantity').run(e.tenant,e.order,e.version,e.action==='cancel'?'canceled':'open',quantity);
      if(!(mode==='double-drop'&&e.tenant==='tenant-B'&&e.operation==='update')) this.effect(e,mode==='unexpected-key'&&e.tenant==='tenant-B'&&e.operation==='update'?'substituted':e.operation);
      this.recordHistory();
    });
    // An intermediate state is committed and then repaired in a separate
    // serialized transaction. The final business effects and total match.
    if(compensate)this.tx(()=>{this.db.prepare('UPDATE orders SET quantity=? WHERE tenant=? AND order_id=?').run(e.quantity,e.tenant,e.order);this.recordHistory()});
    if(mode==='history-gap'&&e.operation==='cancel'&&e.tenant==='tenant-A')this.tx(()=>this.db.prepare('DELETE FROM history WHERE sequence=2').run());
    if(mode==='history-conflict'&&e.operation==='cancel'&&e.tenant==='tenant-A')this.tx(()=>this.db.prepare("UPDATE history SET scope='foreign-scope' WHERE sequence=2").run());
  }
}

// HTTP is deliberately small, loopback-only, and bounded. The observer is
// injected as a separate function; the handler never reads its expectations.
export async function startServer(store,observer,{mode='correct',loseAck=false}={}){
  let lost=false;
  const events=new EventEmitter();
  const server=createServer({requestTimeout:3000,headersTimeout:2000,maxHeaderSize:8192},async(req,res)=>{
    if(req.method==='GET'&&req.url==='/health'){res.writeHead(200,{'Content-Length':0});res.end();return}
    if(req.method==='GET'&&req.url==='/state'){
      if(mode==='missing-observer'){res.writeHead(503);res.end();return}
      try{const data=JSON.stringify(observer(store));res.writeHead(200,{'Content-Type':'application/json','Content-Length':Buffer.byteLength(data)});res.end(data)}catch{res.writeHead(503);res.end()}return;
    }
    if(req.method!=='POST'||req.url!=='/events'){res.writeHead(404);res.end();return}
    try{
      let size=0;const chunks=[];
      for await(const chunk of req){size+=chunk.length;if(size>4096){res.writeHead(413);res.end();return}chunks.push(chunk)}
      const event=JSON.parse(Buffer.concat(chunks).toString('utf8'));
      if(!validEvent(event)){res.writeHead(400);res.end();return}
      store.deliver(event,mode);
      if(loseAck&&!lost){lost=true;events.emit('committed');req.socket.destroy();return}
      res.writeHead(200,{'Content-Length':0});res.end();
    }catch{if(!res.headersSent)res.writeHead(503);res.end()}
  });
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve)});
  return {origin:`http://127.0.0.1:${server.address().port}`,events,close:()=>new Promise(resolve=>{server.close(resolve);server.closeAllConnections()})};
}

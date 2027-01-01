// Independent public synthetic expectations. The consumer does not import these.
export const TENANTS = ["tenant-A", "tenant-B"];
function event(tenant, eventId, operation, action, version, quantity) {
  return {tenant, event_id: eventId, operation, order: "order-1", action, version, quantity};
}
// Each dependency is a batch barrier; events within a batch are independent.
// A distinct transport key on B's retry still names the same operation.
export const GROUPS = [
  {id:"create", after:[], events:TENANTS.map(t=>event(t,"event-create","create","create",1,2))},
  {id:"update", after:["create"], events:TENANTS.map(t=>event(t,"event-update","update","update",2,3))},
  {id:"retry-update", after:["update"], events:[event(TENANTS[0],"event-update","update","update",2,3),event(TENANTS[1],"event-update-retry","update","update",2,3)]},
  {id:"cancel", after:["retry-update"], events:TENANTS.map(t=>event(t,"event-cancel","cancel","cancel",3,0))},
  {id:"retry-cancel", after:["cancel"], events:TENANTS.map(t=>event(t,"event-cancel","cancel","cancel",3,0))},
  {id:"late-stale", after:["retry-cancel"], events:TENANTS.map(t=>event(t,"event-late","stale","update",2,4))},
];
export const EVENTS = GROUPS.flatMap(g=>g.events);
export const EFFECTS = [
  ["tenant-A","create","create",1,2],["tenant-A","update","update",2,3],["tenant-A","cancel","cancel",3,0],
  ["tenant-B","create","create",1,2],["tenant-B","update","update",2,3],["tenant-B","cancel","cancel",3,0],
];
export const SETTLEMENTS = [
  ["tenant-A","create",1],["tenant-A","update",1],["tenant-A","cancel",1],["tenant-A","stale",0],
  ["tenant-B","create",1],["tenant-B","update",1],["tenant-B","cancel",1],["tenant-B","stale",0],
];
export const ORDERS = [["tenant-A","order-1",3,"canceled",0],["tenant-B","order-1",3,"canceled",0]];
export const JOBS = EFFECTS.map(([tenant,op,action,version,quantity])=>[tenant,op,action,version,quantity]);

function counts(rows) {
  const result=new Map();
  for(const row of rows){const key=JSON.stringify(row);result.set(key,(result.get(key)||0)+1)}
  return result;
}
export function difference(expected,actual) {
  const want=counts(expected), have=counts(actual);
  let missing=0,unexpected=0;
  for(const [key,n] of want)missing+=Math.max(0,n-(have.get(key)||0));
  for(const [key,n] of have)unexpected+=Math.max(0,n-(want.get(key)||0));
  return {missing,unexpected};
}

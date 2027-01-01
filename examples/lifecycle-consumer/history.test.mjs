import test from 'node:test';
import assert from 'node:assert/strict';
import {inspectHistory} from './history.mjs';
const scope='scope-public';
const base={scope,expectedScope:scope,watermark:2,terminal:true,serialized:true,entries:[{scope,sequence:1,total:10},{scope,sequence:2,total:2}]};
test('complete ledger observes intermediate violation despite correct final total',()=>{const h=inspectHistory(base);assert.equal(h.complete,true);assert.equal(h.violations,1)});
test('gap, duplicate, foreign scope, invalid watermark, absent terminal and nonserialized allocation cannot establish history',()=>{
  for(const change of [{entries:[base.entries[1]]},{entries:[base.entries[0],base.entries[0]]},{entries:[{...base.entries[0],scope:'other'},base.entries[1]]},{watermark:129},{terminal:false},{serialized:false},{scope:'other'},{entries:Array(129).fill(base.entries[0])}]){
    const h=inspectHistory({...base,...change});assert.equal(h.complete,false);assert.equal(Object.hasOwn(h,'violations'),false);
  }
  assert.equal(inspectHistory({...base,entries:[base.entries[1]]}).gaps,1);
});

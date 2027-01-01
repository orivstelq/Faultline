// A reusable verifier over a consistent, serialized, committed-effect ledger.
// Allocation order is insufficient; the observer must attest that the bounded
// ledger is written atomically with effects under a serialized transaction.
export const MAX_HISTORY=128;
export function inspectHistory({scope, expectedScope, watermark, terminal, serialized, entries, maxEntries=MAX_HISTORY}) {
  const bound=Number.isSafeInteger(maxEntries)&&maxEntries>=1&&maxEntries<=MAX_HISTORY;
  const saneWatermark=Number.isSafeInteger(watermark)&&watermark>=0&&bound&&watermark<=maxEntries;
  const bounded=Array.isArray(entries)&&bound&&entries.length<=maxEntries;
  let gaps=0, conflicts=0, violations=0;
  if(bounded&&saneWatermark){
    const seen=new Set();
    for(const row of entries){
      if(row.scope!==expectedScope || !Number.isSafeInteger(row.sequence) || row.sequence<1 || row.sequence>watermark || seen.has(row.sequence) || !Number.isSafeInteger(row.total)) conflicts++;
      else {seen.add(row.sequence);if(row.total<0||row.total>8)violations++}
    }
    gaps=watermark-seen.size;
  }
  const complete=scope===expectedScope&&terminal===true&&serialized===true&&bounded&&saneWatermark&&gaps===0&&conflicts===0&&entries.length===watermark;
  // Counts only. Missing violations intentionally prevents a green gate when
  // continuity has not been established. Invalid bounds do not export values.
  return {version:1,scope:scope===expectedScope?scope:"unknown",terminal:terminal===true,watermark:saneWatermark?watermark:0,entries:bounded?entries.length:0,gaps,conflicts,complete,...(complete?{violations}:{})};
}

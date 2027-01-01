"use strict";
// The worker receives only local byte buffers. It never sends report data over
// the network, and it is terminated on cancellation or reset.
(() => {
  let worker, serial = 0;
  function terminate() { if (worker) worker.terminate(); worker = undefined; }
  async function invoke(operation, files, signal) {
    const buffers = await Promise.all(files.map(file => file.arrayBuffer()));
    if (signal.aborted) throw new DOMException("Canceled", "AbortError");
    if (!worker) worker = new Worker("worker.js");
    const current = worker, id = ++serial;
    return new Promise((resolve, reject) => {
      function cleanup() { signal.removeEventListener("abort", abort); current.removeEventListener("message", message); current.removeEventListener("error", failure); }
      function abort() { cleanup(); if (worker === current) terminate(); reject(new DOMException("Canceled", "AbortError")); }
      function failure() { cleanup(); if (worker === current) terminate(); reject(Error("validator_unavailable")); }
      function message(event) { if (event.data.id !== id) return; cleanup(); const value=event.data.result; if(value.error) reject(Error(value.error)); else resolve(value); }
      signal.addEventListener("abort",abort,{once:true}); current.addEventListener("message",message); current.addEventListener("error",failure,{once:true});
      current.postMessage({operation,buffers,id},buffers);
    });
  }
  window.faultlineBrowser = {validate:(file,signal)=>invoke("validate",[file],signal),compare:(base,candidate,signal)=>invoke("compare",[base,candidate],signal),reset:terminate};
})();

// Candidate public-only history example. Reuse the same validated local import
// path; the worker and shared renderer never receive unvalidated structures.
document.addEventListener("DOMContentLoaded",()=>{
  const button=document.getElementById("history-example");if(!button)return;
  button.onclick=async()=>{
    try{const response=await fetch("examples/history.json");if(!response.ok)throw Error();await loadReport(new File([await response.blob()],"Public committed history.json",{type:"application/json"}));}
    catch{notice("Could not load the public history example.")}
  };
  if(location.hash==="#history-example")button.click();
});

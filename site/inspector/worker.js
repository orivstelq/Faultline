"use strict";
importScripts("wasm_exec.js");
const go = new Go();
const ready = (async () => {
  const response = await fetch("validator.wasm", {credentials: "same-origin"});
  if (!response.ok) throw Error("validator unavailable");
  const module = await WebAssembly.instantiate(await response.arrayBuffer(), go.importObject);
  go.run(module.instance);
})();
self.onmessage = async ({data}) => {
  try {
    await ready;
    const result = self.faultlineInspect(data.operation, ...data.buffers.map(b => new Uint8Array(b)));
    self.postMessage({id: data.id, result: JSON.parse(result)});
  } catch {
    self.postMessage({id: data.id, result: {error: "validator_unavailable"}});
  }
};

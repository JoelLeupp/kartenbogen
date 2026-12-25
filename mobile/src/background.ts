/** Calls tasks in the worker as if they were normal functions. */

import type { Tasks } from "./tasks";
import type { Request } from "./worker";
import TaskWorker from "./worker?worker";

type Remote = {
  [K in keyof Tasks]: (...args: Parameters<Tasks[K]>) => Promise<Awaited<ReturnType<Tasks[K]>>>;
};

const worker = new TaskWorker();
const waiting = new Map<number, { resolve: (value: never) => void; reject: (e: Error) => void }>();
let next = 0;

worker.onmessage = ({ data: { id, result, error } }) => {
  const caller = waiting.get(id);
  waiting.delete(id);
  if (error === undefined) caller?.resolve(result as never);
  else caller?.reject(new Error(error));
};
worker.onerror = (event) => {
  for (const { reject } of waiting.values()) reject(new Error(event.message));
  waiting.clear();
};

export const background = new Proxy({} as Remote, {
  get: (_, name: keyof Tasks) => (...args: unknown[]) =>
    new Promise((resolve, reject) => {
      const id = next++;
      waiting.set(id, { resolve, reject });
      // Pages are large: hand their memory over instead of copying it.
      const transfer = name === "setPage" ? [(args[0] as { data: Uint8Array }).data.buffer] : [];
      worker.postMessage({ id, name, args } satisfies Request, transfer as Transferable[]);
    }),
});

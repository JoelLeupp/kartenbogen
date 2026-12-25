/** Entry point of the worker. Answers one message at a time. */

import { type Tasks, tasks } from "./tasks";

export interface Request {
  id: number;
  name: keyof Tasks;
  args: unknown[];
}

let queue: Promise<void> = Promise.resolve();

self.onmessage = ({ data: { id, name, args } }: MessageEvent<Request>) => {
  queue = queue.then(async () => {
    try {
      const result = await (tasks[name] as (...args: unknown[]) => unknown)(...args);
      self.postMessage({ id, result });
    } catch (error) {
      self.postMessage({ id, error: String(error) });
    }
  });
};

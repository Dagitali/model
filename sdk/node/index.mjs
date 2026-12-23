// Synchronous local client. No shell or network transport is involved.
import { spawnSync } from "node:child_process";

export const API_VERSION = 1;

export class SDKError extends Error {
  constructor({code, message, ...details}) {
    super(message);
    this.name = "SDKError";
    this.code = code;
    this.details = details;
  }
}

export class Client {
  constructor({command = "model", args = [], cwd, timeout = 60000} = {}) {
    this.command = command;
    this.args = [...args, "sdk"];
    this.cwd = cwd;
    this.timeout = timeout;
  }

  batch(calls) {
    if (!calls.length) return [];
    const input = calls.map(({method, params}, i) =>
      JSON.stringify({version: API_VERSION, id: String(i), method, params})
    ).join("\n") + "\n";
    const proc = spawnSync(this.command, this.args, {
      cwd: this.cwd, input, encoding: "utf8", timeout: this.timeout,
      maxBuffer: 16 * 1024 * 1024, windowsHide: true
    });
    if (proc.error || proc.status !== 0) {
      throw new SDKError({code: "TRANSPORT_ERROR",
        message: proc.error?.message || proc.stderr || "MODEL exited unexpectedly"});
    }
    try {
      const lines = proc.stdout.trimEnd().split("\n");
      if (lines.length !== calls.length) throw new Error("Wrong response count");
      return lines.map((line, i) => {
        const reply = JSON.parse(line);
        if (reply.version !== API_VERSION || reply.id !== String(i) ||
            ("result" in reply) === ("error" in reply) ||
            !(reply.result?.ontology || reply.error?.code)) {
          throw new Error("Invalid MODEL SDK v1 response at index " + i);
        }
        return reply;
      });
    } catch (error) {
      throw new SDKError({code: "PROTOCOL_ERROR", message: error.message});
    }
  }

  request(method, params) {
    const [reply] = this.batch([{method, params}]);
    if (reply.error) throw new SDKError(reply.error);
    return reply.result;
  }

  infer(operation, expression, input) {
    return this.request("infer", {...input, operation, expression});
  }
  check(input) { return this.request("check", input); }
  ask(goal, input) { return this.request("ask", {...input, goal}); }
  select(query, input) { return this.request("select", {...input, query}); }
}

// Run the same synthetic policy through one local SDK process or container.
import { readFileSync } from "node:fs";
import { Client } from "@dagitali/model/v1";

const source = readFileSync(new URL("./orders.model", import.meta.url), "utf8");
const container = {
  command: "docker",
  args: [
    "run", "--rm", "-i", "--pull=never", "--network=none", "--read-only",
    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--memory=512m",
    "--cpus=1", "--pids-limit=64", "model-orders:local",
  ],
};
const client = new Client(process.argv.includes("--container") ? container : {});
const calls = ["Alpha", "Beta", "Gamma"].map(order => ({
  method: "infer",
  params: {
    operation: "prove", expression: `${order} is_a ReleaseCandidate`,
    engine: "logic", source,
  },
}));

// Keep diagnostics and partial batches out of the decision stream.
try {
  const results = client.batch(calls).map(reply => {
    if (reply.error) throw new Error("Order check failed");
    return reply.result;
  });
  console.log(JSON.stringify(results, null, 2));
} catch {
  console.error("Order check failed. Verify the SDK installation or container.");
  process.exitCode = 1;
}

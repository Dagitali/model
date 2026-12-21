import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { API_VERSION, Client, SDKError } from "./index.mjs";

const root = fileURLToPath(new URL("../../", import.meta.url));
const cases = JSON.parse(readFileSync(new URL("../../spec/sdk-v1-cases.json", import.meta.url)));
const client = new Client({cwd: root});
assert.equal(API_VERSION, 1);
assert.deepEqual(client.batch([]), []);
const replies = client.batch(cases);
for (const [i, {expected, error, method}] of cases.entries()) {
  const {result, error: diagnostic} = replies[i];
  if (error) {
    assert.equal(diagnostic.code, error);
    assert.ok(diagnostic.message);
  } else {
    assert.ok(result, JSON.stringify(diagnostic));
    const {explanation, ...stable} = result;
    assert.deepEqual(stable, expected);
    if (method === "ask") assert.ok(explanation.length);
  }
}
const input = {file: "examples/negation.model"};
assert.equal(client.check(input).valid, true);
assert.equal(client.ask("Tile is_a Circle", input).status, "DISPROVED");
assert.deepEqual(client.select("?x where ?x is_a Square", input).rows, [["Tile"]]);
assert.throws(() => client.check({source:"bad"}), e =>
  e instanceof SDKError && e.code === "MODEL_ERROR" && e.details.line === 1);
assert.throws(() => new Client({command: "nonexistent-model-sdk-command"}).check(input),
  e => e instanceof SDKError && e.code === "TRANSPORT_ERROR");
const forecast = {file: "examples/reasoning.model"};
const proof = client.infer("prove", "entropy(Sunny) = 2 * probability(Sunny)", forecast);
assert.deepEqual(proof.engines, ["information", "probability"]);
assert.equal(proof.status, "PROVED");
assert.equal(proof.evidence[1].mass, "1/2");
assert.throws(() => client.infer("evaluate", "entropy(Sunny)", {...forecast, engine:"logic"}),
  e => e instanceof SDKError && e.code === "ENGINE_MISMATCH");
console.log(cases.length + " shared Node.js cases and client checks passed");

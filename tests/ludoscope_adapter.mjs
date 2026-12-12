// Opt-in real adapter test. The loopback Collector and all identities are disposable.
import assert from "node:assert/strict";
const [, , moduleUrl, endpoint] = process.argv;
assert.equal(new URL(endpoint).hostname, "127.0.0.1");
const { ChronicleHttpAdapter } = await import(moduleUrl);
const adapter = new ChronicleHttpAdapter({
  endpoint,
  token: "agent-a",
  projectId: "game-one",
  agentId: "agent-a",
  allowLoopbackHttp: true,
});
const signal = AbortSignal.timeout(10000);
const common = {
  api_version: "1.0", request_id: "request-1", project_id: "game-one",
  agent_id: "agent-a", task_id: "task-1", session_id: "session-a",
  timestamp: "2026-01-02T03:04:05Z", context: { subject: "Restock mechanic" },
  artifact_refs: [], evidence: [],
};
const history = await adapter.getProjectContext({...common, status: "submitted"}, signal);
assert.equal(history.rejected_alternatives.length, 1);
assert.deepEqual(history.experiments.map(x => x.result.split(";")[0].slice(1)), [
  "simulation", "engineering_test", "human_playtest",
]);
const analysis = {
  ...common, profile: "ludoscope.fip-v1-draft.1", status: "completed",
  confidence: { level: "unknown", rationale: "Synthetic only", calibrated: false },
  analysis_id: "fixture-1", lenses: [], findings: [], problems: [], recommendations: [],
  hypotheses: [{ id: "h-1", statement: "Visible timing might help",
    claim_type: "DESIGN_HYPOTHESIS", falsification: "No rule recall",
    metric: "Recall" }],
  alternatives: [], validation: [], markdown: "Do not transmit this sentinel",
  history: { available: true, limitations: [], decision_ids: [],
    rejected_alternative_ids: history.rejected_alternatives.map(d => d.id),
    experiment_ids: history.experiments.map(e => e.id) },
};
const ack = await adapter.publishAnalysis(analysis, signal);
assert.deepEqual(await adapter.publishAnalysis(analysis, signal), ack);
process.stdout.write(ack.receipt_id);

# WORLD FORGE and Ludoscope

12 December 2026 · tested with synthetic projects on loopback HTTP

The public [Ludoscope main revision](https://github.com/IgorKramar/ludoscope/tree/2c2b99979d2e49d9a241384f0a40cb193a9be7d2) reports 0.6.0. The separate [0.7.0 HTTP adapter revision](https://github.com/IgorKramar/ludoscope/blob/777fe190ba3b4d1d1f2c79a608e9ef33aac496fe/src/integration/chronicle-http.ts) supports Chronicle FIP v1 contract 1.0.0. No release tags were advertised by the remote at inspection. The installed adapter's TypeScript source matched the latter file. The check used its compiled JavaScript, Node 26.12.0 and an isolated Collector. No global installation or configuration changed.

## Producer mapping

| WORLD FORGE concept | FIP representation | Reading rule |
|---|---|---|
| Mechanic, hypothesis or recommendation | `game_design` KnowledgeRecord, initially `proposed`, with primary source event IDs | Follow revisions by `knowledge_id`, including retractions. |
| Design choice | DecisionRecord, category `game_design` | Select the latest valid revision per `decision_id`. Retain rejected alternatives. Acceptance needs `decide` and evidence. |
| Experiment | AgentEvent with `category=experiment`, `event_type=experiment.result`, `status=completed` | Decode the strict three-field summary below. Preserve both origin and provenance. |
| Engineering test | TestResult linked to its event | Keep runner, execution status and exit code. A passed engineering check cannot establish player experience. |
| Output | ArtifactReference with authorized URI and optional digest | Link by `artifact_id` and preferably its immutable `record_id`. Do not retrieve content without authorization. |
| Revision | New record ID and next revision with `supersedes` pointing to the last record ID | Never revise an AgentEvent. Submit a new observation when conditions change. |

Ludoscope 0.7.0 expects the experiment `summary` to contain a JSON **string** encoding exactly the following shape.

```json
{"question":"When does stock return?","result":"Synthetic economy model replenishes every third turn","data_origin":"simulation"}
```

Allowed origins are `simulation`, `engineering_test` and `human_playtest`. Use the last only for actual human observations outside explicitly synthetic fixtures. A model run and an automated assertion cannot replace them. The 4000-character FIP summary limit includes JSON formatting. Reserve room for the adapter's origin and provenance prefix. Reject malformed or redacted JSON, and mark history as partial on failure.

The 0.7.0 adapter reads state, decisions, artifacts and experiment history. It publishes a bounded `ludoscope.analysis` event and one proposed KnowledgeRecord. Other producers must register experiments, external artifacts and subsequent revisions separately. The adapter's internal draft profile `ludoscope.fip-v1-draft.1` is distinct from the Chronicle wire contract. The host owns consent, project selection and the full analysis. See [the adapter guide](https://github.com/IgorKramar/ludoscope/blob/777fe190ba3b4d1d1f2c79a608e9ef33aac496fe/docs/CHRONICLER_INTEGRATION.md).

## Compatibility issues to resolve with the host

- Use project and record IDs that start with an alphanumeric character and fit the adapter's 160-character RefId subset. Avoid `@` and slashes in project IDs. Some valid FIP identifiers exceed the adapter's accepted shape.
- An experiment represented only by a generic event or a TestResult is absent from the adapter's experiment list. Preserve the explicit summary contract.
- The adapter caps history traversal at ten pages per collection and applies its own output limits. A partial response cannot establish the absence of earlier work. Use the [native change reader](COGNITOME_HANDOFF.md) separately for durable replication.

## Reproduce

Install the Chronicle development dependencies. The regular suite covers the producer mapping and an independent Python consumer. To include a trusted, already built adapter with its own dependencies, pass its absolute module path explicitly. The test starts its own loopback server and supplies only disposable identities to Node. It never uses a configured Chronicle endpoint.

```sh
CHRONICLE_LUDOSCOPE_NODE=/absolute/path/to/node \
CHRONICLE_LUDOSCOPE_ADAPTER=/absolute/path/to/ludoscope/dist/integration/chronicle-http.js \
python -m pytest -q tests/test_handoffs.py::test_ludoscope_profile_and_world_forge_revisions
```

The optional adapter run read three distinct origin labels and one revised, rejected choice. Repeating the same analysis returned the same receipt and stored only one event and one proposed knowledge row. The original Markdown sentinel stayed out of both. No human participated. The complete WORLD FORGE workflow, adapter installation from scratch and production publication remain outside this check.

## Кратко по-русски

Адаптер Ludoscope 0.7.0 прочитал три вида синтетических результатов и последнюю редакцию отклонённого решения. Повторная отправка анализа сохранила одну запись события и одно предложение. В основной ветке Ludoscope на момент проверки оставалась версия 0.6.0. Для воспроизведения укажи путь к уже собранному адаптеру. Без этого пути тест проверяет только формат обмена и независимый клиент Python.

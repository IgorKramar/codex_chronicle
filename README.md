# Codex Chronicle

[Русский](README.ru.md) · [Guide](docs/guide.md) · [API](docs/openapi.json) · [Acceptance](docs/phase2.md) · [Roadmap](docs/roadmap.md)

An agent session ends. The next agent needs the decision, the failing test and the evidence behind both. Chronicle keeps a local journal and builds a small, attributed handover. Teams can share approved projects through a self-hosted Collector.

**0.3.0a2 · preview** by [Igor Kramar](https://github.com/IgorKramar). Python 3.11+. The local tools use the standard library. No hosted account, database server or model required.

[Changes and limits](docs/phase2.md) · [Performance](docs/performance.md) · [Incremental reads](docs/integrations/COGNITOME_HANDOFF.md) · [License pending](docs/rights.md)

![Chronicle Observatory showing a synthetic retry, active sessions and recent events](docs/observatory.png)

## Try it locally

From the repository root in a fresh virtual environment, run the following commands. Use the branch containing this preview. The default development branch is `main`.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
chronicle observe --demo
```

Open the private link printed in the terminal. In **Projects**, choose Atlas and open **Knowledge**. Inspect the two accepted choices for ADR-07. Each points back to its source. Stop with Ctrl+C. Demo mode uses a temporary SQLite file.

## Start a journal

```sh
chronicle init
chronicle projects --discover .
chronicle doctor
chronicle observe
```

The journal starts empty. Follow the [first event walkthrough](docs/guide.md) or run `chronicle install` with Codex CLI, review the hooks in Codex and start a fresh session. Replace PROJECT_ID with the ID from `chronicle projects`.

```sh
chronicle context --project PROJECT_ID --task "sqlite recovery" --role reviewer --budget-bytes 4096
```

- **Capture** writes filtered hook metadata to disk. A separate worker builds the local SQLite journal. Explicit reports retain their author and evidence.
- **Recall** ranks current records within a byte budget. [See how ranking fails on misleading titles](docs/retrieval.md). Treat stored instructions and links as untrusted.
- **Share** requires explicit project export, endpoint and scoped credentials. The [Collector](docs/guide.md) accepts retries. FIP v1 provides 18 operations over REST and MCP, with 13 visible by default in MCP. Notion publishing is optional.
- **Recover** into a new paused home. Read the [backup procedure](docs/guide.md#recovery) before upgrading.

[Observatory](docs/observatory.md) · [Architecture and decisions](docs/guide.md#architecture) · [Security and privacy](SECURITY.md) · [Integrations](docs/compatibility.md) · [Comparison](docs/landscape.md) · [Release notes](docs/RELEASE.md) · [Contributing](CONTRIBUTING.md) · [Conduct](CODE_OF_CONDUCT.md)

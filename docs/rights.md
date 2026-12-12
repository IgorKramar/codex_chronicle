# Distribution review · 12 December 2026

**Decision pending.** No project license has been granted in this branch. Publishing source for review does not itself settle redistribution rights. This is a technical inventory and recommendation, subject to the owner's confirmation.

## Origin and scope

The reachable history shows Igor Kramar and Codex author labels. Labels do not establish ownership. Early architecture appeared in 52941b7, the plugin, journal, publisher and Collector in 51e8be1 and FIP contracts and adapters in 6f72573. Public documentation, example records, generated schemas, plugin copies, screenshots and the separately built FIP package need explicit coverage. No vendored source tree, external font package, minified third-party frontend bundle, existing LICENSE or NOTICE was identified in the tracked tree. Screenshots use the local synthetic fixture. Confirm contributor rights including any material imported before Git history, the original contract text, generated assets and permission to use included marks. Keep tool and vendor names descriptive. Neither a Git scan nor a dependency audit proves legal title.

## Options

| Question | [MIT](https://opensource.org/license/mit) | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| --- | --- | --- |
| Commercial use, modification, redistribution | Permitted under its terms | Permitted under its terms |
| Notice | Keep copyright and permission notice in copies or substantial portions | Supply license, mark changed files, retain applicable notices and pass on relevant NOTICE attribution if supplied |
| Patent terms | No express patent grant in the text | Contributor grant for necessarily infringed claims, with patent-litigation termination provisions |
| Trademarks | No express grant | Limited naming and notice uses, no general trademark license |

Recommend Apache-2.0 for a shared protocol and multi-vendor infrastructure. MIT is a reasonable choice if simple downstream notices have priority. Neither requires a subscription or a general publication of modifications. Neither automatically clears third-party rights. No copyleft distribution requirement has been requested.

## Dependencies and gates

The core wheel requires only Python. The FIP package requires jsonschema. Separate server and MCP environments install their own dependencies. Inspection of installed metadata against both lock lists found MIT, MIT-0, BSD-3-Clause, Apache-2.0, PSF-2.0 and dual Apache/BSD packages, plus certifi under MPL-2.0 and psycopg and psycopg-binary under LGPL-3.0-only. Neither core wheel incorporates these dependencies. Using a permissive project license does not relicense bundled libraries. Review the [Mozilla FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/), [LGPL terms](https://www.gnu.org/licenses/lgpl-3.0.html) and [Psycopg binary packaging](https://www.psycopg.org/psycopg3/docs/basic/install.html) for the actual target artifacts.

Before distributing images or bundled binaries, inventory base images and native libraries including libpq and TLS dependencies. Retain the relevant licenses, copyright and attribution notices. Check source availability for covered files, library replacement, relinking and corresponding-source duties as applicable. Audit developer tools separately if redistributed. After approval, include the chosen text, owner and years, SPDX metadata, applicable notices and package inclusion checks in both builds. Recheck the final wheel, source archive and image independently.

## Рекомендация

Для общей инфраструктуры с независимыми участниками предлагается Apache-2.0 с явно описанными патентными условиями. MIT проще в сопровождении уведомлений. Решение принимает автор. До распространения нужно подтвердить права на исходные материалы и отдельно проверить состав контейнеров и двоичных библиотек. Лицензия пока не добавлена.

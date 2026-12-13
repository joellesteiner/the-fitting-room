# Design documentation

| Document | What it holds | Report appendix |
| --- | --- | --- |
| [requirements.md](requirements.md) | Functional and non functional requirements, MoSCoW priority, status and evidence | A1 |
| [user_stories.md](user_stories.md) | Ten user stories with acceptance criteria, linked to the requirements | A1 |
| [architecture.md](architecture.md) | Architecture and data flow for version 1 (001) and version 2 (now), routes, sequence and data model | A2 |
| [change_log.md](change_log.md) | Every design change from version 1 to version 2, what prompted it and the evidence | A3 |
| [diagrams](diagrams) | Mermaid sources for every diagram | A2 |

Architecture decision records are in [../adr](../adr) (appendix A4).

## Keeping the documents true

`tools/tests/test_design_docs.py` fails the build when the documents fall behind the code: a route the server handles but the route table does not list, a table in the database schema missing from the data model, a diagram source that differs from its copy in `architecture.md`, or an ADR the change log does not cite.

## Rendering the diagrams as images

The images in `evidence/design` were made with the Mermaid command line tool:

```
mmdc -i docs/design/diagrams/architecture_v2.mmd -o evidence/design/20261213_architecture_v2.png -b white -s 2
```

# Research agent skills

Selected 2026-10-12 after searching upstream repositories and inspecting the
skill entry points. These are reusable procedures, not a certification of
research quality. The small selected set covers evidence appraisal, writing and
reproducible analysis; generic training/infrastructure skills are deferred until
the project needs them.

| Skill | Source | When to load |
|---|---|---|
| [tracking-research](../.agents/skills/tracking-research/SKILL.md) | Project-authored from existing evaluation contracts and failure audits | Designing/reproducing tracking experiments |
| [scientific-critical-thinking](../.agents/skills/scientific-critical-thinking/SKILL.md) | [K-Dense](https://github.com/K-Dense-AI/scientific-agent-skills/tree/a1043ef544e3a100c28e70a736b6cf32554d0677/skills/scientific-critical-thinking) | Claim/evidence checks, confounders, experimental units |
| [ml-paper-writing](../.agents/skills/ml-paper-writing/SKILL.md) | [Orchestra Research](https://github.com/Orchestra-Research/AI-Research-SKILLs/tree/773a52944ba4747a18bd4ae9ade53fff041adcbc/20-ml-paper-writing/ml-paper-writing) | Actual paper drafting, verified citations, reviewer-facing evidence |
| [jupyter-notebook](../.agents/skills/jupyter-notebook/SKILL.md) | [OpenAI](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/jupyter-notebook) | Reproducible exploratory notebooks when needed |

Installed with the official skill-installer to project `.agents/skills/` using
pinned commits. [skills.lock.json](skills.lock.json) records source paths, exact
commits and SHA-256 for every vendored file. Upstream content is preserved with
license notices (root licenses copied where a skill lacked its own). The project
skill is original. No external MCP service, paid API or package dependency was
installed just because a skill suggested it.

## Selection and adaptation

K-Dense's experimental-unit and confounder guidance fits this audit; medical
grading frameworks are not automatically appropriate to ML benchmarks. Orchestra's
paper workflow is useful when a manuscript is requested, but its templates and
venue policies need fresh verification. OpenAI's notebook scaffolding is scoped
to notebooks; this repository keeps its existing tested script harness.

The upstream documents include optional services, cross-skill links and broad
advice. They do not override project/user instructions or authorize data transfers,
unrequested infrastructure changes or compute. Read only the relevant sections.
Installing these skills does not mean their external services or all bundled
LaTeX templates were executed or validated.

## Maintenance

Skills are available for discovery on the next agent turn/session; `AGENTS.md`
also routes to them explicitly. Before an update, review upstream diffs, retain
licenses, refresh the lock and validate the skill frontmatter. Avoid floating
`main` installs for a published research workflow.

Search sources reviewed: [OpenAI skills](https://github.com/openai/skills),
[K-Dense scientific skills](https://github.com/K-Dense-AI/scientific-agent-skills),
[Orchestra AI Research Skills](https://github.com/Orchestra-Research/AI-Research-SKILLs).
This records software provenance, not an endorsement or an empirical comparison
of agent performance.

---
title: How Anthropic's own people work with Claude, from published sources, 2026-12-02
status: current
date: 2026-12-02
source: web search and one transcript read in this chat; certainty marked per item
links: references/stack-comparison-2026-12-02.md
---
Why it matters: the environment Stewie runs in is built by Anthropic for its models, and the two adapt to each other. The stack follows the model (Claude Code dropped embeddings for grep and glob because the model searched better that way); the model follows the formats Anthropic uses (XML structure is what it was fine-tuned on, said in the talk below).

**Prompting 101** (Hannah Moran and Christian Ryan, Applied AI, Code w/ Claude, 2025-05-22; transcript read at https://lawwu.github.io/transcripts/ysPbXH0LpIE.html, first 20 minutes verbatim, the rest only summarized there). A prompt in order: task context (role and task), the variable content, detailed step-by-step instructions, examples (many hard cases), reminders of what is critical, output format; static parts in the system prompt, where they can be cached. XML tags name what each part holds. The order in which Claude analyzes information matters. Prompting is iterative and empirical. No mention of graphs; memory appears only as conversation history.

**The Claude Code team** (secondary sources summarizing a January 2026 thread by Boris Cherny and interviews; figures uncertain): https://www.infoq.com/news/2026/01/claude-code-creator-workflow, https://dev.to/sivarampg/how-the-creator-of-claude-code-uses-claude-code-a-complete-breakdown-4f07. A mistake becomes a line in a short shared `CLAUDE.md` in git, often added through `@claude` in pull request review ("compounding engineering"); the person decides what was a mistake. Giving Claude a way to verify its own work is called the most important practice. Plan mode first; safe commands pre-allowed instead of skipping permissions; formatting and gate hooks; commands and skills for repeated work; subagents; several sessions in parallel; MCP for outside tools.

**Agentic search over indexes** (Boris Cherny, Latent Space, May 2025, as reported at https://officechai.com/ai/claude-researcher-explains-how-agentic-search-performed-better-than-rag-for-code-generation/): an early Claude Code used embeddings; letting the model run grep and glob worked better, by some internal benchmarks but "mostly vibes".

**Verification loops** (Anthropic, https://claude.com/resources/articles/building-verification-loops-in-claude-code-with-skills): checks chained as skills (`/code-review`, `/simplify`, `/verify`); a Stop hook can block a turn until a check passes; chained loops cost tokens, so test them before spreading them.

**Context engineering** (Anthropic, https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents; read through summaries): the smallest set of high-signal tokens; `CLAUDE.md` up front, files fetched just in time; notes kept outside the window (a notes file, a todo list).

Read again: the two Anthropic pages above, and the talk's video (https://www.youtube.com/watch?v=ysPbXH0LpIE) for its last minutes.

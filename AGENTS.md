# Instructions for AI Agents

These instructions apply to AI coding assistants and agents working in this repository.

## Disclose AI assistance in pull requests and bug reports

Whenever an AI assistant or agent contributes to, prepares, or submits a pull request or bug report for this repository, the pull request description or bug report body **must identify the AI tool that was used**.

Include an **AI disclosure** section using this format:

```markdown
### AI disclosure
- **AI tool:** [Claude, ChatGPT, GitHub Copilot, etc.]
- **Model/version:** [Exact model and version, if known; otherwise say "Unknown"]
- **Contribution:** [What the AI helped with: code, debugging, investigation, writing, review, etc.]
- **Human review:** [Who reviewed or tested the contribution, or "Not yet reviewed"]
```

### Requirements

- Name the actual AI product or agent (for example, Claude Code, ChatGPT, or GitHub Copilot). Do not use vague descriptions such as "AI-generated."
- Include the model name and version when the tool makes that information available. Never guess; write "Unknown" when it is not available.
- If multiple AI tools contributed, list each one and briefly describe its role.
- Be clear about which parts were AI-assisted and which were written or verified by a human.
- Do not claim that a human ran tests, reproduced a bug, or reviewed code unless that actually happened.
- For bug reports, AI-generated summaries must be based on the reporter's observed behavior, logs, and reproduction steps. Do not present guesses as confirmed findings.
- If no AI assistance was used, write **"AI assistance: None"** so maintainers can distinguish manual submissions from undisclosed AI-assisted ones.
- Do not include private prompts, credentials, hidden reasoning, or other sensitive information. The disclosure is about the tool and its contribution, not private conversation contents.

This is a transparency requirement, not a prohibition on AI-assisted contributions. AI-generated code and reports are still subject to the repository's normal review, testing, and contribution requirements.

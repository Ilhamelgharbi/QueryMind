# Contributing to QueryMind (simplified GitFlow)

We use a simplified GitFlow: three kinds of branches, nothing more.

## Branches

| Branch | Purpose | Branches from | Merges into |
|---|---|---|---|
| `main` | Final, working version only | n/a | n/a |
| `develop` | Integration branch, always working | `main` | `main` (at the end) |
| `feature/<name>` | One feature or task | `develop` | `develop` |

### Our feature branches

```
feature/db-executor      Person A
feature/engine           Person A
feature/api              Person A
feature/llm-client       Person B
feature/prompts          Person B
feature/evaluation       Person B
feature/ui               Person C
feature/docker           Person C
feature/docs             Person C
```

## Workflow

1. Start from an up-to-date `develop`:
   ```bash
   git checkout develop && git pull
   git checkout -b feature/engine
   ```
2. Commit small and often.
3. Before opening a PR, bring `develop` into your branch:
   ```bash
   git fetch && git merge origin/develop
   ```
4. Open a pull request **into `develop`**. One teammate reviews it.
5. After merge, delete the feature branch.

## Delivery

When the demo works from a fresh clone on `develop`, open one pull request `develop` into `main` and tag it `v1.0`. Final README touches are done on `develop` before that PR.

## Rules

- **Never push directly** to `main` or `develop`.
- Keep feature branches short-lived (hours, not days) to avoid conflicts.

## Commit messages

- `feat:` new feature (`feat: add /explain endpoint`)
- `fix:` bug fix
- `docs:` documentation
- `test:` tests
- `chore:` setup, dependencies, config

## Code style

- Simple and readable over clever.
- Type hints on function signatures.
- One responsibility per file (see `DESIGN.md`, section 6).
- No dead code, no commented-out blocks.

## Secrets

- API keys go in `.env`, which is in `.gitignore`.
- Commit `.env.example` with placeholder values only.

## Contracts

The API and function contracts live in `DESIGN.md` (section 5). To change one, tell the team and update `DESIGN.md` in the same PR.

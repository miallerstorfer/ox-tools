# Permission Policies

## Permission Levels

| Level   | Description                       | Example Tools           |
|---------|-----------------------------------|-------------------------|
| read    | Read-only access                  | read_file, git_status   |
| write   | Can modify files/data             | write_file, git_commit  |
| execute | Can run commands/processes        | shell_exec              |
| admin   | Full access, system changes       | promote, demote         |

## Maturity Levels

| Level         | Visible to                | Description Prefix   |
|---------------|---------------------------|----------------------|
| stable        | All agents (by level)     | (none)               |
| beta          | All agents (by level)     | `[BETA] `            |
| experimental  | Only: tester, coordinator | `[EXPERIMENTAL] `    |

## Promotion Chain

```
experimental → beta → stable
```

- experimental → beta: automatically after passing tests
- beta → stable: manual human approval only
- Demotion on test failures: stable → beta, beta → experimental (>50% failures)

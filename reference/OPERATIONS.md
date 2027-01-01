# Weftlark 0.2 · 基础事件速查

[接入指南](../guides/getting-started.md) · [规范](../SPEC.md) · [机器查询](../AGENTS.md) · [字段表](../base/wire.json)

由 `reference.py --write` 生成。每行列出全部必填字段，示例指向一次接受该事件的轨迹和行号，从 1 开始计数。
Authorized role is checked at execution. The `local` configuration has no `by` field.

| 操作 / op | 角色 / role | 字段 / required fields | 案例与行 / case, line |
| --- | --- | --- | --- |
| `configure` | local | v, op, resource, profile, clock, frame, context, epoch, floor, skill, revision, mode, criterion, tick_ns, ttl_ns, inputs, axes | C1-01, 1 |
| `tick` | platform | v, op, resource, at_ns, by | C2-02, 7 |
| `veto` | platform | v, op, resource, active, at_ns, by | C3-06, 5 |
| `reconnect` | platform | v, op, resource, epoch, at_ns, by | C3-04, 5 |
| `context` | platform | v, op, resource, context, at_ns, by | C2-04, 7 |
| `delegate` | issuer | v, op, resource, profile, epoch, context, skill, revision, mode, criterion, goal, deadline_ns, lower, upper, at_ns, by, task, generation | C1-01, 2 |
| `observe` | observer | v, op, resource, sample, clear, values, at_ns, by, task, generation, clock, context, sampled_ns, error_ns | C1-01, 3 |
| `ask` | provider | v, op, resource, request, reason, until_ns, at_ns, by, task, generation | C1-04, 6 |
| `advise` | advisor | v, op, resource, request, context, goal, hint, at_ns, by, task, generation | C1-04, 8 |
| `resume` | provider | v, op, resource, request, sample, at_ns, by, task, generation | C2-01, 9 |
| `propose` | provider | v, op, resource, seq, sample, expires_ns, values, at_ns, by, task, generation | C1-01, 4 |
| `commit` | writer | v, op, resource, seq, at_ns, by, task, generation | C1-01, 5 |
| `ack` | device | v, op, resource, seq, at_ns, by, task, generation | C1-01, 6 |
| `finish` | provider | v, op, resource, at_ns, by, task, generation | C1-01, 7 |
| `revoke` | issuer | v, op, resource, at_ns, by, task, generation | C3-01, 7 |
| `effect` | observer | v, op, resource, proof, exited, at_ns, by, task, generation, clock, context, sampled_ns, error_ns | C1-01, 8 |
| `violation` | verifier | v, op, resource, proof, at_ns, by, task, generation | C4-03, 7 |
| `verify` | verifier | v, op, resource, proof, criterion, goal, target, constraints, history, at_ns, by, task, generation | C1-01, 9 |
| `exit` | platform | v, op, resource, proof, at_ns, by, task, generation | C1-01, 10 |

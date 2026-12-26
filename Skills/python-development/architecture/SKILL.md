---
name: architecture
description: >
  Design or review a genuine domain boundary, public module interface, dependency direction,
  or deployment split. Compare DDD and Hexagonal options only when actual domain or
  integration constraints justify them. Use code-quality for changes inside an established
  boundary and specialist guidance only when its boundary is affected.
---

# Application Architecture

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Use the [code principles](../code-quality/principles.md) when weighing changes to domain boundaries. Apply the layers below when the project domain and integration constraints justify them.

## Layers and Dependencies

Use [local code navigation](../../../shared/code-navigation.md) to trace dependency direction
through concrete callers. Verify runtime wiring and configuration before concluding that
a boundary is unused or can be split.

```
api/ → application/ → domain/ ← infrastructure/
```

| Layer | Depends On | Contains |
|-------|-----------|----------|
| Domain | Nothing | Entities, Value Objects, domain services, interfaces |
| Application | Domain | Use Cases, Application Services, DTOs |
| API | Application | Controllers, middleware, HTTP schemas |
| Infrastructure | Domain | Repositories, HTTP clients, DB, cache |

**DIP**: Domain defines interfaces → Infrastructure implements them.

## Key Concepts

- **Entities**: unique identity, contain behavior (not anemic models)
- **Value Objects**: immutable, self-validating (Money, Email, Address)
- **Domain Services**: logic spanning multiple entities, stateless
- **Ports & Adapters**: inbound (Use Case) and outbound (Repository) ports
- **DI**: binding at the entry point (main.py / dependencies.py)

## Choosing: Monolith vs Microservices

| Criterion | Monolith | Microservices |
|-----------|----------|---------------|
| Team | 1-5 people | 5+ people |
| Stage | Early | Mature |
| Scaling | Unified | Independent |
| Deployment | Simple | Complex |

More details:
- DDD (layers, entities, Bounded Contexts): [reference/ddd.md](reference/ddd.md)
- Hexagonal (ports, adapters, structure): [reference/hexagonal.md](reference/hexagonal.md)
- Monolith: [reference/monolith.md](reference/monolith.md)
- Microservices: [reference/microservices.md](reference/microservices.md)

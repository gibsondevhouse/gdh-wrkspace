# Plan: [Concise Feature or Initiative Name]

**Status:** Draft | Under Review | Approved | In Progress | Completed
**Created:** [YYYY-MM-DD]
**Author / Collaborators:** [Names / Agent]
**Context / Motivation:** [1-2 sentences on why this is being built or solved]

---

## 1. Problem Statement & Scope
- **Core Problem:** [What friction, limitation, or gap are we addressing?]
- **In Scope:**
  - [Deliverable / capability 1]
  - [Deliverable / capability 2]
- **Out of Scope (Non-Goals):**
  - [Explicit boundary / what we are not doing now]

---

## 2. Key Decisions & Rationales (Brainstorming Outcome)
| Decision Point | Option Chosen | Alternatives Considered | Rationale / Trade-offs |
| :--- | :--- | :--- | :--- |
| *e.g., Data Storage* | *SQLite / JSON* | *PostgreSQL / In-memory* | *Zero external dependencies, easy local setup* |
| *e.g., API Pattern* | *RESTful endpoints* | *GraphQL* | *Simpler client layer, existing convention* |

---

## 3. Architecture & Component Changes
```mermaid
flowchart TD
    User([User/Client]) --> Interface[UI / API Layer]
    Interface --> CoreService[Business Logic]
    CoreService --> Storage[(Persistence)]
```

- **Affected Components / Files:**
  - `path/to/component_a`: [Description of modifications]
  - `path/to/component_b`: [New file / schema addition]

---

## 4. Phased Implementation Roadmap

### Phase 1: Foundation & Spike / Setup
- [ ] Task 1.1: [Specific, verifiable action]
- [ ] Task 1.2: [Specific, verifiable action]
- **Exit Criteria / Checkpoint:** [How to verify Phase 1 is solid before moving forward]

### Phase 2: Core Implementation
- [ ] Task 2.1: [Key logic or component build]
- [ ] Task 2.2: [Integration of interfaces]
- **Exit Criteria / Checkpoint:** [Functional verification]

### Phase 3: Testing, Hardening & Verification
- [ ] Task 3.1: [Unit / integration test suites]
- [ ] Task 3.2: [Edge case verification & doc updates]

---

## 5. Risk Assessment & Mitigations
- **Risk:** [Potential failure mode, breaking change, or dependency issue]
  - *Mitigation:* [Preventive step or fallback plan]

---

## 6. Verification & Definition of Done (DoD)
- [ ] Automated tests pass (`npm test` / `pytest` / etc.)
- [ ] Type checks and linters clean
- [ ] User review / sign-off on behavior

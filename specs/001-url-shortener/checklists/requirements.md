# Agentic Software Engineering System — URL Shortener

## 1. Objective

Build a working prototype that transforms a requirement into a reviewable engineering outcome using an agentic execution model.

The system should demonstrate:

- Requirement understanding
- Task decomposition
- Multi-step execution
- Output generation and validation
- End-to-end SDLC automation with controlled autonomy

---

## 2. Scenario

Build a URL shortener service from scratch with:

- Core APIs
- Analytics
- Reliability features

Complete and improve the solution over a short development cycle using AI assistance such as coding assistants or LLM-based tools, while demonstrating sound engineering judgment.

---

## 3. Scope

The system should support the following types of software-engineering work:

- Greenfield scenarios, including new systems and new features
- Brownfield scenarios, including enhancements, refactors, and bug fixes
- Test improvements
- Documentation improvements
- Well-defined requirements
- Ambiguous requirements

---

## 4. Core Requirements

### 4.1 Requirement Understanding

The system must:

- Interpret the intent of a requirement
- Identify ambiguity
- Normalize the requirement into a clear engineering problem

### 4.2 Task Decomposition

The system must:

- Convert high-level requirements into actionable engineering tasks
- Identify task dependencies
- Determine appropriate task sequencing

### 4.3 Codebase Reasoning for Brownfield Work

For enhancements, refactors, bug fixes, and other brownfield scenarios, the system must:

- Identify impacted modules
- Identify impacted services
- Identify impacted APIs
- Identify impacted data flows
- Demonstrate understanding of the existing architecture

### 4.4 Workflow Orchestration

The agentic orchestration layer is a critical part of the system.

It must coordinate the full software-development lifecycle across:

- Requirements
- Architecture and design
- Implementation
- Testing
- Documentation
- Release readiness

The orchestration model must demonstrate non-linear, stateful execution with governance rather than simple linear task chaining.

It must include:

- An explicit dependency graph
- Entry gates
- Exit gates
- Sequential execution paths
- Parallel execution paths
- Synchronization between dependent execution paths
- Cross-stage context preservation
- Decision lineage
- Human approval checkpoints for high-impact actions
- Bounded retries
- Fallback controls
- Rollback controls
- Safe-stop controls

The orchestration layer must also:

- Embed policy guardrails for security
- Embed policy guardrails for compliance
- Embed policy guardrails for change control
- Provide audit-grade observability
- Provide traceability
- Track reliability metrics
- Dynamically re-plan when upstream outputs change
- Maintain governance during replanning
- Maintain controlled agent autonomy

Reliability metrics should include examples such as:

- Success rate
- Retry frequency
- Rollback frequency
- Mean Time to Recovery (MTTR)
- End-to-end latency

### 4.5 Engineering Output Generation

The system must produce reviewable, production-quality engineering outputs, including:

- Application code
- API definitions
- Schema definitions
- Unit tests
- Integration tests
- Supporting documentation

The generated output should demonstrate:

- Clean design
- Maintainability

### 4.6 Validation and Risk Control

The system must:

- Identify risks
- Identify trade-offs
- Identify failure scenarios
- Define validation controls
- Define safety guardrails

### 4.7 Controlled Autonomy

Agents should execute multi-step engineering work within defined autonomy boundaries.

Humans should retain responsibility for:

- Oversight
- Approvals
- Final quality control

### 4.8 Final Engineering Summary

The system must produce a final engineering summary containing:

- Plan
- Rationale
- Produced artifacts
- Risks
- Trade-offs
- Validation results
- Assumptions
- Limitations

---

## 5. Deliverables

The project should include the following deliverables:

### 5.1 Working Prototype

- Runnable end-to-end

### 5.2 Architecture Overview

The architecture overview should describe:

- Components
- Orchestration model
- Control flow
- Key decisions

### 5.3 Required Scenarios

Demonstrate three scenarios:

1. Greenfield
2. Brownfield
3. Ambiguous requirement

Each scenario should demonstrate:

- Task decomposition
- Orchestration
- Validation

### 5.4 Setup Instructions

Provide instructions required to configure and run the solution.

### 5.5 Testing, Limitations, and Trade-offs

Document:

- Testing approach
- Known limitations
- Engineering trade-offs

---

## 6. Quality Criteria

The solution should demonstrate:

- Effective agentic orchestration
- Strong architecture and system design
- Deep and appropriate task decomposition
- High-quality execution
- Realistic engineering outputs
- Rigorous validation
- Rigorous risk management
- Clear and defensible decisions
- Strong engineering judgment

The implementation should follow core engineering principles and be:

- Modular
- Testable
- Reliable
- Secure
- Scalable

It should also demonstrate safe change management.

---

## 7. Engineering Expectations

Treat the system as production-grade engineering work.

Demonstrate:

- Strong design fundamentals
- Lifecycle orchestration capability
- Ownership of generated outputs
- Defensible engineering reasoning

### Operating Principle

> Agents execute under defined autonomy boundaries; humans own oversight, approvals, and final quality.

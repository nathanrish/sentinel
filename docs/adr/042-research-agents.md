# ADR-042: Research agents can only write programs, within a budget

**Status:** Accepted, 27 December 2026

## Context
Language models can propose many forecasting models quickly. They also read text from outside, such as advisories and names
of vendors, and nobody can guarantee that a language model ignores an instruction hidden there.

## Decision
- **The safety does not depend on the language model.** An agent has no tools. Its answer is searched for one program, which
  goes to the [sandbox](039-lab-sandbox.md) and the [evaluator](040-experiments.md) like any other. A model that obeys a hidden instruction can at
  worst waste its own attempt. A test plays this worst case.
- **A person sets the protocol**, the data and the budget. The agent can change none of them.
- Text from outside stands between two random marks and is called data. This makes mistakes rarer, and nothing relies on it.
- The agent sees the names of the inputs, five training rows, and the result of its last candidate. It never sees a test
  outcome.
- **The budget counts tokens and tries.** A question is asked only if the budget covers the most that it can cost.
- **An agent states until when its training data reach.** If that is in the test period, the experiment is marked, since the
  model may have read about the outcomes.
- Language models are reached through one small interface. The first adapter speaks the protocol of Ollama, vLLM and
  llama.cpp, so that open-weight models run on one's own computer at no cost and without sending data away.

## Consequences
- With an address of a hosted service, training rows leave the computer. They are public data today. Before private data are
  used, this has to be decided again.
- Every attempt of an agent makes the next win on the same outcomes harder (ADR-040). Many weak ideas use up a test set.
- The last day of a model's training data is what its maker says.
- **No real language model has been tried yet**, only scripted ones and a simulated server.

## Alternatives
- An agent framework with tools for files, shell and web. Each tool is a way out for an instruction from outside.
- Asking a second model whether a text holds instructions. It can be fooled the same way.

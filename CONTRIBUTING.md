# Contributing

## The development loop

Work moves one slice at a time, and one story at a time inside a slice.

1. **Story.** Write or refine the story and its test cases in `docs/stories/`.
2. **Test.** Write the automated cases and see them fail for the expected reason.
3. **Build.** Write the least code that passes, inside the module boundaries.
4. **Verify.** Run `make check`. Exercise the change in the running app.
5. **Review.** Look for errors, unclear code and missing cases. Go back a step when you find one.
6. **Close.** Mark the story `Done`, update the documents, and merge.

A slice closes when its stories are done and the application runs from a clean start.

## Rules

- Keep source observations, analyst judgement and model output distinct.
- Never turn missing data into zero or "no".
- Record real provider responses for contract tests. Do not invent fields.
- Use only dependencies under an open-source licence, and explain each new one in the pull request.
- Record a decision that is costly to reverse as an ADR in `docs/adr/`.
- SENTINEL is defensive. Exploit code, unauthorised scanning and offensive tooling are not accepted.

Commits use the form `type(scope): summary`, for example `feat(ingestion): add the KEV adapter`.

By contributing you agree that your work is licensed under the Apache License 2.0.

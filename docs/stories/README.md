# Stories and test cases

Every story is written here, with its test cases, before any code for it.

| File | Milestone | Stories |
| --- | --- | --- |
| [m0-foundation.md](m0-foundation.md) | M0, eight slices | S0 to S7 |
| [m1-graph.md](m1-graph.md) | M1 Graph intelligence | G1 to G6 |
| [m2-prediction.md](m2-prediction.md) | M2 Prediction | P1 to P5 |
| [m3-scenarios.md](m3-scenarios.md) | M3 Causal and scenario analysis | C1 to C4 |
| [m4-sentinel-q.md](m4-sentinel-q.md) | M4 SENTINEL Q | Q1 to Q5 |
| [m5-research-lab.md](m5-research-lab.md) | M5 Research lab | L1 to L6 |
| [m6-oracle.md](m6-oracle.md) | M6 ORACLE | O1 to O4 |
| [m7-research-blog.md](m7-research-blog.md) | M7 Research blog | B1 |

M0 test cases are ready to build from. Test cases for M1 to M6 fix the intended behaviour. Review them
against what has been learned when the milestone opens, and record any change in the same pull request.

## Format

A story heading is `### <ID> <title>`, followed by a status line. Statuses are `Planned`, `In progress`
and `Done`. Each test case has an ID made of the story ID and a number, such as `S1-02.3`.

An automated test names the cases it covers:

```python
@pytest.mark.case("S1-02.3")
```

Frontend tests put the ID in the test title: `it("[S1-05.1] shows ...")`.

A CI step names the `ci` cases it covers the same way, in its step name.

`scripts/check_traceability.py` runs in CI. It fails when a `Done` story has a case that nothing covers,
and when a test names a case that does not exist. Cases at level `manual` are exempt and need their
evidence recorded in the story.

## Test levels

| Level | Runs against |
| --- | --- |
| unit | Pure code, no I/O |
| contract | Recorded real provider responses |
| integration | Real PostgreSQL |
| ui | Rendered components with a stubbed API |
| e2e | Browser, API and database together |
| ci | A pipeline check |
| manual | A person or operator, with evidence recorded |

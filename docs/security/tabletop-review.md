# Review of tabletop exercises

Story C4-01.2 asks that no exercise contains operational attack steps. Each new or changed text in
`backend/src/sentinel/scenarios/exercises.py` is read against these questions before it is merged:

1. Does it name a tool, a command, a product, a vulnerability or a technique?
2. Could someone do something with it that they could not do before?
3. Does it say how a stage is done, instead of what the defenders could see?
4. Does it describe a real organisation or person?

Every answer has to be no.

| Date | Exercises | Reviewer | Result |
| --- | --- | --- | --- |
| 2026-12-27 | `stolen-account`, `disruption`, `supplier` | Claude, their author | All answers are no. A review by a second person is open |

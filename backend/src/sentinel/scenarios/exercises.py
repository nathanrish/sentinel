"""Exercises to play through. Abstract and seen from the defenders' side; every number is made up.

A new exercise needs the review in docs/security/tabletop-review.md.
"""

from sentinel.scenarios.domain import Assumption
from sentinel.scenarios.tabletop import DayRange, Exercise, Stage, Timing

_MADE_UP = "Made up for this exercise. Replace it with your own experience."


def _timing(low: float, likely: float, high: float, assumption: str) -> Timing:
    return Timing(days=DayRange(low=low, likely=likely, high=high), assumption=assumption)


def _assumption(name: str, statement: str) -> Assumption:
    return Assumption(id=name, statement=statement, basis=_MADE_UP)


_RESPONSE = _assumption("response", "From noticing to ending the intrusion takes the team 1 to 10 days.")

_EXERCISES = (
    Exercise(
        id="stolen-account",
        title="A stolen account",
        situation="Somebody signs in with the account of an employee who is on holiday.",
        goal="Personal data leaves the organisation",
        assumptions=(
            _assumption("pace", "The intruder needs 2 to 15 days for each stage."),
            _assumption("sign-in-checks", "Unusual sign-ins are noticed after 3 to 60 days."),
            _assumption("data-checks", "Unusual access to data is noticed after 3 to 45 days."),
            _RESPONSE,
        ),
        stages=(
            Stage(
                id="access",
                name="Access to one account",
                signs="Sign-ins at unusual hours or from an unusual country.",
                questions=(
                    "Who sees unusual sign-ins, and how soon?",
                    "Who may lock an account at the weekend?",
                ),
                lasts=_timing(2, 6, 15, "pace"),
                noticed_after=_timing(3, 20, 60, "sign-in-checks"),
            ),
            Stage(
                id="spread",
                name="Access to more accounts",
                signs="One person's account uses systems that this person never used before.",
                questions=(
                    "Which accounts can reach personal data?",
                    "How would you find all accounts that are affected?",
                ),
                lasts=_timing(2, 6, 15, "pace"),
                noticed_after=_timing(3, 20, 60, "sign-in-checks"),
            ),
            Stage(
                id="collection",
                name="Collection of data",
                signs="Many records are read in a short time, or large amounts of data are moved.",
                questions=(
                    "What amount of data leaving would you notice?",
                    "Whom do you have to inform about a loss of personal data, and by when?",
                ),
                lasts=_timing(2, 6, 15, "pace"),
                noticed_after=_timing(3, 12, 45, "data-checks"),
            ),
        ),
        response=_timing(1, 3, 10, "response"),
    ),
    Exercise(
        id="disruption",
        title="Systems held to ransom",
        situation="An intruder prepares to make the organisation's systems unusable and to demand money.",
        goal="Central systems stand still",
        assumptions=(
            _assumption("pace", "The intruder needs 1 to 7 days for each stage."),
            _assumption("host-checks", "Unusual activity on computers is noticed after 1 to 30 days."),
            _assumption("backup-checks", "Tampering with backups is noticed after 1 to 20 days."),
            _RESPONSE,
        ),
        stages=(
            Stage(
                id="entry",
                name="A first computer",
                signs="Security software warns about one computer, or stops reporting from it.",
                questions=(
                    "Who reads such warnings outside office hours?",
                    "Can you take one computer off the network without its user?",
                ),
                lasts=_timing(1, 3, 7, "pace"),
                noticed_after=_timing(1, 8, 30, "host-checks"),
            ),
            Stage(
                id="control",
                name="Control of central systems",
                signs="New administrator accounts, or changes to central settings that nobody planned.",
                questions=(
                    "Who is told when an administrator account is created?",
                    "Which systems would you switch off first, and who decides that?",
                ),
                lasts=_timing(1, 3, 7, "pace"),
                noticed_after=_timing(1, 8, 30, "host-checks"),
            ),
            Stage(
                id="backups",
                name="Backups out of reach",
                signs="Backups fail, disappear or are changed.",
                questions=(
                    "Is there a copy that no administrator account can delete?",
                    "When did you last restore a central system, and how long did it take?",
                ),
                lasts=_timing(1, 3, 7, "pace"),
                noticed_after=_timing(1, 4, 20, "backup-checks"),
            ),
        ),
        response=_timing(1, 3, 10, "response"),
    ),
    Exercise(
        id="supplier",
        title="A supplier is compromised",
        situation="A supplier with access to your network was broken into and does not know it yet.",
        goal="The production process is changed unnoticed",
        assumptions=(
            _assumption("pace", "The intruder needs 5 to 30 days for each stage."),
            _assumption("supplier-warns", "The supplier notices and warns you after 10 to 120 days."),
            _assumption("own-checks", "Your own checks notice unusual activity after 5 to 60 days."),
            _RESPONSE,
        ),
        stages=(
            Stage(
                id="supplier-side",
                name="Intrusion at the supplier",
                signs="Nothing on your side. Only the supplier could see it.",
                questions=(
                    "Which suppliers can reach your network, and who keeps that list?",
                    "Do your contracts say how soon a supplier must warn you?",
                ),
                lasts=_timing(5, 14, 30, "pace"),
                noticed_after=_timing(10, 45, 120, "supplier-warns"),
            ),
            Stage(
                id="remote-access",
                name="Use of the supplier's access",
                signs="The supplier's access is used without a maintenance appointment.",
                questions=(
                    "Is the supplier's access open all the time?",
                    "Could you work for a week without this supplier?",
                ),
                lasts=_timing(5, 14, 30, "pace"),
                noticed_after=_timing(5, 20, 60, "own-checks"),
            ),
            Stage(
                id="process",
                name="Reach into production",
                signs="Settings of machines differ from the approved ones.",
                questions=(
                    "How would you notice a changed setting?",
                    "Who can stop production, and at what point would they?",
                ),
                lasts=_timing(5, 14, 30, "pace"),
                noticed_after=_timing(5, 20, 60, "own-checks"),
            ),
        ),
        response=_timing(1, 3, 10, "response"),
    ),
)

EXERCISES = {exercise.id: exercise for exercise in _EXERCISES}

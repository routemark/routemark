"""The one way Routemark declines to do what it was asked."""

from __future__ import annotations

import re

# "Run the same command again", in a stop's words, is the command itself, filled in (the founder's rule
# for printed lines, 2026-10-01). Only the one place a stop is put into words (`cli._as_said`) knows the
# command that met it: `main` gives it the command line as typed, and `delegate` or `wait` judging a
# run gives it `routemark judge --run ID`, never the `delegate` command. A module leaves this place
# for it. Unfilled, it reads as its own plain words: the two NULs either side print as nothing.
_THE_SAME_COMMAND = re.compile("\x00the same command again(?: without `(--[a-z][a-z-]*)`)?\x00")


def the_same_command(without: str | None = None) -> str:
    """The place in a stop's words for the command that met it, less the flag `without` when given."""
    return "\x00the same command again" + (f" without `{without}`" if without else "") + "\x00"


def filled_in(words: str, again=None) -> str:
    """`words` with each place for the same command filled by `again(without)`; with none, its plain words."""
    if again is None:
        return _THE_SAME_COMMAND.sub(lambda found: found.group(0).strip("\x00"), words)
    return _THE_SAME_COMMAND.sub(lambda found: again(found.group(1)), words)


class Refusal(Exception):
    """A hard stop. Each one traces to a requirement and says what to do next.

    Charter principle 7: a refusal is for a failure that would be silent or
    irreversible. Anything loud and retryable is advice, not this. The census
    in tests/charter counts every place one is raised.
    """

    def __init__(self, requirement: str, message: str, next_action: str):
        super().__init__(message)
        self.requirement = requirement
        self.message = message
        self.next_action = next_action


class Problem(Exception):
    """Something loud and retryable: a bad argument, a file that does not parse.

    Not a hard stop. The user fixes it and runs the command again.
    """

    def __init__(self, message: str, next_action: str):
        super().__init__(message)
        self.message = message
        self.next_action = next_action


class Held(Problem):
    """A run held at its budget (DELEG-11): loud, never a hard stop, and not over at Routemark's word.

    The harness was stopped at the first step past the budget the Controller gave it, and the run is
    kept whole: judgeable as it stands, carried on with a higher budget, or stopped with a reason.
    The command that ran it returns with the facts and exit 3 (`waiting.EXIT_STILL_RUNNING`'s
    number: not 0, the run did not finish; not 1, it did not fail), its words through the one
    remover every stop goes through (`cli._as_said`). `account` is the run's record, for `--json`.
    A Problem and not a Refusal: nothing is refused, and the pinned count stands.
    """

    def __init__(self, message: str, next_action: str, account: dict | None = None):
        super().__init__(message, next_action)
        self.account = account

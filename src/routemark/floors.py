"""The floors an organisation pins (TEAM-5): what a floor means, and the one place a floor stops anything.

A floor is a rule an admin of the organisation pins, for the whole organisation or for one project by name,
that a member's own project file cannot lower. It reaches the machine in the briefing's `floors` section
(`organisations.floors_in`, read to its shape there), live within the bound or from the copy kept here; a
machine with neither has no floor (the founder's 1c of 2026-10-17: "No command waits on the network, and a
send that fails stops nothing"). The founder's decisions, in his words: 6.1 (ROU-136) "A, both forms; the
census to 14 by his edit."; 6.2 (ROU-137) "A".

Two floors, and this module is the only one that knows what either means:

* the waiver floor, met at the merge: `allow` "nobody" refuses every waiver, "named" refuses a name not on
  its list. Refused, the merge stops from ONE place, `stop`, with the requirement id TEAM-5 ("one site ...
  so the census moves once");
* the sandboxed floor, met at `delegate`: an open project's run is launched sandboxed and one line says why.
  It raises and says; it never stops anything;
* the image floor (ROU-200; the founder's 0 A of 2026-10-29: "a team floor pins it the way the sandboxed floor
  pins `sandboxed`"), met at `delegate`: an open or sandboxed project's run is launched in a container from an
  image, the lead's own where the floor names one (by name and digest), and one line says why. It raises and
  says; a machine without the runtime or the image meets SAFE-3's stop, whose words then say who set it.

Every string off a floor is said through `organisations._said`, the remover with it, on top of the shape it
was read to.
"""

from __future__ import annotations

from . import organisations
from .errors import Refusal

WAIVER, SANDBOXED, IMAGE = "waiver", "sandboxed", "image"
NOBODY, NAMED = "nobody", "named"


def in_scope(floors, project_name) -> list:
    """The floors that apply to the project named `project_name`: the organisation's, and that project's."""
    return [floor for floor in floors if organisations._in_scope(floor["scope"], project_name)]


def _the_same_name(given: str, listed: str) -> bool:
    """A name matches trimmed and without regard to case."""
    return given.strip().casefold() == listed.strip().casefold()


def _refuses(floor, by: str) -> bool:
    return floor["floor"] == WAIVER and (
        floor["allow"] == NOBODY or not any(_the_same_name(by, listed) for listed in floor["names"]))


def waiver_allowed(floors, project_name, by):
    """None when every waiver floor in scope allows a waiver by `by`; else the first in scope that refuses it."""
    return next((floor for floor in in_scope(floors, project_name) if _refuses(floor, by)), None)


def permitting(floors, project_name) -> list:
    """The waiver floors in scope that name who may waive: the ones a waiver they allowed went under."""
    return [floor for floor in in_scope(floors, project_name) if floor["floor"] == WAIVER and floor["allow"] == NAMED]


def sandboxed_required(floors, project_name):
    """The first sandboxed floor in scope, or None."""
    return next((floor for floor in in_scope(floors, project_name) if floor["floor"] == SANDBOXED), None)


def image_required(floors, project_name):
    """The first image floor in scope, or None (ROU-200)."""
    return next((floor for floor in in_scope(floors, project_name) if floor["floor"] == IMAGE), None)


def _set(floor) -> str:
    """`set by Sam, 17 October`."""
    return f"set by {organisations._said(floor['set_by'], 80)}, {organisations.day_said(floor['set_at'])}"


def _names(floor) -> str:
    """`Sam`, `Sam or Lee`, `Sam, Lee or Kim`."""
    said = [organisations._said(name, 80) for name in floor["names"]]
    if not said:
        return "the people it names, and it names none"
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " or " + said[-1]


def stop(org, floor, read_how: str, waiver_command: str | None = None) -> Refusal:
    """THE refusal of a waiver a floor does not allow (TEAM-5): nothing was merged, and nothing recorded.

    `read_how` is the way through, as the merge words it for this run: a verdict, its command filled in
    with named blanks. `waiver_command` is the waiver's own command, its name and reason left blank, said
    under a floor that names who may waive. Built here and nowhere else; the merge raises what this hands back.
    """
    name = organisations._named(org)
    if floor["allow"] == NOBODY:
        what = f"{name} does not allow a review to be waived on this project ({_set(floor)})."
    else:
        what = (f"{name} allows a review on this project to be waived only by {_names(floor)} ({_set(floor)}). "
                "The name given was not one of them.")
    how = f"Ask for a verdict instead: {read_how}"
    if floor["allow"] == NAMED and floor["names"] and waiver_command is not None:
        how += (f" Or the review is waived in person by {_names(floor)}: `{waiver_command}`, where $YOUR_NAME "
                "stands for the name of the person waiving it and $WHY for their reason, each in place of its "
                "variable.")
    return Refusal("TEAM-5", f"{what} Nothing was merged.", how)


def floor_said(org, floor) -> str:
    """The sentence a merge that went under a floor's permission carries on its record."""
    return (f"{organisations._named(org)} allows a waiver only by {_names(floor)} ({_set(floor)}); the name "
            "given was on the list.")


def raised_said(org, floor) -> str:
    """`delegate`'s one line when a sandboxed floor raises an open project's run (TEAM-5's last sentence)."""
    return (f"{organisations._named(org)} requires a sandboxed delegate on this project ({_set(floor)}); this "
            "project's file says open, so the delegate runs sandboxed. Its network is open, as on every sandboxed "
            "project.")


def raised_where_there_is_no_sandbox(org, floor) -> str:
    """The one sentence SAFE-3's words gain when the run it refuses was raised by a floor."""
    return (f"{organisations._named(org)} requires a sandboxed delegate on this project ({_set(floor)}), so "
            "this run is sandboxed though the project's file says open, and changing that file does not change "
            "this.")


def _the_leads_image(floor) -> str | None:
    """The image an image floor names, by name and digest, said through the remover; None for the recipe path."""
    named = floor.get("image")
    return organisations._said(named, 300) if isinstance(named, str) else None


def raised_to_image_said(org, floor, containment: str) -> str:
    """`delegate`'s one line when an image floor raises a run to the image containment (ROU-200, TEAM-5)."""
    led = _the_leads_image(floor)
    return (f"{organisations._named(org)} requires the delegate to run in a container from an image on this project "
            f"({_set(floor)})" + (f", the image {led}" if led else "") + f"; this project's file says {containment}, "
            "so the delegate runs in the image.")


def raised_to_image_where_it_cannot_run(org, floor) -> str:
    """The one sentence SAFE-3's words gain when the run they refuse was raised to the image by a floor."""
    return (f"{organisations._named(org)} requires the delegate to run in a container from an image on this project "
            f"({_set(floor)}), so this run is an image run whatever the project's file says, and changing that file "
            "does not change this.")

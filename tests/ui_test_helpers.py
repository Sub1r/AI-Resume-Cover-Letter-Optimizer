"""
Test helpers shared by the AppTest suites.

These are the two lookups every suite that drives the real app.py
through Streamlit's AppTest needs: find a button by its label, and read
what the page drew as markdown.  They lived as private copies in each
suite, which meant a change to the label matching had to be made in
several places and the routing assertions could quietly keep passing
against one stale copy.

The modules named here are not imported.  ``AppTest`` is duck-typed on
purpose - it is an element list with a ``.button`` and a ``.markdown``,
and a helper that only needs those two attributes works against the
real object, against a fixture, and against any stand-in a suite builds
for itself.

Not collected by pytest as a test module: the filename does not match
``test_*``.
"""


def button(app, label):
    """
    The button on *app* whose label is exactly *label*.

    Raises rather than returning ``None`` so a test that presses a
    button cannot pass by pressing nothing, and so the failure names
    what was actually on the page - which on a mis-routed run is usually
    the fastest way to see which screen you landed on.
    """
    for widget in app.button:
        if widget.label == label:
            return widget

    raise AssertionError(
        f"no button {label!r}; page has {[b.label for b in app.button]}"
    )


def shown(app) -> str:
    """Every markdown block the page drew, joined."""
    return "\n".join(m.value for m in app.markdown)

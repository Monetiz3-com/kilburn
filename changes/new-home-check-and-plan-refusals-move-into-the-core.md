Four functions that return a verdict or a refusal moved from the freshstart package into the core, as the rule for what
the core is asks. The check that a new home is exactly the copy its plan describes is now in `sfk/setupstops.py`; the
refusal of an acceptance line nobody could see happen and of a risky path with no risk mark are in `sfk/plan.py`, and
the check that a "missing" note says something is in `sfk/trace.py`. The words and tables they use stay in the
package, classed in the table of what the core takes from it. Nothing a project runs changes.

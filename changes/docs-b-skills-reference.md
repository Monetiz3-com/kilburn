### Added
- `docs/SKILLS.md`: for each flow skill, the step it serves, the side and roles that read it, what it must produce and
  what it must never do, in the skill's own words.
- `tests/test_skills_doc.py`: every skill file is listed and every listed skill exists; the step, roles and sides are
  held to `test_flow_skills.SKILLS`, `agents.ROLE_SKILLS` and `common.ROLES`; the description, "Done when" and "Never"
  lines are held word for word to the skill files.

What decides in the inbox now sits in the core, in `scripts/sfk/inboxrules.py` and `plan.py`: whether a proposal may be acted
on, whether what an item was closed with is still true, whether two open items disagree, whether a plan change is still
open and whether an item's plan change has landed, and the edit a yes makes to the plan. The inbox's own files keep the
items, say things to the owner and do what the core decides. The owner's yes is read and checked by the approvals only.

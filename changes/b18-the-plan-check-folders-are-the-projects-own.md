The plan check's temporary checkout now lives in the project's own work folder, and the sweep of ones a stopped pass
left behind looks only there. It never lists or removes another project's or another user's folders in the shared
temporary folder, skips a folder that is gone by the time it looks (another pass of the same project finished), and
never removes one a live pass still holds. Before, a pass's plan check could stop with an error whenever another pass
on the same computer finished.

The guard follows `pushd` (and `popd`, taken as the home folder) as it follows `cd`, so `pushd ~ && tar cf - .claude` is judged
from the home folder like `cd ~ && tar cf - .claude`.

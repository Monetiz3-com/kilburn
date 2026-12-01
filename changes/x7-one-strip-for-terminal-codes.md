The grade and the recorder of the profile fixtures read a runner's report through one function that strips terminal
control codes (colour, cursor and title codes). Real vitest colours its report in the environment the grade gives a
runner, so before this an honest vitest build was refused as "did not run to a verdict". The recorder now runs the tests
in that environment, and vitest's fixtures include a pass and a failure kept with the codes the tool wrote.

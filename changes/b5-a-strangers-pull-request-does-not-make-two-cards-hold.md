# A stranger's pull request does not make two cards hold on each other

On a project being adopted, a pull request on `task/<n>` that the factory never recorded opening is a person's, not the
card's. A test now ticks two cards through the runner with such a pull request on the higher card: the lower card is not
made to wait, and the higher one still waits on the lower. Putting the plain branch lookup back in place of the card's
own pull request in `overlaps` fails it.

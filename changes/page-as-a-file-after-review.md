### Changed
- The offer reads a card's own state as well as the decision, so a card that stays parked or waiting stays on the page;
  the choices offered are the ones `release` accepts (retry and drop after a wait, no more once used, no simpler once cut);
  the page and the published `page.json` carry only cleaned text; the card state is read by `runner_login` (or whoever
  runs the page when it is empty); each waiting card shows its reason and attempts against the real limit, and the page
  says when the runner last ran and when the machine last tested main.

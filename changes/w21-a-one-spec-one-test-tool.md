A spec whose new acceptance tests belong to gates that use different test tools is refused at the judging step, in the
plan check's words ("cut the task by gate"): its one judging command runs one runner, so the tests of two tools are two
tasks. Tests under two gates that use the same tool are still fine.

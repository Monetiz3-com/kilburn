Each canary profile's isolation text now says that the canary is not a boundary inside one process: a product that prints
a report line saying the canary failed and exits 0 can forge it. It holds against a build that changes how the tests
run, not against code that runs inside the test process.

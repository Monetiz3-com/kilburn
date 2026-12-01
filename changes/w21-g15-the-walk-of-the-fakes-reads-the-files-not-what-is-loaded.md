The test that every read of every kind of in-memory GitHub answers something frozen no longer depends on which test
files were loaded before it. It names the two kinds the suite builds on, and finds the kinds a test file defines by
reading the files, so a file that defines a non-complying kind fails it whatever was imported first.

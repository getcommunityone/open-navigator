---
title: Tests that run SQL on Postgres
description: How tests marked db start a throwaway Postgres with a small synthetic seed, when to use them, and how to add rows for a new database bug.
---

# Tests that run SQL on Postgres (#1662)

Most API tests give a route a fake connection and compare the SQL text and its parameters. That proves what the
route sends. It cannot prove what Postgres returns, so a fix that depends on how values are stored was never run
before merge. Tests marked `db` close that gap: they run the routes' real SQL on a real Postgres.

## Run them

```bash
python -m pytest -q tests/db          # only the db tests
python -m pytest -q -m "not db"       # everything else
```

The `seeded_db` fixture (`tests/db/conftest.py`) does the work, once per test run:

1. It starts a private Postgres cluster in a temp folder, listening on a Unix socket only.
2. It loads `tests/db/seed.sql`.
3. It gives the tests a DSN for `asyncpg.connect`.
4. It stops the server and deletes the folder.

It needs the Postgres server programs (`initdb`, `pg_ctl`), on `PATH` or in Debian's `/usr/lib/postgresql/<version>/bin`.
On Ubuntu: `sudo apt-get install postgresql`. No service has to be running, and none is touched.

| Situation | What happens |
|---|---|
| Postgres is installed | the `db` tests run |
| Postgres is not installed | they skip, with the reason |
| `REQUIRE_DB_TESTS=1` and Postgres is not installed | they fail (CI sets this, so CI cannot pass by skipping) |

The fixture never reads `DATABASE_URL` or `TEST_DATABASE_URL`. It connects only to the cluster it created, so a `db`
test cannot read or change a real database.

## Tests that reach the network

The default run (`python -m pytest`) never opens a connection to a website. A test that has to fetch a live page is
marked `@pytest.mark.live` and runs only with `RUN_LIVE_TESTS=1` (root `conftest.py`). A test of URL or HTML logic
stubs every fetch; `tests/test_jurisdiction_pilot_county_no_mayor.py` adds a `no_network` fixture that fails the test on
any outbound connection, which is how #2174 found a county test still fetching the county's site through two unstubbed
helpers. Copy that fixture into any test module whose code would otherwise go to the network.

## The seed

`tests/db/seed.sql` is small and **synthetic**. Place names are real, so the awkward forms are realistic; every video,
meeting, company and count is invented. Each table has only the columns the tested queries read.

It stores one city three ways ("Tuscaloosa", "City of Tuscaloosa", "Tuscaloosa city"), beside "Tuscaloosa County" and
"Tuscaloosa City School District". `tests/db/test_city_scope_db.py` runs the city-scope SQL of the topic and
data-center routes against it (#946, #1171) and checks that the three city forms count and the other two do not.

## Adding a test for a database bug

1. Add to `seed.sql` the rows that show the bug: the stored form the query gets wrong. Add a table with only the
   columns the query reads if it is not there yet.
2. Write a test marked `db` that runs the route's own SQL (import the constant or the query builder; do not copy the
   SQL into the test) and asserts the right rows. See it fail.
3. Fix the query. See it pass.

## Which check proves a fix

| The fix depends on | Proven by |
|---|---|
| logic in Python, or which SQL and parameters are sent | the offline tests |
| how Postgres evaluates the SQL on stored values | a `db` test with seed rows that show the case |
| the real data's shape or size (how many names have a form, how long a query takes) | a read-only query on a real copy, run by the owner or with the owner's say, with the query and its result in the PR |

A PR whose fix was checked only as SQL text, when it depends on stored values, says so: "not run on Postgres".

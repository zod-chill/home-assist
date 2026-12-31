# db — Postgres bootstrap

The database service itself is the stock `postgres:16-alpine` image,
configured entirely from `docker-compose.yml` (database `home_assist`,
user `home_assist`, password `home_assist`, data in the named volume
`home-assist-frontend_db_data`). This directory holds the two host-side
helpers that operate on it:

- `migrate.sh` — applies the Alembic migrations from `backend/alembic`
  against a running Postgres. Inside Docker the backend container runs
  the same command on startup; on the host run it after `make db-up`:

  ```sh
  ./db/migrate.sh            # upgrade to head
  ./db/migrate.sh downgrade  # any extra alembic argument is passed through
  ```

  It reads `DATABASE_URL` if set, otherwise defaults to
  `postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist`.

- `init/` — optional SQL executed by the Postgres entrypoint on first
  boot of an empty data directory (files in `init/*.sql` run in
  alphabetical order). Currently empty: the schema is owned by Alembic,
  not by init SQL, so a fresh volume comes up empty and gets migrated by
  the backend container.

The test suite does not use this directory at all — the pytest fixtures
create and drop a dedicated `test_home_assist` database.

# data

Place the Chinook SQLite file here as `chinook.sqlite`.

Download from: https://github.com/lerocha/chinook-database/releases

Take `Chinook_Sqlite.sqlite` from the latest release and rename it to `chinook.sqlite`,
or change `DB_PATH` in `.env` to point at whatever filename you keep.

The agent opens this file in read-only mode at startup.

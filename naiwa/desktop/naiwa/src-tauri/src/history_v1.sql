CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    custom_title INTEGER NOT NULL DEFAULT 0 CHECK (custom_title IN (0, 1)),
    mode TEXT NOT NULL CHECK (mode IN ('quiz', 'global_assistant')),
    model TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (unixepoch()),
    updated_at INTEGER NOT NULL DEFAULT (unixepoch()),
    revision INTEGER NOT NULL DEFAULT 0
) STRICT;
CREATE INDEX conversations_recent ON conversations (updated_at DESC, id DESC);
CREATE TABLE messages (
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    message_id INTEGER NOT NULL CHECK (message_id > 0),
    author TEXT NOT NULL CHECK (author IN ('user', 'assistant')),
    body TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'cancelled', 'failed', 'interrupted')),
    PRIMARY KEY (conversation_id, position),
    UNIQUE (conversation_id, message_id)
) STRICT, WITHOUT ROWID;
CREATE TABLE workspace (
    row_id INTEGER PRIMARY KEY CHECK (row_id = 1),
    enabled INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0, 1)),
    restore_last INTEGER NOT NULL DEFAULT 1 CHECK (restore_last IN (0, 1)),
    active INTEGER REFERENCES conversations(id) ON DELETE SET NULL
) STRICT;
INSERT INTO workspace (row_id) VALUES (1);

use crate::error::Error;
use rusqlite::{params, Connection, ErrorCode, OptionalExtension, TransactionBehavior};
use serde::{Deserialize, Serialize};
use std::{path::Path, sync::Mutex, time::Duration};
use tauri::{AppHandle, Manager};

const SCHEMA: i64 = 1;
const MAX_MESSAGES: usize = 1000;
const MAX_SESSION_BYTES: usize = 16 * 1024 * 1024;
const MAX_MESSAGE_BYTES: usize = 512 * 1024;

#[derive(Default)]
pub struct History(Mutex<Option<Store>>);

struct Store {
    disk: Connection,
    volatile: Connection,
    enabled: bool,
    restore_last: bool,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Action {
    Open {},
    List {
        query: String,
    },
    Create {
        mode: String,
        model: String,
    },
    OpenSession {
        id: u32,
    },
    Put {
        id: u32,
        revision: u32,
        messages: Vec<Message>,
    },
    Rename {
        id: u32,
        title: String,
    },
    Delete {
        id: u32,
    },
    Clear {},
    ClearSaved {},
    Preferences {
        enabled: bool,
        restore_last: bool,
    },
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Message {
    pub id: u32,
    pub author: String,
    pub body: String,
    pub status: String,
}

#[derive(Debug, Serialize)]
pub struct Summary {
    id: u32,
    title: String,
    mode: String,
    model: String,
    created_at: i64,
    updated_at: i64,
    revision: u32,
}

#[derive(Debug, Serialize)]
pub struct Session {
    #[serde(flatten)]
    summary: Summary,
    messages: Vec<Message>,
}

#[derive(Debug, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Reply {
    Workspace {
        enabled: bool,
        restore_last: bool,
        sessions: Vec<Summary>,
        active: Option<Session>,
    },
    List {
        sessions: Vec<Summary>,
    },
    Session {
        value: Session,
    },
}

fn db_error(error: rusqlite::Error) -> Error {
    match error {
        rusqlite::Error::SqliteFailure(code, _) => match code.code {
            ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked => Error::HistoryBusy,
            ErrorCode::DiskFull => Error::HistoryFull,
            ErrorCode::DatabaseCorrupt | ErrorCode::NotADatabase => Error::HistoryCorrupt,
            _ => Error::HistoryStorage,
        },
        _ => Error::HistoryStorage,
    }
}

fn initialize(db: &mut Connection) -> Result<(), Error> {
    db.busy_timeout(Duration::from_millis(750))
        .map_err(db_error)?;
    let version: i64 = db
        .pragma_query_value(None, "user_version", |r| r.get(0))
        .map_err(db_error)?;
    if version != 0 && version != SCHEMA {
        return Err(Error::HistoryVersion);
    }
    db.execute_batch("PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON; PRAGMA trusted_schema=OFF;")
        .map_err(db_error)?;
    if version == 0 {
        let tx = db
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(db_error)?;
        let empty: bool = tx
            .query_row("SELECT NOT EXISTS (SELECT 1 FROM sqlite_schema)", [], |r| {
                r.get(0)
            })
            .map_err(db_error)?;
        if !empty {
            return Err(Error::HistoryVersion);
        }
        tx.execute_batch(include_str!("history_v1.sql"))
            .map_err(db_error)?;
        tx.pragma_update(None, "user_version", SCHEMA)
            .map_err(db_error)?;
        tx.commit().map_err(db_error)?;
    }
    Ok(())
}

impl Store {
    fn open(path: &Path) -> Result<Self, Error> {
        let mut disk = Connection::open(path).map_err(db_error)?;
        let mut volatile = Connection::open_in_memory().map_err(db_error)?;
        initialize(&mut disk)?;
        initialize(&mut volatile)?;
        let (enabled, restore_last) = disk
            .query_row(
                "SELECT enabled, restore_last FROM workspace WHERE row_id=1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .map_err(db_error)?;
        disk.execute(
            "UPDATE messages SET status='interrupted' WHERE status='pending'",
            [],
        )
        .map_err(db_error)?;
        Ok(Self {
            disk,
            volatile,
            enabled,
            restore_last,
        })
    }

    fn db(&mut self) -> &mut Connection {
        if self.enabled {
            &mut self.disk
        } else {
            &mut self.volatile
        }
    }

    fn workspace(&mut self) -> Result<Reply, Error> {
        let enabled = self.enabled;
        let restore_last = self.restore_last;
        let db = self.db();
        let current: Option<u32> = db
            .query_row("SELECT active FROM workspace WHERE row_id=1", [], |row| {
                row.get(0)
            })
            .map_err(db_error)?;
        let active = current.map(|id| session(db, id)).transpose()?;
        Ok(Reply::Workspace {
            enabled,
            restore_last,
            sessions: list(db, "")?,
            active,
        })
    }

    fn preferences(&mut self, enabled: bool, restore_last: bool) -> Result<(), Error> {
        // Stage the new volatile database before changing the durable consent.
        let volatile = if self.enabled && !enabled {
            let mut db = Connection::open_in_memory().map_err(db_error)?;
            initialize(&mut db)?;
            Some(db)
        } else {
            None
        };
        let tx = self
            .disk
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(db_error)?;
        tx.execute(
            "UPDATE workspace SET enabled=?1, restore_last=?2 WHERE row_id=1",
            params![enabled, restore_last],
        )
        .map_err(db_error)?;
        tx.commit().map_err(db_error)?;
        if let Some(volatile) = volatile {
            self.volatile = volatile;
        }
        self.enabled = enabled;
        self.restore_last = restore_last;
        Ok(())
    }

    fn apply(&mut self, action: Action) -> Result<Reply, Error> {
        match action {
            Action::Open {} => self.workspace(),
            Action::Preferences {
                enabled,
                restore_last,
            } => {
                self.preferences(enabled, restore_last)?;
                self.workspace()
            }
            Action::List { query } => {
                if query.len() > 512 {
                    return Err(Error::BadInput);
                }
                Ok(Reply::List {
                    sessions: list(self.db(), query.trim())?,
                })
            }
            Action::Create { mode, model } => {
                if !matches!(mode.as_str(), "quiz" | "global_assistant") || model.len() > 256 {
                    return Err(Error::BadInput);
                }
                let db = self.db();
                let tx = db.transaction().map_err(db_error)?;
                let total: i64 = tx
                    .query_row("SELECT count(*) FROM conversations", [], |r| r.get(0))
                    .map_err(db_error)?;
                if total >= 2000 {
                    return Err(Error::HistoryFull);
                }
                tx.execute(
                    "INSERT INTO conversations (title, mode, model) VALUES ('新对话', ?1, ?2)",
                    params![mode, model],
                )
                .map_err(db_error)?;
                let id =
                    u32::try_from(tx.last_insert_rowid()).map_err(|_| Error::HistoryStorage)?;
                tx.execute("UPDATE workspace SET active=?1 WHERE row_id=1", [id])
                    .map_err(db_error)?;
                tx.commit().map_err(db_error)?;
                self.workspace()
            }
            Action::OpenSession { id } => {
                let db = self.db();
                let value = session(db, id)?;
                db.execute("UPDATE workspace SET active=?1 WHERE row_id=1", [id])
                    .map_err(db_error)?;
                Ok(Reply::Session { value })
            }
            Action::Put {
                id,
                revision,
                messages,
            } => {
                put(self.db(), id, revision, &messages)?;
                Ok(Reply::Session {
                    value: session(self.db(), id)?,
                })
            }
            Action::Rename { id, title } => {
                let title = title.trim();
                if title.is_empty()
                    || title.chars().count() > 64
                    || title.chars().any(char::is_control)
                {
                    return Err(Error::BadInput);
                }
                let changed = self
                    .db()
                    .execute(
                        "UPDATE conversations SET title=?1, custom_title=1 WHERE id=?2",
                        params![title, id],
                    )
                    .map_err(db_error)?;
                if changed == 0 {
                    return Err(Error::HistoryMissing);
                }
                self.workspace()
            }
            Action::Delete { id } => {
                let changed = self
                    .db()
                    .execute("DELETE FROM conversations WHERE id=?1", [id])
                    .map_err(db_error)?;
                if changed == 0 {
                    return Err(Error::HistoryMissing);
                }
                self.workspace()
            }
            Action::Clear {} => {
                self.db()
                    .execute("DELETE FROM conversations", [])
                    .map_err(db_error)?;
                self.workspace()
            }
            Action::ClearSaved {} => {
                self.disk
                    .execute("DELETE FROM conversations", [])
                    .map_err(db_error)?;
                self.workspace()
            }
        }
    }
}

fn summary(row: &rusqlite::Row<'_>) -> rusqlite::Result<Summary> {
    Ok(Summary {
        id: row.get(0)?,
        title: row.get(1)?,
        mode: row.get(2)?,
        model: row.get(3)?,
        created_at: row.get(4)?,
        updated_at: row.get(5)?,
        revision: row.get(6)?,
    })
}

fn list(db: &Connection, query: &str) -> Result<Vec<Summary>, Error> {
    let mut stmt = db.prepare(
        "SELECT id,title,mode,model,created_at,updated_at,revision FROM conversations AS c
         WHERE ?1='' OR instr(lower(c.title),lower(?1))>0 OR EXISTS (
            SELECT 1 FROM messages AS m WHERE m.conversation_id=c.id AND instr(lower(m.body),lower(?1))>0)
         ORDER BY updated_at DESC, id DESC",
    ).map_err(db_error)?;
    let rows = stmt.query_map([query], summary).map_err(db_error)?;
    rows.collect::<rusqlite::Result<Vec<_>>>().map_err(db_error)
}

fn session(db: &Connection, id: u32) -> Result<Session, Error> {
    let summary = db.query_row(
        "SELECT id,title,mode,model,created_at,updated_at,revision FROM conversations WHERE id=?1", [id], summary,
    ).optional().map_err(db_error)?.ok_or(Error::HistoryMissing)?;
    let mut stmt = db.prepare(
        "SELECT message_id,author,body,status FROM messages WHERE conversation_id=?1 ORDER BY position",
    ).map_err(db_error)?;
    let rows = stmt
        .query_map([id], |r| {
            Ok(Message {
                id: r.get(0)?,
                author: r.get(1)?,
                body: r.get(2)?,
                status: r.get(3)?,
            })
        })
        .map_err(db_error)?;
    let messages = rows
        .collect::<rusqlite::Result<Vec<_>>>()
        .map_err(db_error)?;
    Ok(Session { summary, messages })
}

fn put(db: &mut Connection, id: u32, revision: u32, messages: &[Message]) -> Result<(), Error> {
    let mut ids = std::collections::HashSet::new();
    if messages.len() > MAX_MESSAGES
        || messages
            .iter()
            .map(|message| message.body.len())
            .sum::<usize>()
            > MAX_SESSION_BYTES
        || !messages.iter().enumerate().all(|(position, msg)| {
            msg.id != 0
                && ids.insert(msg.id)
                && msg.body.len() <= MAX_MESSAGE_BYTES
                && match msg.author.as_str() {
                    "user" => {
                        msg.status == "completed"
                            && !msg.body.trim().is_empty()
                            && msg.body.len() <= 2000
                    }
                    "assistant" => match msg.status.as_str() {
                        "pending" => position + 1 == messages.len(),
                        "completed" => !msg.body.trim().is_empty(),
                        "cancelled" | "failed" | "interrupted" => true,
                        _ => false,
                    },
                    _ => false,
                }
        })
    {
        return Err(Error::BadInput);
    }
    let title = messages.iter().find(|m| m.author == "user").map_or_else(
        || "新对话".to_owned(),
        |m| {
            m.body
                .lines()
                .next()
                .unwrap_or("")
                .chars()
                .filter(|c| !c.is_control())
                .take(32)
                .collect()
        },
    );
    let tx = db
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(db_error)?;
    let changed = tx
        .execute(
            "UPDATE conversations SET revision=revision+1, updated_at=unixepoch(),
         title=CASE custom_title WHEN 0 THEN ?1 ELSE title END WHERE id=?2 AND revision=?3",
            params![title, id, revision],
        )
        .map_err(db_error)?;
    if changed != 1 {
        return Err(Error::HistoryConflict);
    }
    tx.execute("DELETE FROM messages WHERE conversation_id=?1", [id])
        .map_err(db_error)?;
    {
        let mut write = tx.prepare(
            "INSERT INTO messages (conversation_id,position,message_id,author,body,status) VALUES(?1,?2,?3,?4,?5,?6)",
        ).map_err(db_error)?;
        for (position, msg) in messages.iter().enumerate() {
            write
                .execute(params![
                    id,
                    position as u32,
                    msg.id,
                    msg.author,
                    msg.body,
                    msg.status
                ])
                .map_err(db_error)?;
        }
    }
    tx.commit().map_err(db_error)
}

#[tauri::command]
pub async fn chat_history(app: AppHandle, action: Action) -> Result<Reply, Error> {
    let directory = crate::ui_preferences::directory(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let history = app.state::<History>();
        let mut guard = history.0.lock().map_err(|_| Error::HistoryStorage)?;
        if guard.is_none() {
            std::fs::create_dir_all(&directory).map_err(|_| Error::HistoryStorage)?;
            let mut store = Store::open(&directory.join("history-v1.sqlite3"))?;
            if !store.restore_last {
                store
                    .db()
                    .execute("UPDATE workspace SET active=NULL WHERE row_id=1", [])
                    .map_err(db_error)?;
            }
            *guard = Some(store);
        }
        guard.as_mut().ok_or(Error::HistoryStorage)?.apply(action)
    })
    .await
    .map_err(|_| Error::HistoryStorage)?
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        path::PathBuf,
        sync::atomic::{AtomicU32, Ordering},
    };

    struct Fixture(PathBuf);

    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU32 = AtomicU32::new(1);
            let path = std::env::temp_dir().join(format!(
                "naiwa-history-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            std::fs::create_dir(&path).unwrap();
            Self(path)
        }

        fn path(&self) -> PathBuf {
            self.0.join("synthetic.sqlite")
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            std::fs::remove_dir_all(&self.0).unwrap();
        }
    }

    fn create(store: &mut Store) -> u32 {
        let Reply::Workspace {
            active: Some(current),
            ..
        } = store
            .apply(Action::Create {
                mode: "quiz".to_owned(),
                model: "fixture".to_owned(),
            })
            .unwrap()
        else {
            panic!("creating a session did not activate it");
        };
        current.summary.id
    }

    fn sample(status: &str) -> Vec<Message> {
        vec![
            Message {
                id: 1,
                author: "user".to_owned(),
                body: "合成问题 🐸".to_owned(),
                status: "completed".to_owned(),
            },
            Message {
                id: 2,
                author: "assistant".to_owned(),
                body: "已有的片段".to_owned(),
                status: status.to_owned(),
            },
        ]
    }

    #[test]
    fn disabled_workspace_keeps_chats_volatile_and_default() {
        let f = Fixture::new();
        {
            let mut store = Store::open(&f.path()).unwrap();
            assert!(!store.enabled);
            let id = create(&mut store);
            put(store.db(), id, 0, &sample("completed")).unwrap();
            assert_eq!(list(store.db(), "已有").unwrap().len(), 1);
            assert!(list(&store.disk, "").unwrap().is_empty());
        }
        assert!(list(Store::open(&f.path()).unwrap().db(), "")
            .unwrap()
            .is_empty());
    }

    #[test]
    fn consent_survives_restart_and_pending_is_recovered_as_interrupted() {
        let f = Fixture::new();
        let first;
        {
            let mut store = Store::open(&f.path()).unwrap();
            let volatile = create(&mut store);
            put(store.db(), volatile, 0, &sample("completed")).unwrap();
            store.preferences(true, true).unwrap();
            assert!(list(store.db(), "").unwrap().is_empty());
            first = create(&mut store);
            put(store.db(), first, 0, &sample("pending")).unwrap();
            store
                .apply(Action::Rename {
                    id: first,
                    title: "自定义标题".to_owned(),
                })
                .unwrap();
        }
        let mut store = Store::open(&f.path()).unwrap();
        let Reply::Workspace {
            enabled: true,
            active: Some(restored),
            ..
        } = store.workspace().unwrap()
        else {
            panic!("persisted conversation was not restored");
        };
        assert_eq!(restored.summary.id, first);
        assert_eq!(restored.summary.title, "自定义标题");
        assert_eq!(restored.messages[1].status, "interrupted");
        assert_eq!(restored.messages[1].body, "已有的片段");
        store.preferences(false, true).unwrap();
        assert_eq!(list(&store.disk, "").unwrap().len(), 1);
        assert!(list(Store::open(&f.path()).unwrap().db(), "")
            .unwrap()
            .is_empty());
    }

    #[test]
    fn stale_revision_and_mobile_actions_do_not_recreate_deleted_text() {
        let f = Fixture::new();
        let mut store = Store::open(&f.path()).unwrap();
        let id = create(&mut store);
        put(store.db(), id, 0, &sample("completed")).unwrap();
        assert_eq!(put(store.db(), id, 0, &[]), Err(Error::HistoryConflict));
        assert_eq!(session(store.db(), id).unwrap().messages.len(), 2);
        store.apply(Action::Delete { id }).unwrap();
        assert_eq!(
            put(store.db(), id, 1, &sample("completed")),
            Err(Error::HistoryConflict)
        );
        assert!(list(store.db(), "合成").unwrap().is_empty());
        let second = create(&mut store);
        assert_ne!(id, second);
        store.apply(Action::Clear {}).unwrap();
        assert!(list(store.db(), "").unwrap().is_empty());
    }

    #[test]
    fn pausing_history_and_erasing_saved_history_are_independent() {
        let f = Fixture::new();
        let mut store = Store::open(&f.path()).unwrap();
        store.preferences(true, true).unwrap();
        let id = create(&mut store);
        put(store.db(), id, 0, &sample("completed")).unwrap();
        store.preferences(false, true).unwrap();

        let mut store = Store::open(&f.path()).unwrap();
        let id = create(&mut store);
        let mut messages = sample("completed");
        messages[0].body = "仅驻留内存的测试问题".to_owned();
        put(store.db(), id, 0, &messages).unwrap();
        assert!(list(&store.disk, "仅驻留内存").unwrap().is_empty());
        assert_eq!(list(&store.disk, "合成问题").unwrap().len(), 1);
        store.apply(Action::ClearSaved {}).unwrap();
        assert!(list(&store.disk, "").unwrap().is_empty());
        assert_eq!(list(store.db(), "仅驻留内存").unwrap().len(), 1);
        drop(store);

        let content = std::fs::read(f.path()).unwrap();
        for marker in ["合成问题", "仅驻留内存"] {
            assert!(!content
                .windows(marker.len())
                .any(|bytes| bytes == marker.as_bytes()));
        }
    }

    #[test]
    fn corrupt_and_future_databases_are_preserved() {
        let f = Fixture::new();
        std::fs::write(f.path(), b"synthetic non-database").unwrap();
        assert_eq!(Store::open(&f.path()).err(), Some(Error::HistoryCorrupt));
        assert_eq!(std::fs::read(f.path()).unwrap(), b"synthetic non-database");
        std::fs::remove_file(f.path()).unwrap();
        let db = Connection::open(f.path()).unwrap();
        db.pragma_update(None, "user_version", 901).unwrap();
        drop(db);
        let before = std::fs::read(f.path()).unwrap();
        assert_eq!(Store::open(&f.path()).err(), Some(Error::HistoryVersion));
        assert_eq!(std::fs::read(f.path()).unwrap(), before);
    }

    #[test]
    fn storage_contention_does_not_change_revision_or_consent() {
        let f = Fixture::new();
        let mut store = Store::open(&f.path()).unwrap();
        store.preferences(true, true).unwrap();
        let id = create(&mut store);
        put(store.db(), id, 0, &sample("completed")).unwrap();
        let other = Connection::open(f.path()).unwrap();
        other.execute_batch("BEGIN IMMEDIATE").unwrap();
        assert_eq!(put(store.db(), id, 1, &[]), Err(Error::HistoryBusy));
        assert_eq!(store.preferences(false, true), Err(Error::HistoryBusy));
        assert!(store.enabled);
        other.execute_batch("ROLLBACK").unwrap();
        assert_eq!(session(store.db(), id).unwrap().summary.revision, 1);
    }

    #[test]
    fn synthetic_workspace_timings() {
        use std::time::Instant;
        for count in [10, 100, 1000] {
            let fixture = Fixture::new();
            let mut store = Store::open(&fixture.path()).unwrap();
            store.preferences(true, true).unwrap();
            let db = store.db();
            let transaction = db.transaction().unwrap();
            for id in 1..=count {
                transaction.execute(
                    "INSERT INTO conversations (id,title,mode,model) VALUES (?1,?2,'quiz','fixture')",
                    params![id, format!("合成会话 {id}")],
                ).unwrap();
            }
            transaction.commit().unwrap();
            let messages: Vec<Message> = (1..=300)
                .map(|id| Message {
                    id,
                    author: if id % 2 == 0 { "assistant" } else { "user" }.to_owned(),
                    body: format!("合成正文 {id}"),
                    status: "completed".to_owned(),
                })
                .collect();
            let began = Instant::now();
            put(db, count, 0, &messages).unwrap();
            let write_ms = began.elapsed().as_secs_f64() * 1000.0;
            let began = Instant::now();
            assert_eq!(list(db, "").unwrap().len(), count as usize);
            let list_ms = began.elapsed().as_secs_f64() * 1000.0;
            let began = Instant::now();
            assert_eq!(list(db, "合成正文 300").unwrap().len(), 1);
            let search_ms = began.elapsed().as_secs_f64() * 1000.0;
            let began = Instant::now();
            assert_eq!(session(db, count).unwrap().messages.len(), 300);
            let open_ms = began.elapsed().as_secs_f64() * 1000.0;
            println!("M4_HISTORY sessions={count} write_ms={write_ms:.3} list_ms={list_ms:.3} search_ms={search_ms:.3} open_ms={open_ms:.3}");
        }
    }
}

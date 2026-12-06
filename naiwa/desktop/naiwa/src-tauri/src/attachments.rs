use crate::{ai_sidecar::preview_attachment, error::Error, file_picker, Shutdown};
use serde::{Deserialize, Serialize};
use std::{path::PathBuf, sync::Mutex};
use tauri::{Manager, State, WebviewWindow};
use tokio::sync::oneshot;

const MAX_FILES: usize = 5;

#[derive(Default)]
pub struct AttachmentStore(Mutex<Deck>);

#[derive(Default)]
struct Deck {
    next_id: u32,
    generation: u64,
    items: Vec<Selected>,
    running: Option<(u32, Option<oneshot::Sender<()>>)>,
    authorized: Vec<u32>,
}

struct Selected {
    path: PathBuf,
    metadata: Attachment,
    signature: Option<String>,
}

#[derive(Clone, Serialize)]
pub struct Attachment {
    id: u32,
    name: String,
    state: String,
    reason: Option<String>,
    kind: Option<String>,
    size_bytes: Option<u32>,
    estimated_tokens: Option<u32>,
    truncated: bool,
    preview: Option<String>,
    estimated_cny: Option<f64>,
    pricing_date: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Preview {
    state: String,
    reason: Option<String>,
    signature: Option<String>,
    kind: Option<String>,
    size_bytes: Option<u32>,
    estimated_tokens: Option<u32>,
    truncated: Option<bool>,
    preview: Option<String>,
    estimated_cny: Option<f64>,
    pricing_date: Option<String>,
}

impl Preview {
    pub(crate) fn validate(&self) -> Result<(), Error> {
        if !matches!(
            self.state.as_str(),
            "ok" | "timeout" | "cancelled" | "crashed" | "memory" | "error"
        ) || self
            .preview
            .as_ref()
            .is_some_and(|preview| preview.chars().count() > 1000)
            || self.reason.as_ref().is_some_and(|reason| {
                reason.len() > 40 || !reason.bytes().all(|b| b.is_ascii_lowercase() || b == b'_')
            })
            || self
                .size_bytes
                .is_some_and(|bytes| bytes > 20 * 1024 * 1024)
            || self.estimated_tokens.is_some_and(|tokens| tokens > 48_000)
            || self
                .estimated_cny
                .is_some_and(|cost| !cost.is_finite() || !(0.0..=5.0).contains(&cost))
            || self
                .pricing_date
                .as_ref()
                .is_some_and(|value| value.len() > 12)
            || (self.state == "ok")
                != self.signature.as_ref().is_some_and(|value| {
                    value.len() == 64 && value.bytes().all(|b| b.is_ascii_hexdigit())
                })
        {
            return Err(Error::Protocol);
        }
        Ok(())
    }
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Action {
    Choose {},
    Parse { id: u32 },
    Retry { id: u32 },
    Remove { id: u32 },
    Clear {},
    Authorize { ids: Vec<u32> },
}

#[derive(Serialize)]
pub(crate) struct Confirmed {
    path: String,
    signature: String,
}

impl AttachmentStore {
    pub(crate) fn take(&self, ids: &[u32]) -> Result<Vec<Confirmed>, Error> {
        if ids.is_empty() {
            return Ok(Vec::new());
        }
        let mut deck = self.0.lock().map_err(|_| Error::Io)?;
        if ids != deck.authorized || deck.running.is_some() {
            return Err(Error::AttachmentConsent);
        }
        let mut confirmed = Vec::with_capacity(ids.len());
        for id in ids {
            let item = deck
                .items
                .iter()
                .find(|item| item.metadata.id == *id)
                .ok_or(Error::AttachmentConsent)?;
            confirmed.push(Confirmed {
                path: item.path.to_str().ok_or(Error::BadInput)?.to_owned(),
                signature: item.signature.clone().ok_or(Error::AttachmentConsent)?,
            });
        }
        deck.items.retain(|item| !ids.contains(&item.metadata.id));
        deck.authorized.clear();
        Ok(confirmed)
    }
}

impl Deck {
    fn list(&self) -> Vec<Attachment> {
        self.items
            .iter()
            .map(|item| item.metadata.clone())
            .collect()
    }
}

#[tauri::command]
pub async fn attachment_manage(
    window: WebviewWindow,
    state: State<'_, AttachmentStore>,
    action: Action,
) -> Result<Vec<Attachment>, Error> {
    if window.label() != "main" || window.state::<Shutdown>().started() {
        return Err(Error::Cancelled);
    }
    match action {
        Action::Choose {} => {
            let generation = state.0.lock().map_err(|_| Error::Io)?.generation;
            let selected = file_picker::select_files(
                window.clone(),
                "选择要分析的本地文件",
                "所有文件\0*.*\0",
                true,
            )
            .await?;
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            if deck.generation != generation || window.state::<Shutdown>().started() {
                return Err(Error::Cancelled);
            }
            if selected.len() + deck.items.len() > MAX_FILES {
                return Err(Error::AttachmentLimit);
            }
            if selected.iter().any(|path| {
                !file_picker::is_local_path(path)
                    || path.to_str().is_none_or(|raw| raw.len() > 16 * 1024)
            }) {
                return Err(Error::BadInput);
            }
            deck.authorized.clear();
            for path in selected {
                let name = path
                    .file_name()
                    .and_then(|part| part.to_str())
                    .ok_or(Error::BadInput)?
                    .to_owned();
                if deck.items.iter().any(|item| item.path == path) {
                    continue;
                }
                deck.next_id = deck.next_id.checked_add(1).ok_or(Error::BadInput)?;
                let id = deck.next_id;
                deck.items.push(Selected {
                    path,
                    signature: None,
                    metadata: Attachment {
                        id,
                        name,
                        state: "queued".to_owned(),
                        reason: None,
                        kind: None,
                        size_bytes: None,
                        estimated_tokens: None,
                        truncated: false,
                        preview: None,
                        estimated_cny: None,
                        pricing_date: None,
                    },
                });
            }
            Ok(deck.list())
        }
        Action::Parse { id } => {
            let (path, mut cancelled) = {
                let mut deck = state.0.lock().map_err(|_| Error::Io)?;
                if deck.running.is_some() {
                    return Err(Error::Busy);
                }
                let item = deck
                    .items
                    .iter_mut()
                    .find(|item| item.metadata.id == id)
                    .ok_or(Error::BadInput)?;
                if item.metadata.state != "queued" {
                    return Ok(deck.list());
                }
                item.metadata.state = "parsing".to_owned();
                let path = item.path.clone();
                let (sender, receiver) = oneshot::channel();
                deck.running = Some((id, Some(sender)));
                (path, receiver)
            };
            let result = tokio::select! {
                biased;
                _ = &mut cancelled => Err(Error::Cancelled),
                result = preview_attachment(&path) => result,
            };
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            deck.running = None;
            if let Some(item) = deck.items.iter_mut().find(|item| item.metadata.id == id) {
                match result {
                    Ok(preview) => {
                        item.signature = preview.signature;
                        item.metadata.state = preview.state;
                        item.metadata.reason = preview.reason;
                        item.metadata.kind = preview.kind;
                        item.metadata.preview = preview.preview;
                        item.metadata.size_bytes = preview.size_bytes;
                        item.metadata.estimated_tokens = preview.estimated_tokens;
                        item.metadata.truncated = preview.truncated.unwrap_or(false);
                        item.metadata.estimated_cny = preview.estimated_cny;
                        item.metadata.pricing_date = preview.pricing_date;
                    }
                    Err(_) => {
                        item.metadata.state = "error".to_owned();
                        item.metadata.reason = Some("parse_failed".to_owned());
                    }
                }
            }
            Ok(deck.list())
        }
        Action::Remove { id } => {
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            if deck
                .running
                .as_ref()
                .is_some_and(|(running, _)| *running == id)
            {
                if let Some((_, sender)) = deck.running.as_mut() {
                    if let Some(sender) = sender.take() {
                        let _ = sender.send(());
                    }
                }
            }
            deck.items.retain(|item| item.metadata.id != id);
            deck.authorized.clear();
            Ok(deck.list())
        }
        Action::Retry { id } => {
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            let item = deck
                .items
                .iter_mut()
                .find(|item| item.metadata.id == id)
                .ok_or(Error::BadInput)?;
            if !matches!(item.metadata.state.as_str(), "timeout" | "crashed")
                && item.metadata.reason.as_deref() != Some("parse_failed")
            {
                return Err(Error::BadInput);
            }
            item.metadata.state = "queued".to_owned();
            item.metadata.reason = None;
            deck.authorized.clear();
            Ok(deck.list())
        }
        Action::Clear {} => {
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            deck.generation = deck.generation.wrapping_add(1);
            if let Some((_, sender)) = deck.running.as_mut() {
                if let Some(sender) = sender.take() {
                    let _ = sender.send(());
                }
            }
            deck.items.clear();
            deck.authorized.clear();
            Ok(Vec::new())
        }
        Action::Authorize { ids } => {
            let mut deck = state.0.lock().map_err(|_| Error::Io)?;
            let ready: Vec<u32> = deck
                .items
                .iter()
                .filter(|item| item.signature.is_some())
                .map(|item| item.metadata.id)
                .collect();
            let tokens: u32 = deck
                .items
                .iter()
                .filter_map(|item| item.metadata.estimated_tokens)
                .sum();
            if ids.is_empty()
                || ids != ready
                || tokens > 48_000
                || deck.running.is_some()
                || deck
                    .items
                    .iter()
                    .any(|item| item.metadata.state == "queued")
            {
                return Err(Error::AttachmentConsent);
            }
            deck.authorized = ids;
            Ok(deck.list())
        }
    }
}

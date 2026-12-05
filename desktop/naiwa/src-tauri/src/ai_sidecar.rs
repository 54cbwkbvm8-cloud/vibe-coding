use crate::{error::Error, ipc, sidecar::bundled};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{process::Stdio, sync::Mutex, time::Duration};
use tauri::ipc::Channel;
use tokio::{io::AsyncRead, process::Command, sync::oneshot, time::timeout};

const VERSION: u8 = 2;
const FRAME_LIMIT: usize = 256 * 1024;
const START_LIMIT: Duration = Duration::from_secs(8);
const CANCEL_LIMIT: Duration = Duration::from_millis(800);
const EXIT_LIMIT: Duration = Duration::from_secs(1);
const REQUEST_LIMIT: Duration = Duration::from_secs(300);

#[derive(Default)]
pub struct AiService(Mutex<Requests>);

type Active = (u32, u32, Option<oneshot::Sender<()>>);

#[derive(Default)]
struct Requests {
    active: Option<Active>,
    closed: bool,
    latest: u32,
    early_cancel: Option<(u32, u32)>,
}

struct Reservation<'a>(&'a AiService);

impl Drop for Reservation<'_> {
    fn drop(&mut self) {
        if let Ok(mut requests) = (self.0).0.lock() {
            requests.active = None;
        }
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Message {
    role: String,
    content: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Start {
    id: u32,
    session: u32,
    text: String,
    history: Vec<Message>,
    #[serde(default, rename = "attachmentIds")]
    pub(crate) attachment_ids: Vec<u32>,
    #[cfg(windows)]
    #[serde(skip)]
    pub(crate) selected: Vec<crate::attachments::Confirmed>,
}

impl Start {
    fn validate(&self) -> Result<(), Error> {
        if self.id == 0
            || self.session == 0
            || self.text.trim().is_empty()
            || self.text.len() > 2000
            || self.history.len() > 32
            || !self.history.len().is_multiple_of(2)
        {
            return Err(Error::BadInput);
        }
        let mut bytes = 0;
        for (index, message) in self.history.iter().enumerate() {
            let user = index % 2 == 0;
            let role = if user { "user" } else { "assistant" };
            if message.role != role
                || message.content.trim().is_empty()
                || (user && message.content.len() > 2000)
            {
                return Err(Error::BadInput);
            }
            bytes += message.content.len();
        }
        if bytes > 48 * 1024 {
            return Err(Error::BadInput);
        }
        Ok(())
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Status {
    credential: CredentialState,
    model: String,
    mode: String,
    streaming: bool,
    images: bool,
    timeout_seconds: u16,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum CredentialState {
    Configured,
    Missing,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Code {
    ApiKeyInvalid,
    InsufficientBalance,
    PermissionDenied,
    RateLimited,
    UnsupportedModel,
    InvalidRequest,
    ConnectError,
    DnsError,
    TlsError,
    NetworkError,
    ConnectTimeout,
    ReadTimeout,
    ServerError,
    InvalidResponse,
    ResponseLimit,
    InternalError,
    ProviderError,
    CredentialError,
    CredentialMissing,
    ProviderUnavailable,
    ConfigError,
    BadInput,
    BadVersion,
    AttachmentChanged,
    AttachmentInvalid,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    v: u8,
    kind: String,
    id: Option<u32>,
    session: Option<u32>,
    seq: Option<u32>,
    text: Option<String>,
    code: Option<Code>,
    data: Option<Value>,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum SettingsAction {
    Get {},
    Update { settings: SettingsInput },
    Reset {},
    DeleteKey {},
    TestConnection {},
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SettingsInput {
    schema_version: u8,
    model: String,
    mode: String,
    timeout_seconds: u16,
    system_prompt: Option<String>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SettingsData {
    schema_version: u8,
    source: String,
    provider: String,
    origin: String,
    model: String,
    mode: String,
    timeout_seconds: u16,
    system_prompt: Option<String>,
    credential: CredentialState,
}

#[derive(Serialize)]
#[serde(untagged)]
pub enum SettingsError {
    Native(Error),
    Provider(Code),
}

impl From<Error> for SettingsError {
    fn from(error: Error) -> Self {
        Self::Native(error)
    }
}

#[derive(Clone, Serialize)]
pub struct Chunk {
    id: u32,
    session: u32,
    seq: u32,
    text: String,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum Terminal {
    Completed,
    Cancelled,
    TimedOut { code: Code },
    Failed { code: Code },
}

impl AiService {
    fn reserve(
        &self,
        id: u32,
        session: u32,
    ) -> Result<(Reservation<'_>, oneshot::Receiver<()>), Error> {
        let mut requests = self.0.lock().map_err(|_| Error::Busy)?;
        if requests.closed {
            return Err(Error::Cancelled);
        }
        if requests.active.is_some() {
            return Err(Error::Busy);
        }
        if id != 0 && id <= requests.latest {
            return Err(Error::BadInput);
        }
        if id != 0 {
            requests.latest = id;
        }
        let (sender, receiver) = oneshot::channel();
        let sender = if id != 0 && requests.early_cancel.take() == Some((id, session)) {
            let _ = sender.send(());
            None
        } else {
            Some(sender)
        };
        requests.active = Some((id, session, sender));
        Ok((Reservation(self), receiver))
    }

    pub fn cancel(&self, id: u32, session: u32) {
        if let Ok(mut requests) = self.0.lock() {
            if let Some((active_id, active_session, sender)) = &mut requests.active {
                if (id, session) == (*active_id, *active_session) {
                    if let Some(sender) = sender.take() {
                        let _ = sender.send(());
                    }
                    return;
                }
            }
            if !requests.closed && id > requests.latest && session != 0 {
                requests.early_cancel = Some((id, session));
            }
        }
    }

    #[cfg(windows)]
    pub fn shutdown(&self) {
        if let Ok(mut requests) = self.0.lock() {
            requests.closed = true;
            if let Some((_, _, sender)) = &mut requests.active {
                if let Some(sender) = sender.take() {
                    let _ = sender.send(());
                }
            }
        }
    }

    #[cfg(windows)]
    pub fn idle(&self) -> bool {
        self.0
            .lock()
            .is_ok_and(|requests| requests.active.is_none())
    }

    async fn control(&self, request: Value) -> Result<Frame, Error> {
        self.control_with_budget(request, START_LIMIT).await
    }

    async fn control_with_budget(&self, request: Value, budget: Duration) -> Result<Frame, Error> {
        let (_reservation, mut cancelled) = self.reserve(0, 0)?;
        let result = tokio::select! {
            biased;
            _ = &mut cancelled => return Err(Error::Cancelled),
            result = timeout(budget, control_worker(request)) => result,
        };
        result.map_err(|_| Error::Timeout)?
    }

    pub async fn status(&self) -> Result<Status, Error> {
        let reply = self
            .control(json!({ "v": VERSION, "kind": "health", "id": 1 }))
            .await?;
        let data: Option<Status> = reply
            .data
            .map(serde_json::from_value)
            .transpose()
            .map_err(|_| Error::Protocol)?;
        match (reply.kind.as_str(), data, reply.code) {
            ("ready", Some(data), None)
                if data.model.len() <= 256
                    && matches!(data.mode.as_str(), "quiz" | "global_assistant")
                    && (1..=300).contains(&data.timeout_seconds) =>
            {
                Ok(data)
            }
            ("rejected", None, Some(Code::ConfigError)) => Err(Error::AiConfiguration),
            _ => Err(Error::Protocol),
        }
    }

    pub async fn save_key(&self, key: String) -> Result<(), Error> {
        if key.is_empty() || key.len() > 512 || !key.bytes().all(|byte| (33..=126).contains(&byte))
        {
            return Err(Error::BadInput);
        }
        let reply = self
            .control(json!({ "v": VERSION, "kind": "save_key", "id": 1, "key": key }))
            .await?;
        match (reply.kind.as_str(), reply.data, reply.code) {
            ("saved", None, None) => Ok(()),
            ("rejected", None, Some(Code::CredentialError)) => Err(Error::AiConfiguration),
            _ => Err(Error::Protocol),
        }
    }

    pub async fn settings(
        &self,
        action: SettingsAction,
    ) -> Result<Option<SettingsData>, SettingsError> {
        let (operation, fields, expected, budget) = match action {
            SettingsAction::Get {} => ("settings_get", None, "settings", START_LIMIT),
            SettingsAction::Update { settings } => {
                if settings.schema_version != 1
                    || settings.model.is_empty()
                    || settings.model.len() > 128
                    || !(1..=300).contains(&settings.timeout_seconds)
                    || settings
                        .system_prompt
                        .as_ref()
                        .is_some_and(|prompt| prompt.len() > 4096)
                {
                    return Err(Error::BadInput.into());
                }
                ("settings_update", Some(settings), "settings", START_LIMIT)
            }
            SettingsAction::Reset {} => ("settings_reset", None, "settings", START_LIMIT),
            SettingsAction::DeleteKey {} => ("delete_key", None, "deleted", START_LIMIT),
            SettingsAction::TestConnection {} => (
                "test_connection",
                None,
                "connection_tested",
                Duration::from_secs(35),
            ),
        };
        let mut request = json!({ "v": VERSION, "kind": operation, "id": 1 });
        if let Some(settings) = fields {
            request["settings"] = serde_json::to_value(settings).map_err(|_| Error::Protocol)?;
        }
        let reply = self.control_with_budget(request, budget).await?;
        match (reply.kind.as_str(), reply.data, reply.code) {
            ("rejected", None, Some(code)) => Err(SettingsError::Provider(code)),
            ("settings", Some(data), None) if expected == "settings" => {
                let settings: SettingsData =
                    serde_json::from_value(data).map_err(|_| Error::Protocol)?;
                if settings.schema_version != 1
                    || settings.provider != "deepseek"
                    || settings.origin != "https://api.deepseek.com"
                    || settings.model.len() > 128
                    || !(1..=300).contains(&settings.timeout_seconds)
                    || !matches!(settings.mode.as_str(), "quiz" | "global_assistant")
                    || !matches!(
                        settings.source.as_str(),
                        "defaults" | "legacy" | "legacy_invalid" | "saved"
                    )
                    || settings
                        .system_prompt
                        .as_ref()
                        .is_some_and(|prompt| prompt.len() > 4096)
                {
                    return Err(Error::Protocol.into());
                }
                Ok(Some(settings))
            }
            (kind, None, None) if kind == expected && expected != "settings" => Ok(None),
            _ => Err(Error::Protocol.into()),
        }
    }

    pub async fn start(&self, request: Start, channel: Channel<Chunk>) -> Result<Terminal, Error> {
        request.validate()?;
        self.start_with(request, |chunk| {
            channel.send(chunk).map_err(|_| Error::Cancelled)
        })
        .await
    }

    async fn start_with(
        &self,
        request: Start,
        emit: impl FnMut(Chunk) -> Result<(), Error>,
    ) -> Result<Terminal, Error> {
        let (_reservation, mut cancelled) = self.reserve(request.id, request.session)?;
        if cancelled.try_recv().is_ok() {
            return Ok(Terminal::Cancelled);
        }
        let mut command = worker_command()?;
        #[cfg(windows)]
        let (mut child, _job) = crate::child_job::spawn(&mut command).await?;
        #[cfg(not(windows))]
        let mut child = command.spawn()?;
        let mut stdin = child.stdin.take().ok_or(Error::Io)?;
        let mut stdout = child.stdout.take().ok_or(Error::Io)?;
        let ready = timeout(START_LIMIT, async {
            handshake(&mut stdout).await?;
            #[allow(unused_mut)]
            let mut start = json!({
                "v": VERSION, "kind": "start", "id": request.id, "session": request.session,
                "text": request.text, "history": request.history,
            });
            #[cfg(windows)]
            if !request.selected.is_empty() {
                start["attachments"] =
                    serde_json::to_value(&request.selected).map_err(|_| Error::BadInput)?;
            }
            ipc::write(&mut stdin, &start, FRAME_LIMIT).await
        });
        tokio::select! {
            biased;
            _ = &mut cancelled => {
                child.kill().await?;
                return Ok(Terminal::Cancelled);
            }
            result = ready => result.map_err(|_| Error::Timeout)??,
        }

        // Keep this same read future across select branches. Restarting a read
        // at cancellation could discard a partly received binary frame.
        let exchange = read_stream(&mut stdout, &request, emit);
        tokio::pin!(exchange);
        let terminal = tokio::select! {
            biased;
            _ = &mut cancelled => {
                let cancelled = timeout(CANCEL_LIMIT, async {
                    ipc::write(&mut stdin, &json!({
                        "v": VERSION, "kind": "cancel", "id": request.id, "session": request.session,
                    }), FRAME_LIMIT).await?;
                    exchange.await
                }).await;
                if !matches!(cancelled, Ok(Ok(_))) {
                    child.kill().await?;
                }
                Terminal::Cancelled
            }
            _ = tokio::time::sleep(REQUEST_LIMIT) => {
                child.kill().await?;
                return Ok(Terminal::TimedOut { code: Code::ReadTimeout });
            }
            result = &mut exchange => result?,
        };
        drop(stdin);
        match timeout(EXIT_LIMIT, child.wait()).await {
            Ok(Ok(status)) if status.success() || terminal == Terminal::Cancelled => Ok(terminal),
            Ok(Ok(_)) => Err(Error::Exited),
            Ok(Err(error)) => Err(error.into()),
            Err(_) => {
                child.kill().await?;
                if terminal == Terminal::Cancelled {
                    Ok(terminal)
                } else {
                    Err(Error::Timeout)
                }
            }
        }
    }
}

fn worker_command() -> Result<Command, Error> {
    let path = bundled(&["sidecars", "python", "naiwa-ai.exe"])?;
    let mut command = Command::new(&path);
    command
        .current_dir(path.parent().ok_or(Error::MissingComponent)?)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true);
    #[cfg(windows)]
    command.creation_flags(0x0800_0000);
    Ok(command)
}

#[cfg(windows)]
pub(crate) async fn preview_attachment(
    path: &std::path::Path,
) -> Result<crate::attachments::Preview, Error> {
    let path = path.to_str().ok_or(Error::BadInput)?;
    let request = json!({ "v": VERSION, "kind": "preview_attachment", "id": 1, "path": path });
    let reply = timeout(Duration::from_secs(25), control_worker(request))
        .await
        .map_err(|_| Error::Timeout)??;
    match (reply.kind.as_str(), reply.data, reply.code) {
        ("attachment_preview", Some(data), None) => {
            let preview: crate::attachments::Preview =
                serde_json::from_value(data).map_err(|_| Error::Protocol)?;
            preview.validate()?;
            Ok(preview)
        }
        _ => Err(Error::Protocol),
    }
}

async fn control_worker(request: Value) -> Result<Frame, Error> {
    let mut command = worker_command()?;
    #[cfg(windows)]
    let (mut child, _job) = crate::child_job::spawn(&mut command).await?;
    #[cfg(not(windows))]
    let mut child = command.spawn()?;
    let mut stdin = child.stdin.take().ok_or(Error::Io)?;
    let mut stdout = child.stdout.take().ok_or(Error::Io)?;
    handshake(&mut stdout).await?;
    ipc::write(&mut stdin, &request, FRAME_LIMIT).await?;
    drop(stdin);
    let reply: Frame = ipc::read(&mut stdout, FRAME_LIMIT).await?;
    if reply.v != VERSION
        || reply.id != Some(1)
        || reply.session.is_some()
        || reply.seq.is_some()
        || reply.text.is_some()
    {
        return Err(Error::Protocol);
    }
    if !child.wait().await?.success() {
        return Err(Error::Exited);
    }
    Ok(reply)
}

async fn handshake(stdout: &mut (impl AsyncRead + Unpin)) -> Result<(), Error> {
    let frame: Frame = ipc::read(stdout, FRAME_LIMIT).await?;
    if frame.v != VERSION
        || frame.kind != "hello"
        || frame.id.is_some()
        || frame.session.is_some()
        || frame.seq.is_some()
        || frame.text.is_some()
        || frame.code.is_some()
        || frame.data.is_some()
    {
        return Err(Error::Protocol);
    }
    Ok(())
}

async fn read_stream(
    stdout: &mut (impl AsyncRead + Unpin),
    request: &Start,
    mut emit: impl FnMut(Chunk) -> Result<(), Error>,
) -> Result<Terminal, Error> {
    let mut accepted = false;
    let mut seq = 0;
    let mut bytes = 0;
    loop {
        let frame: Frame = ipc::read(stdout, FRAME_LIMIT).await?;
        if frame.v != VERSION
            || frame.id != Some(request.id)
            || frame.session != Some(request.session)
            || frame.data.is_some()
        {
            return Err(Error::Protocol);
        }
        match (frame.kind.as_str(), frame.seq, frame.text, frame.code) {
            ("accepted", None, None, None) if !accepted => accepted = true,
            ("chunk", Some(index), Some(text), None)
                if accepted && index == seq && !text.is_empty() && text.len() <= 2048 =>
            {
                bytes += text.len();
                if bytes > 512 * 1024 || seq == 16384 {
                    return Err(Error::Protocol);
                }
                emit(Chunk {
                    id: request.id,
                    session: request.session,
                    seq,
                    text,
                })?;
                seq += 1;
            }
            ("completed", None, None, None) if accepted && seq > 0 => {
                return Ok(Terminal::Completed)
            }
            ("cancelled", None, None, None) if accepted => return Ok(Terminal::Cancelled),
            ("timed_out", None, None, Some(code @ (Code::ConnectTimeout | Code::ReadTimeout)))
                if accepted =>
            {
                return Ok(Terminal::TimedOut { code });
            }
            ("failed", None, None, Some(code)) if accepted => return Ok(Terminal::Failed { code }),
            _ => return Err(Error::Protocol),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn reservation_rejects_replay_and_early_cancel_is_scoped() {
        let service = AiService::default();
        service.cancel(2, 8);
        let (reservation, mut first) = service.reserve(2, 7).unwrap();
        assert!(first.try_recv().is_err());
        assert!(matches!(service.reserve(3, 7), Err(Error::Busy)));
        drop(reservation);
        assert!(matches!(service.reserve(2, 8), Err(Error::BadInput)));
        service.cancel(3, 8);
        let (_, mut cancelled) = service.reserve(3, 8).unwrap();
        assert_eq!(cancelled.try_recv(), Ok(()));
    }

    #[tokio::test]
    async fn stream_requires_acceptance_scope_order_and_valid_terminal() {
        let request = Start {
            id: 11,
            session: 4,
            text: String::from("测试"),
            history: Vec::new(),
            attachment_ids: Vec::new(),
            #[cfg(windows)]
            selected: Vec::new(),
        };
        for invalid in [
            json!({"kind":"chunk","seq":2,"text":"out of order"}),
            json!({"kind":"chunk","seq":0,"text":"different session","session":3}),
            json!({"kind":"timed_out","code":"server_error"}),
            json!({"kind":"missing"}),
        ] {
            let (mut write, mut read) = tokio::io::duplex(512);
            ipc::write(
                &mut write,
                &json!({"kind":"accepted","v":2,"id":11,"session":4}),
                FRAME_LIMIT,
            )
            .await
            .unwrap();
            let mut message = json!({"v":2,"id":11,"session":4});
            message
                .as_object_mut()
                .unwrap()
                .extend(invalid.as_object().unwrap().clone());
            ipc::write(&mut write, &message, FRAME_LIMIT).await.unwrap();
            drop(write);
            assert!(matches!(
                read_stream(&mut read, &request, |_| panic!(
                    "invalid chunk was forwarded"
                ))
                .await,
                Err(Error::Protocol)
            ));
        }
    }
}

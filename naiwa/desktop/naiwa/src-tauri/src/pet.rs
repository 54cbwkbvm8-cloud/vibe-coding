use crate::{error::Error, ipc, sidecar::bundled, Shutdown};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::{
    os::windows::io::{AsRawHandle, OwnedHandle},
    path::Path,
    process::Stdio,
    time::Duration,
};
use tauri::State;
use tokio::{
    io::AsyncWriteExt,
    net::windows::named_pipe::{ClientOptions, NamedPipeClient},
    process::{Child, Command},
    sync::Mutex,
};
use windows_sys::Win32::{
    Foundation::{CloseHandle, LocalFree, HANDLE},
    Security::{
        Authorization::ConvertSidToStringSidW, GetTokenInformation, TokenUser, TOKEN_QUERY,
        TOKEN_USER,
    },
    System::{
        Pipes::GetNamedPipeServerProcessId,
        Threading::{
            GetCurrentProcess, OpenProcess, OpenProcessToken, PROCESS_QUERY_LIMITED_INFORMATION,
        },
    },
};

const FRAME_LIMIT: usize = 1024 * 1024;
const CALL_TIMEOUT: Duration = Duration::from_secs(2);

#[derive(Default)]
pub struct Pet(Mutex<Option<Session>>);

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Action {
    Start,
    Status,
    Toggle,
    Bubble,
    Stop,
}

#[derive(Serialize)]
pub struct Status {
    trusted: bool,
    visible: Option<bool>,
    state: Option<String>,
    visibility_event: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    v: u8,
    id: Option<u32>,
    kind: String,
    name: Option<String>,
    ok: Option<bool>,
    code: Option<String>,
    #[serde(deserialize_with = "crate::pet_payload::deserialize")]
    payload: Map<String, Value>,
}

struct Session {
    child: Child,
    _job: OwnedHandle,
    connection: Option<NamedPipeClient>,
    name: String,
    sid: String,
    token: String,
    sequence: u32,
}

#[tauri::command]
pub(crate) async fn pet_demo(
    pet: State<'_, Pet>,
    shutdown: State<'_, Shutdown>,
    action: Action,
    dark: bool,
) -> Result<Status, Error> {
    if matches!(action, Action::Stop) {
        pet.stop().await;
        return Ok(Status {
            trusted: false,
            visible: None,
            state: None,
            visibility_event: false,
        });
    }
    let mut guard = pet.0.lock().await;
    if shutdown.started() {
        return Err(Error::Cancelled);
    }
    if let Some(session) = guard.as_mut() {
        if session.child.try_wait()?.is_some() {
            *guard = None;
        }
    }
    if guard.is_none() {
        if !matches!(action, Action::Start) {
            return Err(Error::Exited);
        }
        let path = bundled(&["sidecars", "pet", "奶蛙桌宠.exe"])?;
        *guard = Some(Session::launch(&path).await?);
    }
    let session = guard.as_mut().ok_or(Error::Exited)?;
    if session.connection.is_none() {
        session.connect().await?;
    }
    let result = session.perform(action, dark).await;
    if result.is_err() {
        session.connection = None;
    }
    result
}

impl Pet {
    pub async fn stop(&self) {
        let mut guard = self.0.lock().await;
        if let Some(mut session) = guard.take() {
            session.shutdown().await;
        }
    }

    pub async fn keep_alive(&self) {
        if let Ok(mut guard) = self.0.try_lock() {
            if let Some(session) = guard.as_mut() {
                if session.connection.is_some() && session.call("ping", json!({})).await.is_err() {
                    session.connection = None;
                }
            }
        }
    }
}

impl Session {
    async fn launch(path: &Path) -> Result<Self, Error> {
        // The desktop pet uses LOCALAPPDATA for settings and logs. Give the M1 fixture its own profile.
        let profile = std::env::var_os("LOCALAPPDATA").ok_or(Error::MissingComponent)?;
        let profile = Path::new(&profile).join("NaiwaGloryM1").join("pet-fixture");
        std::fs::create_dir_all(&profile)?;
        let sid = process_sid(unsafe { GetCurrentProcess() })?;
        let digest = Sha256::digest(sid.to_ascii_uppercase());
        let name = format!(r"\\.\pipe\NaiwaGlory.PetBridge.v1.{}", hex(&digest[..4]));
        let mut token = [0; 32];
        getrandom::fill(&mut token).map_err(|_| Error::Identity)?;
        let token = hex(&token);
        let mut command = Command::new(path);
        command
            .args([
                "--bridge",
                "--bridge-token-stdin",
                "--parent-pid",
                &std::process::id().to_string(),
            ])
            .env("LOCALAPPDATA", profile)
            .current_dir(path.parent().ok_or(Error::MissingComponent)?)
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .kill_on_drop(true);
        let (mut child, job) = crate::child_job::spawn(&mut command).await?;
        let mut stdin = child.stdin.take().ok_or(Error::Io)?;
        let written = tokio::time::timeout(CALL_TIMEOUT, async {
            stdin.write_all(token.as_bytes()).await?;
            stdin.write_all(b"\n").await
        })
        .await
        .map_err(|_| Error::Timeout)?;
        written?;
        drop(stdin);
        let mut session = Self {
            child,
            _job: job,
            connection: None,
            name,
            sid,
            token,
            sequence: 0,
        };
        if let Err(error) = session.connect().await {
            let _ = session.child.kill().await;
            let _ = session.child.wait().await;
            return Err(error);
        }
        Ok(session)
    }

    async fn connect(&mut self) -> Result<(), Error> {
        let deadline = tokio::time::Instant::now() + Duration::from_secs(20);
        let pipe = loop {
            if self.child.try_wait()?.is_some() {
                return Err(Error::Exited);
            }
            match ClientOptions::new().open(&self.name) {
                Ok(pipe) => break pipe,
                Err(error) if matches!(error.raw_os_error(), Some(2 | 231)) => {
                    if tokio::time::Instant::now() >= deadline {
                        return Err(Error::Timeout);
                    }
                    tokio::time::sleep(Duration::from_millis(100)).await;
                }
                Err(error) => return Err(error.into()),
            }
        };
        let mut pid = 0;
        // Only the PID of our still-owned subprocess may receive this connection's token.
        if unsafe { GetNamedPipeServerProcessId(pipe.as_raw_handle(), &mut pid) } == 0
            || Some(pid) != self.child.id()
        {
            return Err(Error::Identity);
        }
        let handle = unsafe { OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid) };
        if handle.is_null() {
            return Err(Error::Identity);
        }
        let sid = process_sid(handle);
        unsafe { CloseHandle(handle) };
        if !sid?.eq_ignore_ascii_case(&self.sid) {
            return Err(Error::Identity);
        }
        self.connection = Some(pipe);
        let result = async {
            let (greeting, _) = self
                .call("hello", json!({"protocol": 1, "token": self.token}))
                .await?;
            if greeting.get("protocol").and_then(Value::as_u64) != Some(1)
                || greeting.get("trusted").and_then(Value::as_bool) != Some(true)
                || greeting.get("pet").and_then(Value::as_str) != Some("naiwa-desktop-pet")
                || greeting.get("bridge").and_then(Value::as_str) != Some("1")
            {
                return Err(Error::Identity);
            }
            self.call("event.subscribe", json!({"events": ["pet.visibility"]}))
                .await?;
            Ok(())
        }
        .await;
        if result.is_err() {
            self.connection = None;
        }
        result
    }

    async fn call(
        &mut self,
        name: &str,
        payload: Value,
    ) -> Result<(Map<String, Value>, bool), Error> {
        self.sequence = self.sequence.checked_add(1).ok_or(Error::Protocol)?;
        let id = self.sequence;
        let pipe = self.connection.as_mut().ok_or(Error::Exited)?;
        tokio::time::timeout(CALL_TIMEOUT, async {
            ipc::write(
                pipe,
                &json!({"v": 1, "id": id, "kind": "cmd", "name": name, "payload": payload}),
                FRAME_LIMIT,
            )
            .await?;
            let mut visibility = false;
            for _ in 0..32 {
                let reply: Frame = ipc::read(pipe, FRAME_LIMIT).await?;
                if reply.v != 1 {
                    return Err(Error::Protocol);
                }
                match (
                    reply.kind.as_str(),
                    reply.id,
                    reply.name.as_deref(),
                    reply.ok,
                    reply.code.as_deref(),
                ) {
                    ("evt", None, Some("pet.visibility"), None, None)
                        if reply
                            .payload
                            .get("visible")
                            .and_then(Value::as_bool)
                            .is_some() =>
                    {
                        visibility = true
                    }
                    ("evt", None, Some("pet.error"), None, None) => (),
                    ("ack", Some(expected), Some(actual), Some(true), None)
                        if expected == id && actual == name =>
                    {
                        return Ok((reply.payload, visibility))
                    }
                    _ => return Err(Error::Protocol),
                }
            }
            Err(Error::Protocol)
        })
        .await
        .unwrap_or(Err(Error::Timeout))
    }

    async fn perform(&mut self, action: Action, dark: bool) -> Result<Status, Error> {
        let mut event = false;
        match action {
            Action::Toggle => event |= self.call("pet.toggle_visibility", json!({})).await?.1,
            Action::Bubble => {
                self.call("state.set", json!({"state":"responding"}))
                    .await?;
                let theme = if dark { "dark" } else { "light" };
                self.call(
                    "bubble.show",
                    json!({"theme":theme,"blocks":[{"type":"p","text":"奶蛙 M1 · 本地合成气泡"}]}),
                )
                .await?;
            }
            Action::Start | Action::Status => (),
            Action::Stop => return Err(Error::BadInput),
        }
        let (payload, pending_event) = self.call("pet.query", json!({})).await?;
        let state = payload
            .get("state")
            .and_then(Value::as_str)
            .filter(|s| {
                matches!(
                    *s,
                    "idle" | "thinking" | "listening" | "responding" | "error"
                )
            })
            .map(str::to_owned);
        Ok(Status {
            trusted: true,
            visible: payload.get("visible").and_then(Value::as_bool),
            state,
            visibility_event: event || pending_event,
        })
    }

    async fn shutdown(&mut self) {
        if self.connection.is_some() {
            let _ = self.call("quit", json!({})).await;
        }
        if tokio::time::timeout(CALL_TIMEOUT, self.child.wait())
            .await
            .is_err()
        {
            let _ = self.child.kill().await;
            let _ = self.child.wait().await;
        }
    }
}

fn hex(data: &[u8]) -> String {
    use std::fmt::Write;
    let mut result = String::with_capacity(data.len() * 2);
    for byte in data {
        let _ = write!(result, "{byte:02x}");
    }
    result
}

fn process_sid(process: HANDLE) -> Result<String, Error> {
    let mut token = std::ptr::null_mut();
    if unsafe { OpenProcessToken(process, TOKEN_QUERY, &mut token) } == 0 {
        return Err(Error::Identity);
    }
    let sid = token_sid(token);
    unsafe { CloseHandle(token) };
    sid
}

fn token_sid(token: HANDLE) -> Result<String, Error> {
    let mut size = 0;
    unsafe { GetTokenInformation(token, TokenUser, std::ptr::null_mut(), 0, &mut size) };
    if size < std::mem::size_of::<TOKEN_USER>() as u32 || size > 65536 {
        return Err(Error::Identity);
    }
    // TOKEN_USER and its SID share the returned buffer. Word storage preserves C alignment.
    let mut buffer = vec![0usize; (size as usize).div_ceil(std::mem::size_of::<usize>())];
    if unsafe {
        GetTokenInformation(
            token,
            TokenUser,
            buffer.as_mut_ptr().cast(),
            size,
            &mut size,
        )
    } == 0
    {
        return Err(Error::Identity);
    }
    let user = unsafe { &*buffer.as_ptr().cast::<TOKEN_USER>() };
    let mut text = std::ptr::null_mut();
    if unsafe { ConvertSidToStringSidW(user.User.Sid, &mut text) } == 0 {
        return Err(Error::Identity);
    }
    // Windows produces a terminated SID string. SID syntax and length are bounded.
    let length = (0..256).find(|index| unsafe { *text.add(*index) } == 0);
    let result = length
        .and_then(|len| String::from_utf16(unsafe { std::slice::from_raw_parts(text, len) }).ok());
    unsafe { LocalFree(text.cast()) };
    result.ok_or(Error::Identity)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn existing_pet_v1_owns_pid_connects_reconnects_and_exits() {
        let path =
            std::env::var_os("NAIWA_M1_PET_FIXTURE").expect("set legacy pet path in Windows suite");
        let path = std::fs::canonicalize(path).unwrap();
        let mut session = Session::launch(&path).await.unwrap();
        assert!(
            session
                .perform(Action::Status, false)
                .await
                .unwrap()
                .trusted
        );
        let initial = session
            .perform(Action::Status, false)
            .await
            .unwrap()
            .visible;
        let hidden = session.perform(Action::Toggle, false).await.unwrap();
        assert_eq!(hidden.visible, initial.map(|visible| !visible));
        assert!(hidden.visibility_event);
        let restored = session.perform(Action::Toggle, false).await.unwrap();
        assert_eq!(restored.visible, initial);
        assert_eq!(
            session
                .perform(Action::Bubble, true)
                .await
                .unwrap()
                .state
                .as_deref(),
            Some("responding")
        );
        session.connection = None;
        session.connect().await.unwrap();
        session.shutdown().await;
        assert!(session.child.try_wait().unwrap().unwrap().success());

        let mut crashed = Session::launch(&path).await.unwrap();
        crashed.child.kill().await.unwrap();
        assert!(crashed.call("ping", json!({})).await.is_err());
        assert!(crashed.child.try_wait().unwrap().is_some());
        let mut relaunched = Session::launch(&path).await.unwrap();
        assert!(
            relaunched
                .perform(Action::Status, false)
                .await
                .unwrap()
                .trusted
        );
        relaunched.shutdown().await;
    }
}

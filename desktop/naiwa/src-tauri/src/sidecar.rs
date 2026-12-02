use crate::{error::Error, ipc};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    process::Stdio,
    sync::Mutex,
    time::Duration,
};
use tauri::ipc::Channel;
use tokio::{
    process::{Child, Command},
    sync::oneshot,
};

const LIMIT: usize = 8192;
const TIMEOUT: Duration = Duration::from_secs(8);

#[derive(Default)]
pub struct Sidecar {
    active: Mutex<HashMap<u32, Option<oneshot::Sender<()>>>>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Reply {
    v: u8,
    kind: String,
    id: Option<u32>,
    seq: Option<u32>,
    text: Option<String>,
}

#[derive(Serialize)]
struct Request<'a> {
    v: u8,
    id: u32,
    text: &'a str,
}

#[derive(Clone, Debug, Serialize)]
pub struct Chunk {
    id: u32,
    seq: u32,
    text: String,
}

struct Reservation<'a> {
    service: &'a Sidecar,
    id: u32,
}

impl Drop for Reservation<'_> {
    fn drop(&mut self) {
        if let Ok(mut active) = self.service.active.lock() {
            active.remove(&self.id);
        }
    }
}

impl Sidecar {
    pub fn cancel(&self, id: u32) {
        if let Ok(mut active) = self.active.lock() {
            if let Some(item) = active.get_mut(&id).and_then(Option::take) {
                let _ = item.send(());
            }
        }
    }

    pub fn cancel_all(&self) {
        if let Ok(mut active) = self.active.lock() {
            for sender in active.values_mut().filter_map(Option::take) {
                let _ = sender.send(());
            }
        }
    }

    pub fn idle(&self) -> bool {
        self.active.lock().is_ok_and(|items| items.is_empty())
    }

    fn reserve(&self, id: u32) -> Result<(Reservation<'_>, oneshot::Receiver<()>), Error> {
        let mut active = self.active.lock().map_err(|_| Error::Busy)?;
        if active.len() >= 4 || active.contains_key(&id) {
            return Err(Error::Busy);
        }
        let (sender, recv) = oneshot::channel();
        active.insert(id, Some(sender));
        Ok((Reservation { service: self, id }, recv))
    }

    pub async fn stream(&self, id: u32, text: &str, channel: Channel<Chunk>) -> Result<(), Error> {
        if id == 0 || text.trim().is_empty() || text.len() > 2000 {
            return Err(Error::BadInput);
        }
        let path = bundled(&["sidecars", "python", "m1-python.exe"])?;
        self.stream_at(
            &path,
            id,
            text,
            |chunk| channel.send(chunk).map_err(|_| Error::Cancelled),
            None,
            TIMEOUT,
        )
        .await
    }

    async fn stream_at(
        &self,
        path: &Path,
        id: u32,
        text: &str,
        emit: impl FnMut(Chunk) -> Result<(), Error>,
        diagnostic: Option<&str>,
        deadline: Duration,
    ) -> Result<(), Error> {
        let (_reservation, mut cancelled) = self.reserve(id)?;
        let mut command = Command::new(path);
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .kill_on_drop(true);
        command.current_dir(path.parent().ok_or(Error::MissingComponent)?);
        if let Some(flag) = diagnostic {
            command.arg(flag);
        }
        #[cfg(windows)]
        command.creation_flags(0x0800_0000);
        let mut child = command.spawn()?;
        let result = tokio::select! {
            biased;
            _ = &mut cancelled => Err(Error::Cancelled),
            result = tokio::time::timeout(deadline, exchange(&mut child, id, text, emit)) => result.unwrap_or(Err(Error::Timeout)),
        };
        if result.is_err() {
            let _ = child.kill().await;
        }
        let status = child.wait().await?;
        result.and_then(|()| {
            if status.success() {
                Ok(())
            } else {
                Err(Error::Exited)
            }
        })
    }
}

async fn exchange(
    child: &mut Child,
    id: u32,
    text: &str,
    mut emit: impl FnMut(Chunk) -> Result<(), Error>,
) -> Result<(), Error> {
    let mut stdout = child.stdout.take().ok_or(Error::Io)?;
    let mut stdin = child.stdin.take().ok_or(Error::Io)?;
    let greeting: Reply = ipc::read(&mut stdout, LIMIT).await?;
    if greeting.v != 1
        || greeting.kind != "hello"
        || greeting.id.is_some()
        || greeting.seq.is_some()
        || greeting.text.is_some()
    {
        return Err(Error::Protocol);
    }
    ipc::write(&mut stdin, &Request { v: 1, id, text }, LIMIT).await?;
    drop(stdin);
    for expected in 0..=32 {
        let frame: Reply = ipc::read(&mut stdout, LIMIT).await?;
        if frame.v != 1 || frame.id != Some(id) {
            return Err(Error::Protocol);
        }
        match (frame.kind.as_str(), frame.seq, frame.text) {
            ("chunk", Some(seq), Some(text)) if seq == expected && text.len() <= 2048 => {
                emit(Chunk { id, seq, text })?
            }
            ("done", None, None) if expected != 0 => {
                return if child.wait().await?.success() {
                    Ok(())
                } else {
                    Err(Error::Exited)
                };
            }
            _ => return Err(Error::Protocol),
        }
    }
    Err(Error::Protocol)
}

pub fn bundled(components: &[&str]) -> Result<PathBuf, Error> {
    let executable = std::env::current_exe()?;
    let root = executable
        .parent()
        .ok_or(Error::MissingComponent)?
        .canonicalize()?;
    let mut path = root.clone();
    for component in components {
        path.push(component);
    }
    let path = path.canonicalize().map_err(|_| Error::MissingComponent)?;
    if !path.starts_with(&root) || !path.is_file() {
        return Err(Error::Identity);
    }
    Ok(path)
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;

    #[tokio::test]
    async fn real_python_stream_exit_and_independent_requests() {
        let path = std::env::var_os("NAIWA_M1_PYTHON_FIXTURE")
            .expect("set packaged fixture path in Windows suite");
        let path = std::fs::canonicalize(path).unwrap();
        let service = Sidecar::default();
        let work = |id| {
            let path = &path;
            let service = &service;
            async move {
                let mut ids = Vec::new();
                service
                    .stream_at(
                        path,
                        id,
                        "测试 🐸",
                        |chunk| {
                            ids.push(chunk.id);
                            Ok(())
                        },
                        None,
                        TIMEOUT,
                    )
                    .await
                    .unwrap();
                assert_eq!(ids, [id; 3]);
            }
        };
        tokio::join!(work(1), work(2));
        assert!(service.idle());
    }

    #[tokio::test]
    async fn real_python_timeout_cancel_crash_and_restart() {
        let path = std::fs::canonicalize(
            std::env::var_os("NAIWA_M1_PYTHON_FIXTURE")
                .expect("set packaged fixture path in Windows suite"),
        )
        .unwrap();
        let service = Sidecar::default();
        for (mode, expected) in [
            ("--crash-test", Error::Exited),
            ("--oversize-test", Error::Protocol),
            ("--stall-test", Error::Timeout),
        ] {
            let time = if mode == "--stall-test" {
                Duration::from_secs(3)
            } else {
                TIMEOUT
            };
            assert_eq!(
                service
                    .stream_at(&path, 1, "合成", |_| Ok(()), Some(mode), time)
                    .await,
                Err(expected)
            );
        }
        let cancel = async {
            tokio::time::sleep(Duration::from_millis(400)).await;
            service.cancel(1);
        };
        let (result, ()) = tokio::join!(
            service.stream_at(&path, 1, "取消", |_| Ok(()), Some("--stall-test"), TIMEOUT),
            cancel
        );
        assert_eq!(result, Err(Error::Cancelled));
        service
            .stream_at(&path, 1, "重启", |_| Ok(()), None, TIMEOUT)
            .await
            .unwrap();
        assert!(service.idle());
    }
}

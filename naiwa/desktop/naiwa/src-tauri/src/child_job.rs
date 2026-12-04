use crate::error::Error;
use std::{
    ffi::c_void,
    mem::size_of_val,
    os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle},
    ptr::null,
};
use tokio::process::{Child, Command};
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
    SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
};

/// One unnamed, non-inheritable job owned by the host for a fixed sidecar.
pub(crate) async fn spawn(command: &mut Command) -> Result<(Child, OwnedHandle), Error> {
    // SAFETY: null attributes select a non-inheritable handle; no object name
    // or other process can be supplied by the renderer.
    let handle = unsafe { CreateJobObjectW(null(), null()) };
    if handle.is_null() {
        return Err(Error::Io);
    }
    // SAFETY: CreateJobObjectW returned a valid, newly owned handle.
    let job = unsafe { OwnedHandle::from_raw_handle(handle) };
    let mut limits = JOBOBJECT_EXTENDED_LIMIT_INFORMATION::default();
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    // SAFETY: the limit buffer and job handle remain valid through the call.
    let configured = unsafe {
        SetInformationJobObject(
            job.as_raw_handle(),
            JobObjectExtendedLimitInformation,
            std::ptr::from_ref(&limits).cast::<c_void>(),
            size_of_val(&limits) as u32,
        )
    };
    if configured == 0 {
        return Err(Error::Io);
    }
    let mut child = command.spawn()?;
    // Both fixtures wait for the parent handshake before processing requests.
    // Use the handle returned by their own spawn, which cannot be PID-reused.
    if child.raw_handle().is_some_and(|process| {
        // SAFETY: both live handles are held for the duration of this call.
        unsafe { AssignProcessToJobObject(job.as_raw_handle(), process) != 0 }
    }) {
        Ok((child, job))
    } else {
        let _ = child.kill().await;
        let _ = child.wait().await;
        Err(Error::Io)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ipc;
    use serde_json::{json, Value};
    use std::{process::Stdio, time::Duration};
    use windows_sys::Win32::System::JobObjects::IsProcessInJob;

    #[tokio::test]
    async fn closing_job_terminates_the_owned_fixture() {
        let path = std::env::var_os("NAIWA_M1_PYTHON_DIAGNOSTIC")
            .expect("set the separate diagnostic fixture path");
        let mut command = Command::new(path);
        command
            .arg("--stall-test")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .creation_flags(0x0800_0000)
            .kill_on_drop(true);
        let (mut child, job) = spawn(&mut command).await.unwrap();
        let mut membership = 0;
        // SAFETY: these handles are live and the output slot is initialized.
        assert_ne!(
            unsafe {
                IsProcessInJob(
                    child.raw_handle().unwrap(),
                    job.as_raw_handle(),
                    &mut membership,
                )
            },
            0
        );
        assert_ne!(membership, 0);
        let mut stdout = child.stdout.take().unwrap();
        let hello: Value = ipc::read(&mut stdout, 8192).await.unwrap();
        assert_eq!(hello["kind"], "hello");
        let mut stdin = child.stdin.take().unwrap();
        ipc::write(&mut stdin, &json!({"v": 1, "id": 1, "text": "测试"}), 8192)
            .await
            .unwrap();
        drop(stdin);
        assert!(child.try_wait().unwrap().is_none());
        drop(job);
        // Job-close can return zero as the process exit code. Before the
        // 20-second fixture stall expires it must terminate without a reply.
        tokio::time::timeout(Duration::from_secs(3), child.wait())
            .await
            .unwrap()
            .unwrap();
        assert!(matches!(
            ipc::read::<Value>(&mut stdout, 8192).await,
            Err(Error::Exited)
        ));
    }
}

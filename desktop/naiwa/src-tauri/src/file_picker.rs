use crate::error::Error;
use std::{
    ffi::OsString,
    mem::size_of,
    os::windows::ffi::OsStringExt,
    path::{Component, Path, PathBuf, Prefix},
    sync::{Mutex, TryLockError},
};
use tauri::WebviewWindow;
use tokio::sync::oneshot;
use windows_sys::Win32::{
    Foundation::HWND,
    UI::Controls::Dialogs::{
        CommDlgExtendedError, GetOpenFileNameW, OFN_ALLOWMULTISELECT, OFN_DONTADDTORECENT,
        OFN_EXPLORER, OFN_FILEMUSTEXIST, OFN_HIDEREADONLY, OFN_NOCHANGEDIR, OFN_PATHMUSTEXIST,
        OPENFILENAMEW,
    },
};

static PICKER: Mutex<()> = Mutex::new(());

pub(crate) async fn select_files(
    window: WebviewWindow,
    title: &'static str,
    filter: &'static str,
    multi: bool,
) -> Result<Vec<PathBuf>, Error> {
    if window.label() != "main" {
        return Err(Error::Identity);
    }
    let (sender, receiver) = oneshot::channel();
    let owner = window.clone();
    window
        .run_on_main_thread(move || {
            let result = owner
                .hwnd()
                .map_err(|_| Error::Io)
                .and_then(|hwnd| pick_files(hwnd.0, title, filter, multi));
            let _ = sender.send(result);
        })
        .map_err(|_| Error::Io)?;
    receiver.await.map_err(|_| Error::Io)?
}

pub(crate) fn pick_files(
    parent: HWND,
    title: &str,
    filter: &str,
    multi: bool,
) -> Result<Vec<PathBuf>, Error> {
    let _gate = PICKER.try_lock().map_err(|error| match error {
        TryLockError::WouldBlock => Error::Busy,
        TryLockError::Poisoned(_) => Error::Io,
    })?;
    if parent.is_null() {
        return Err(Error::Identity);
    }
    let title: Vec<u16> = title.encode_utf16().chain([0]).collect();
    let filter: Vec<u16> = filter.encode_utf16().chain([0]).collect();
    let mut selection = vec![0; 32_768];
    let mut flags = OFN_EXPLORER
        | OFN_FILEMUSTEXIST
        | OFN_PATHMUSTEXIST
        | OFN_NOCHANGEDIR
        | OFN_HIDEREADONLY
        | OFN_DONTADDTORECENT;
    if multi {
        flags |= OFN_ALLOWMULTISELECT;
    }
    let mut request = OPENFILENAMEW {
        lStructSize: size_of::<OPENFILENAMEW>() as u32,
        hwndOwner: parent,
        lpstrFilter: filter.as_ptr(),
        nFilterIndex: 1,
        lpstrFile: selection.as_mut_ptr(),
        nMaxFile: selection.len() as u32,
        lpstrTitle: title.as_ptr(),
        Flags: flags,
        ..Default::default()
    };
    // SAFETY: the owned window handle and nul-terminated strings and writable
    // selection buffer live for the entire modal call. No callbacks are used.
    if unsafe { GetOpenFileNameW(&mut request) } == 0 {
        // SAFETY: reads the calling thread's common-dialog error state.
        return if unsafe { CommDlgExtendedError() } == 0 {
            Ok(Vec::new())
        } else {
            Err(Error::Io)
        };
    }
    decode_selection(&selection, multi)
}

fn decode_selection(selection: &[u16], multi: bool) -> Result<Vec<PathBuf>, Error> {
    let mut fields = selection
        .split(|unit| *unit == 0)
        .take_while(|field| !field.is_empty())
        .map(|field| PathBuf::from(OsString::from_wide(field)));
    let first = fields.next().ok_or(Error::Io)?;
    if !first.is_absolute() {
        return Err(Error::BadInput);
    }
    let mut fields = fields.peekable();
    if !multi || fields.peek().is_none() {
        return Ok(vec![first]);
    }
    fields
        .map(|name| {
            let mut parts = name.components();
            if matches!(parts.next(), Some(Component::Normal(_))) && parts.next().is_none() {
                Ok(first.join(name))
            } else {
                Err(Error::BadInput)
            }
        })
        .collect()
}

pub(crate) fn is_local_path(path: &Path) -> bool {
    let mut parts = path.components();
    matches!(
        parts.next(),
        Some(Component::Prefix(part)) if matches!(part.kind(), Prefix::Disk(_) | Prefix::VerbatimDisk(_))
    ) && matches!(parts.next(), Some(Component::RootDir))
        && path.file_name().is_some()
        && parts.all(|part| {
            matches!(
                part,
                Component::Normal(name) if !name.to_string_lossy().contains(':')
            )
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn selection(value: &str) -> Vec<u16> {
        value.encode_utf16().collect()
    }

    #[test]
    fn decodes_single_and_multiple_windows_picker_results() {
        assert_eq!(
            decode_selection(&selection("C:\\合成\\笔记.txt\0\0"), true).unwrap(),
            [PathBuf::from(r"C:\合成\笔记.txt")]
        );
        assert_eq!(
            decode_selection(&selection("C:\\合成\0甲.txt\0乙.txt\0\0"), true).unwrap(),
            [
                PathBuf::from(r"C:\合成\甲.txt"),
                PathBuf::from(r"C:\合成\乙.txt")
            ]
        );
    }

    #[test]
    fn rejects_invalid_join_segments_and_nonlocal_paths() {
        assert!(decode_selection(&selection("C:\\合成\0..\\bad.txt\0\0"), true).is_err());
        assert!(is_local_path(Path::new(r"C:\合成\甲.txt")));
        assert!(is_local_path(Path::new(r"\\?\C:\合成\甲.txt")));
        assert!(!is_local_path(Path::new(r"\\.\PIPE\selected.txt")));
        assert!(!is_local_path(Path::new(r"\\server\share\selected.txt")));
        assert!(!is_local_path(Path::new(r"C:\合成\甲.txt:stream")));
    }
}

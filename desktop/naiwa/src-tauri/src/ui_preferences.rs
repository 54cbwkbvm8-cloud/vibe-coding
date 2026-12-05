use crate::error::Error;
use serde::{Deserialize, Serialize};
use std::{
    io::{Read, Write},
    path::PathBuf,
    sync::Mutex,
};
use tauri::{AppHandle, Manager};

#[derive(Default)]
pub struct UiPreferences(Mutex<()>);

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Theme {
    Light,
    Dark,
    System,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Emphasis {
    Light,
    Lighter,
    Faint,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Appearance {
    schema_version: u8,
    theme: Theme,
    reduced: bool,
    emphasis: Emphasis,
    font_scale: u8,
}

impl Appearance {
    fn validate(&self) -> Result<(), Error> {
        if self.schema_version != 1 || !matches!(self.font_scale, 90 | 100 | 110 | 120) {
            return Err(Error::BadInput);
        }
        Ok(())
    }
}

pub(crate) fn directory(app: &AppHandle) -> Result<PathBuf, Error> {
    match std::env::var_os("LOCALAPPDATA").map(PathBuf::from) {
        Some(path) if path.is_absolute() => Ok(path.join("NaiwaModern")),
        Some(_) => Err(Error::Io),
        None => app.path().app_local_data_dir().map_err(|_| Error::Io),
    }
}

fn load(path: &std::path::Path) -> Result<Option<Appearance>, Error> {
    let file = match std::fs::File::open(path) {
        Ok(file) => file,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error.into()),
    };
    let mut buffer = Vec::new();
    file.take(2049).read_to_end(&mut buffer)?;
    if buffer.len() > 2048 {
        return Err(Error::UiConfiguration);
    }
    let data: Appearance = serde_json::from_slice(&buffer).map_err(|_| Error::UiConfiguration)?;
    data.validate().map_err(|_| Error::UiConfiguration)?;
    Ok(Some(data))
}

#[tauri::command]
pub async fn appearance_preferences(
    app: AppHandle,
    update: Option<Appearance>,
) -> Result<Option<Appearance>, Error> {
    let folder = directory(&app)?;
    tauri::async_runtime::spawn_blocking(move || {
        let store = app.state::<UiPreferences>();
        let _guard = store.0.lock().map_err(|_| Error::Io)?;
        let path = folder.join("appearance-v1.json");
        let current = load(&path)?;
        if let Some(update) = update {
            update.validate()?;
            std::fs::create_dir_all(&folder)?;
            let mut file = tempfile::NamedTempFile::new_in(&folder)?;
            let bytes = serde_json::to_vec(&update).map_err(|_| Error::UiConfiguration)?;
            file.write_all(&bytes)?;
            file.as_file().sync_all()?;
            file.persist(path).map_err(|_| Error::Io)?;
            Ok(Some(update))
        } else {
            Ok(current)
        }
    })
    .await
    .map_err(|_| Error::Io)?
}

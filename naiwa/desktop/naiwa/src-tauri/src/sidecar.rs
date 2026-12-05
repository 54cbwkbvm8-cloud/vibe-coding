use crate::error::Error;
use std::path::PathBuf;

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
#[path = "m1_sidecar_contract.rs"]
mod m1_sidecar_contract;

use std::path::Path;
use std::process::Command;

use anyhow::{bail, Result};

pub fn push(home: &Path, remote: Option<&str>) -> Result<usize> {
    let Some(remote) = remote else { bail!("no remote: pass --remote or set TALLY_REMOTE") };
    let mut sent = 0;
    for entry in std::fs::read_dir(home)? {
        let path = entry?.path();
        if path.extension().map_or(true, |e| e != "jsonl") {
            continue;
        }
        let status = Command::new("rsync").arg("-az").arg(&path).arg(remote).status()?;
        if !status.success() {
            bail!("rsync failed for {}", path.display());
        }
        sent += 1;
    }
    Ok(sent)
}

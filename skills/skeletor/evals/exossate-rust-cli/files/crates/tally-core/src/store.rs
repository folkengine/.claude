use std::fs;
use std::path::PathBuf;

use crate::{Entry, Invoice};

#[derive(Debug, thiserror::Error)]
pub enum StoreError {
    #[error("cannot read {0}: {1}")]
    Read(PathBuf, std::io::Error),
    #[error("cannot write {0}: {1}")]
    Write(PathBuf, std::io::Error),
    #[error("line {0} is not valid: {1}")]
    Parse(usize, serde_json::Error),
}

/// Where entries and invoices are kept.
pub trait Store {
    fn entries(&self) -> Result<Vec<Entry>, StoreError>;
    fn save_entries(&self, entries: &[Entry]) -> Result<(), StoreError>;
    fn invoices(&self) -> Result<Vec<Invoice>, StoreError>;
    fn save_invoices(&self, invoices: &[Invoice]) -> Result<(), StoreError>;
}

/// One JSON object per line under a folder.
pub struct FileStore {
    root: PathBuf,
}

impl FileStore {
    pub fn new(root: impl Into<PathBuf>) -> Self {
        Self { root: root.into() }
    }

    fn read<T: serde::de::DeserializeOwned>(&self, name: &str) -> Result<Vec<T>, StoreError> {
        let path = self.root.join(name);
        if !path.exists() {
            return Ok(Vec::new());
        }
        let text = fs::read_to_string(&path).map_err(|e| StoreError::Read(path, e))?;
        text.lines()
            .enumerate()
            .filter(|(_, l)| !l.trim().is_empty() && !l.starts_with('#'))
            .map(|(n, l)| serde_json::from_str(l).map_err(|e| StoreError::Parse(n + 1, e)))
            .collect()
    }

    fn write<T: serde::Serialize>(&self, name: &str, rows: &[T]) -> Result<(), StoreError> {
        let path = self.root.join(name);
        let tmp = path.with_extension("tmp");
        let body: String = rows
            .iter()
            .map(|r| serde_json::to_string(r).expect("rows serialise") + "\n")
            .collect();
        fs::create_dir_all(&self.root).map_err(|e| StoreError::Write(self.root.clone(), e))?;
        fs::write(&tmp, body).map_err(|e| StoreError::Write(tmp.clone(), e))?;
        fs::rename(&tmp, &path).map_err(|e| StoreError::Write(path, e))
    }
}

impl Store for FileStore {
    fn entries(&self) -> Result<Vec<Entry>, StoreError> {
        self.read("entries.jsonl")
    }
    fn save_entries(&self, entries: &[Entry]) -> Result<(), StoreError> {
        self.write("entries.jsonl", entries)
    }
    fn invoices(&self) -> Result<Vec<Invoice>, StoreError> {
        self.read("invoices.jsonl")
    }
    fn save_invoices(&self, invoices: &[Invoice]) -> Result<(), StoreError> {
        self.write("invoices.jsonl", invoices)
    }
}

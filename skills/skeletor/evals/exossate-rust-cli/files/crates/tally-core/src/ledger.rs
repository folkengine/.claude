use std::collections::BTreeMap;

use chrono::{DateTime, Duration, Utc};
use serde::{Deserialize, Serialize};

use crate::{Store, StoreError};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Entry {
    pub client: String,
    pub note: Option<String>,
    pub start: DateTime<Utc>,
    pub end: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Report {
    pub total_minutes: i64,
    pub by_client: BTreeMap<String, i64>,
}

pub struct Ledger<S: Store> {
    store: S,
}

impl<S: Store> Ledger<S> {
    pub fn new(store: S) -> Self {
        Self { store }
    }

    /// Start the clock. A running entry is stopped first.
    pub fn start(&self, client: &str, note: Option<String>, now: DateTime<Utc>) -> Result<Entry, StoreError> {
        let mut all = self.store.entries()?;
        for e in all.iter_mut().filter(|e| e.end.is_none()) {
            e.end = Some(now);
        }
        let entry = Entry { client: client.trim().to_lowercase(), note, start: now, end: None };
        all.push(entry.clone());
        self.store.save_entries(&all)?;
        Ok(entry)
    }

    pub fn stop(&self, now: DateTime<Utc>) -> Result<Option<Entry>, StoreError> {
        let mut all = self.store.entries()?;
        let Some(open) = all.iter_mut().rev().find(|e| e.end.is_none()) else {
            return Ok(None);
        };
        open.end = Some(now);
        let done = open.clone();
        all.retain(|e| e.end.map_or(true, |end| end - e.start >= Duration::seconds(30)));
        self.store.save_entries(&all)?;
        Ok(Some(done))
    }

    pub fn report(&self, client: Option<&str>, now: DateTime<Utc>) -> Result<Report, StoreError> {
        let mut by_client: BTreeMap<String, i64> = BTreeMap::new();
        for e in self.store.entries()? {
            if client.map_or(false, |c| !e.client.eq_ignore_ascii_case(c)) {
                continue;
            }
            let minutes = (e.end.unwrap_or(now) - e.start).num_minutes();
            let rounded = (minutes + 14) / 15 * 15;
            *by_client.entry(e.client).or_default() += rounded;
        }
        Ok(Report { total_minutes: by_client.values().sum(), by_client })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::FileStore;

    #[test]
    fn rounds_up_to_the_quarter_hour() {
        let dir = std::env::temp_dir().join(format!("tally-{}", std::process::id()));
        let ledger = Ledger::new(FileStore::new(&dir));
        let t0 = Utc::now();
        ledger.start("Acme", None, t0).unwrap();
        ledger.stop(t0 + Duration::minutes(16)).unwrap();
        assert_eq!(ledger.report(None, t0).unwrap().total_minutes, 30);
        std::fs::remove_dir_all(dir).unwrap();
    }
}

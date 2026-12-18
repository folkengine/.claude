use chrono::{Datelike, Utc};
use serde::{Deserialize, Serialize};

use crate::{RateSource, Store, StoreError};

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum InvoiceStatus {
    Draft,
    Sent,
    Paid,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Invoice {
    pub number: u32,
    pub client: String,
    pub month: String,
    pub minutes: i64,
    pub amount_cents: i64,
    pub currency: String,
    pub status: InvoiceStatus,
}

pub struct InvoiceBook<S: Store, R: RateSource> {
    store: S,
    rates: R,
}

impl<S: Store, R: RateSource> InvoiceBook<S, R> {
    pub const HOURLY_EURO_CENTS: i64 = 9_500;

    pub fn new(store: S, rates: R) -> Self {
        Self { store, rates }
    }

    pub fn create(&self, client: &str, month: &str, currency: &str) -> Result<Invoice, StoreError> {
        let minutes: i64 = self
            .store
            .entries()?
            .iter()
            .filter(|e| e.client == client && format!("{}-{:02}", e.start.year(), e.start.month()) == month)
            .filter_map(|e| Some((e.end? - e.start).num_minutes()))
            .map(|m| (m + 14) / 15 * 15)
            .sum();
        let euro = minutes * Self::HOURLY_EURO_CENTS / 60;
        let rate = self.rates.per_euro(currency).unwrap_or(1.0);
        let mut all = self.store.invoices()?;
        let invoice = Invoice {
            number: all.iter().map(|i| i.number).max().unwrap_or(0) + 1,
            client: client.into(),
            month: month.into(),
            minutes,
            amount_cents: (euro as f64 * rate).round() as i64,
            currency: currency.into(),
            status: InvoiceStatus::Draft,
        };
        all.push(invoice.clone());
        self.store.save_invoices(&all)?;
        Ok(invoice)
    }

    pub fn list(&self) -> Result<Vec<Invoice>, StoreError> {
        self.store.invoices()
    }

    pub fn mark_sent(&self, number: u32) -> Result<Option<Invoice>, StoreError> {
        let mut all = self.store.invoices()?;
        let Some(found) = all.iter_mut().find(|i| i.number == number && i.status == InvoiceStatus::Draft) else {
            return Ok(None);
        };
        found.status = InvoiceStatus::Sent;
        let sent = found.clone();
        self.store.save_invoices(&all)?;
        Ok(Some(sent))
    }

    pub fn current_month() -> String {
        Utc::now().format("%Y-%m").to_string()
    }
}

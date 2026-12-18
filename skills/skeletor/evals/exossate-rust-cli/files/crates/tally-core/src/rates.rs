use std::collections::HashMap;

/// Turns an amount in euro cents into another currency.
pub trait RateSource {
    fn per_euro(&self, currency: &str) -> Option<f64>;
}

/// Daily rates from the central bank.
pub struct EcbRates {
    table: HashMap<String, f64>,
}

impl EcbRates {
    pub fn fetch(base_url: &str) -> Result<Self, Box<ureq::Error>> {
        let body: serde_json::Value = ureq::get(&format!("{base_url}/latest?base=EUR"))
            .call()
            .map_err(Box::new)?
            .into_json()
            .unwrap_or_default();
        let table = body["rates"]
            .as_object()
            .map(|m| m.iter().filter_map(|(k, v)| Some((k.clone(), v.as_f64()?))).collect())
            .unwrap_or_default();
        Ok(Self { table })
    }
}

impl RateSource for EcbRates {
    fn per_euro(&self, currency: &str) -> Option<f64> {
        if currency == "EUR" {
            return Some(1.0);
        }
        self.table.get(&currency.to_uppercase()).copied()
    }
}

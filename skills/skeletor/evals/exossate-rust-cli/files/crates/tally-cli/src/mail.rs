use anyhow::{Context, Result};
use lettre::transport::smtp::authentication::Credentials;
use lettre::{Message, SmtpTransport, Transport};
use tally_core::Invoice;

pub fn send_invoice(invoice: &Invoice, to: &str) -> Result<()> {
    let host = std::env::var("TALLY_SMTP_HOST").context("TALLY_SMTP_HOST is not set")?;
    let user = std::env::var("TALLY_SMTP_USER").context("TALLY_SMTP_USER is not set")?;
    let pass = std::env::var("TALLY_SMTP_PASS").context("TALLY_SMTP_PASS is not set")?;
    let body = format!(
        "Invoice {} for {}\n\n{} hours\nTotal: {}.{:02} {}\n",
        invoice.number,
        invoice.month,
        invoice.minutes as f64 / 60.0,
        invoice.amount_cents / 100,
        invoice.amount_cents % 100,
        invoice.currency
    );
    let message = Message::builder()
        .from(user.parse()?)
        .to(to.parse()?)
        .subject(format!("Invoice {}", invoice.number))
        .body(body)?;
    SmtpTransport::relay(&host)?
        .credentials(Credentials::new(user, pass))
        .build()
        .send(&message)?;
    Ok(())
}

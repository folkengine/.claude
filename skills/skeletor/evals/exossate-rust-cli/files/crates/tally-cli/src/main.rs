mod mail;
mod sync;

use std::path::PathBuf;

use anyhow::{bail, Result};
use chrono::Utc;
use clap::{Parser, Subcommand};
use tally_core::{EcbRates, FileStore, InvoiceBook, Ledger};

#[derive(Parser)]
#[command(name = "tally", version, about = "Plain-text time tracking")]
struct Cli {
    /// Folder that holds the data files.
    #[arg(long, env = "TALLY_HOME", default_value = ".tally", global = true)]
    home: PathBuf,
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Start the clock for a client.
    Start {
        client: String,
        #[arg(long)]
        note: Option<String>,
    },
    /// Stop the clock.
    Stop,
    /// Minutes per client.
    Report {
        #[arg(long)]
        client: Option<String>,
        #[arg(long)]
        json: bool,
    },
    /// Make and send invoices.
    #[command(subcommand)]
    Invoice(InvoiceCommand),
    /// Push the data folder to the remote.
    Sync {
        #[arg(long, env = "TALLY_REMOTE")]
        remote: Option<String>,
    },
    /// Rebuild the old index file.
    #[command(hide = true)]
    Reindex,
}

#[derive(Subcommand)]
enum InvoiceCommand {
    New {
        client: String,
        #[arg(long)]
        month: Option<String>,
        #[arg(long, default_value = "EUR")]
        currency: String,
    },
    List,
    Send {
        number: u32,
        #[arg(long, env = "TALLY_MAIL_TO")]
        to: String,
    },
}

const RATES_URL: &str = "https://rates.tally.example/v1";

fn main() -> Result<()> {
    let cli = Cli::parse();
    let store = FileStore::new(&cli.home);
    match cli.command {
        Command::Start { client, note } => {
            let e = Ledger::new(store).start(&client, note, Utc::now())?;
            println!("started {} at {}", e.client, e.start.format("%H:%M"));
        }
        Command::Stop => match Ledger::new(store).stop(Utc::now())? {
            Some(e) => println!("stopped {} after {} min", e.client, (e.end.unwrap() - e.start).num_minutes()),
            None => bail!("nothing is running"),
        },
        Command::Report { client, json } => {
            let report = Ledger::new(store).report(client.as_deref(), Utc::now())?;
            if json {
                println!("{}", serde_json::to_string_pretty(&report)?);
            } else {
                for (client, minutes) in &report.by_client {
                    println!("{client:<20} {:>3}h{:02}", minutes / 60, minutes % 60);
                }
                println!("{:<20} {:>3}h{:02}", "total", report.total_minutes / 60, report.total_minutes % 60);
            }
        }
        Command::Invoice(cmd) => {
            let book = InvoiceBook::new(store, EcbRates::fetch(RATES_URL)?);
            match cmd {
                InvoiceCommand::New { client, month, currency } => {
                    let month = month.unwrap_or_else(InvoiceBook::<FileStore, EcbRates>::current_month);
                    let i = book.create(&client, &month, &currency)?;
                    println!("invoice {} for {}: {}.{:02} {}", i.number, i.client, i.amount_cents / 100, i.amount_cents % 100, i.currency);
                }
                InvoiceCommand::List => {
                    for i in book.list()? {
                        println!("{:>4} {:<20} {} {:?}", i.number, i.client, i.month, i.status);
                    }
                }
                InvoiceCommand::Send { number, to } => match book.mark_sent(number)? {
                    Some(i) => {
                        mail::send_invoice(&i, &to)?;
                        println!("sent invoice {} to {to}", i.number);
                    }
                    None => bail!("no draft invoice {number}"),
                },
            }
        }
        Command::Sync { remote } => {
            let n = sync::push(&cli.home, remote.as_deref())?;
            println!("pushed {n} files");
        }
        Command::Reindex => println!("nothing to do since 0.5"),
    }
    Ok(())
}

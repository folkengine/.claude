# Monthly reconciliation: compares the order export with the bank export.
require "csv"

orders = CSV.read(ARGV[0], headers: true).map { |row| [row["id"], row["total"].to_i] }.to_h
bank = CSV.read(ARGV[1], headers: true).map { |row| [row["ref"], row["amount"].to_i] }.to_h

missing = orders.select { |id, _| !bank.key?(id) }
wrong = orders.select { |id, total| bank.key?(id) && bank[id] != total }

puts "missing: #{missing.size}, wrong amount: #{wrong.size}"

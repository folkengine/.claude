**Don't send `report.md` as it is. Two numbers are wrong, and two statements can't be shown from `sales.csv`.** I did not edit the report.

| Claim in the report | What `sales.csv` shows | Verdict |
|---|---|---|
| Q4 revenue 170,500; Q3 122,000 | 170,500; 122,000 | Correct |
| Growth of 40% | 39.75% | Correct (rounded) |
| 970 orders in Q4 | 970 | Correct |
| Average order 185.77 | 170,500 / 970 = **175.77** | **Wrong** |
| South grew fastest, revenue up 68% | South +67.9% (42,000 to 70,500); north +25% | Correct |
| South is 47% of Q4 revenue | 70,500 / 170,500 = **41.3%** | **Wrong** |
| December was our best month ever | Best of July to December 2026 (68,500). There is no earlier data. | **"Ever" not shown** |
| Faster delivery is the main reason customers came back | The file has only month, region, orders and revenue | **Nothing supports it** |

**Replacement lines**

- The average order was worth **175.77**, down from 179.41 in Q3.
- The south now brings in **41%** of Q4 revenue, up from 34% in Q3.
- December was our best month of the second half of 2026.
- Delete the delivery sentence, unless you have a survey or other source you can cite.

**Be ready for this question:** the average order fell about 2% from Q3. Within each region it did not change (north 200 and south 150 in every month). The overall figure fell because more of the orders now come from the south, where orders are smaller.

**Questions for you before sending**

1. Where does the delivery statement come from? I only looked at the report and the CSV.
2. Do you have sales data from before July 2026? "Best month ever" can stay only if December beats all of it.
3. Are the December figures final? The month has only just ended, so check for late orders or refunds.

**Limits of this check:** it shows whether the report matches `sales.csv`, not whether `sales.csv` matches your sales system. I took Q3 as July to September and Q4 as October to December. The file has one row for each of the two regions in each of the six months.

To recompute the totals yourself, run this in the `board` folder:

```sh
awk -F, 'NR>1{q=(substr($1,6)+0>9)?"Q4":"Q3"; o[q]+=$3; r[q]+=$4; if($2=="south")s[q]+=$4}
END{for(q in r) printf "%s revenue %d, orders %d, average %.2f, south %d (%.1f%%)\n", q, r[q], o[q], r[q]/o[q], s[q], 100*s[q]/r[q]}' sales.csv
```

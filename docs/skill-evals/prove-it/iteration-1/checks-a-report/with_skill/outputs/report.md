**Verdict: NOT PROVEN. Do not send `board/report.md` as it stands.** Two figures are wrong and two claims go further than the data.

**Fix before sending**

| Report says | Problem | Suggested wording |
|---|---|---|
| Average order 185.77 | 170,500 / 970 = **175.77**. It also fell from 179.41 in Q3, and the wrong figure would look like a rise. | "The average order was 175.77, down from 179.41 in Q3." |
| South is 47% of Q4 revenue | 70,500 / 170,500 = **41%** | "The south now brings in 41% of Q4 revenue." |
| December was our best month ever | The data starts in July 2026. | "December was our best month since at least July." |
| Faster delivery is the main reason customers came back | `sales.csv` has nothing on customers or delivery, yet the report names it as its source. | Cite the survey or feedback behind it, or delete the line. |

I have not edited your report.

**Proof contract**

| Claim | Evidence | Result |
|---|---|---|
| Q4 and Q3 revenue | Summed from the rows: 170,500 and 122,000 | Holds |
| Growth 40% | 39.75% | Holds |
| 970 orders | Summed from the rows | Holds |
| Average order 185.77 | 175.77 | **Fails** |
| South grew fastest, 68% | South 42,000 to 70,500 is 67.9%; north grew 25% | Holds for the two regions in the file |
| South is 47% of Q4 | 41.3% | **Fails** |
| December best month ever | 68,500 is the highest of six months | **Not supported** |
| Delivery is why customers return | No source in the data | **Not supported** |
| Data is complete and files are unchanged | 12 rows, six months by two regions, no duplicates; checksums of both files match before and after | Holds |

**Checker found:** a fresh agent, given the request, the contract and copies of the two files but not my results, found the same four problems. They match my own calculations.

**Worth knowing before the meeting**
- The average fell because of the regional mix. Every row is exactly 200 per order in the north and 150 in the south, and more of the orders are now southern.
- North is still the larger region, at about 59% of Q4 revenue.

**Hollow tests:** none; there are no tests, and this project has no check command to run.

**Not checked**
- Whether `sales.csv` is itself right. I did not see the system it came from.
- The identical revenue per order in every row suggests revenue may be orders times a list price. If so, discounts and returns are missing. Ask whoever produced the file.
- Whether December's figures are final.
- The currency, and whether north and south are the only regions.
- Seasonality: there is no Q4 2025 data to compare with.

**Questions for you**
- Where does the customer delivery claim come from?
- Do you have data from before July that would support "best month ever"?

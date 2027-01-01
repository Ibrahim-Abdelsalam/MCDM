---
title: Defence Notes
tags: [defence, assumptions, matching, viva]
updated: 2027-01-01
---

# Defence Notes

## Matching — capacity assumption (2027-01-01)

- **Decision:** each company registers its own capacity (number of places) at registration; capacity is **not derived from `company_size`**.
- **Synthetic generation:** per-company capacity is drawn independently of size from the new `STREAMS["matching"] = 11` stream: **buyers uniform `{2,3,4,5}`**, **suppliers uniform `{1,2,3,4}`**; stored as a `capacity` column on the `Buyers` and `Suppliers` sheets (17 sheets total).
- **Meaning of a place:** maximum number of simultaneous partners (quota `q_b` / `q_s`); `q_b = 3` means the buyer can hold up to 3 suppliers at once; Gale–Shapley models it as 3 identical single-slot copies.
- **Use in final defence:** state that capacity is an input the company registers itself with, not a size-derived rule; the ranges are a documented synthetic assumption (buy-side multi-sourcing 2–5, suppliers serve 1–4 buyers); report sensitivity to capacity ranges if questioned. Link: [[Matching_Replan_Open_Decisions]].

## Related
- [[Matching_Replan_Open_Decisions]]
- [[Agenda_And_Status]]

# Academic Phrasebank, Transitions & Anti-Patterns

Distilled from **879 raw discourse markers (`755` unique)** extracted across all **126 non-ML research PDFs**. Only short functional frames (2–7 words) are included — never copied sentences. Corpus recurrence counts appear in parentheses where ≥ 2.

---

## 1. Opening & Context Framing
- `In this context,` *(7)*
- `Against this background,` *(2)*
- `Despite their rapid growth,`
- `An emerging body of work`
- `In the context of [domain],`
- `play a decisive role in` *(use sparingly)*

## 2. Contrasting & Pivoting to Research Gaps
- `On the other hand,` *(17)* / `On the one hand, ... on the other hand,` *(2)*
- `In contrast,` *(6)* / `On the contrary,` *(5)*
- `However, throughout the existing literature,` *(2)*
- `Despite major developments in [X],` *(2)*
- `However, none of these works consider`
- `However, these studies mostly focus on`
- `Due to the lack of [feature],`
- `Although this provides a simple solution,`
- `to the best of our knowledge,` *(12 — use at most once per paper, backed by the comparative matrix)*

## 3. Thematic Citation Synthesis
- `In line with this,` *(2)*
- `This is consistent with` *(2)*
- `Based on the above discussions,` *(2)*
- `Compared with the existing literature,`
- `Different from the existing literature,`
- `Building on [stream],`
- `Turning to the literature on [topic],`
- `A closely related line of work`

## 4. Framing Purpose & Contributions
- `To address these gaps,` *(2)*
- `Unlike conventional models, this framework` *(2)*
- `In view of this, this paper`
- `To address the shortcomings of existing research,`
- `Our main contributions are summarized as follows:`
- `To bridge this gap, we formulate`
- `The remainder of this paper is organized as follows:` *(3)*

## 5. Mathematical, Assumption & Step Framing
- `Without loss of generality,` *(4)*
- `More specifically,` *(2)*
- `For simplicity, we assume that`
- `Let [S] denote the set of`
- `In preparation, let us define`
- `Now that the weights are calculated,`
- `To improve comprehension, let us`
- `subject to the following constraints:`
- `Given the small number of`

## 6. Causal & Logical Progression
- `To this end,` *(8)*
- `In other words,` *(7)*
- `In this regard,` *(4)* / `In this sense,` *(4)* / `In this respect,` *(3)*
- `In view of this,` *(3)*
- `As a result,` *(2)*
- `Consequently, we can rewrite`
- `For these reasons, in the next section`
- `Overall, the proposed scheme provides`
- `Taken together, these findings`
- `In summary,` *(2)*

## 7. Narrating Tables, Figures & Results
- `It is observed that` *(2)* / `It has been observed that` *(2)*
- `As can be seen in Table [X],` *(2)*
- `As can be seen from Figure [X],`
- `It can be observed from Table [X]`
- `To more intuitively demonstrate`
- `These analyses reveal that`
- `The results are in concurrence with`
- `Table [X] summarizes the comparative performance`

## 8. Hedging & Epistemic Calibration
- `It should be noted that` *(10 — cap at 1× per section)*
- `It is worth noting that` *(9 — cap at 1× per section)*
- `It is important to highlight that` *(5 — prefer direct statement)*
- `It is important to note that` *(4 — prefer direct statement)*
- `A possible explanation for [X] is`
- `which may be due to`
- `We note that`
- `appears to be driven by`
- `within the scope of the tested scenarios`

## 9. Limitations & Future Work
- `The main limitation of this work is` *(2)*
- `consider [X] out of scope`
- `To overcome this limitation,`
- `within the scope of the study,`
- `In response to the above limitations,`
- `Future work includes demonstrating`
- `A natural extension would be to`

---

## 10. Banned / Robotic Anti-Patterns (Observed in Audit & Thesis Feedback)

Replace or delete these patterns whenever drafting or editing:

| Anti-Pattern | Source Flagged | Why Avoid / Better Replacement |
| :--- | :--- | :--- |
| `"This chapter establishes..."` / `"To make the decision problem concrete..."` | Thesis feedback (`CorTeX_Project_Status.md`) | Robotic meta-opener. Open directly with the event, constraint, or result. |
| `"It is X because... It is Y because..."` | Thesis feedback | Mechanical checklist litany. Merge into varied cause–effect prose. |
| `"In today's diverse and fast-paced world"` | `Grad1_Papers/70.pdf` | Empty boilerplate. Start with concrete domain tension or data. |
| `"As we know,"` / `"let's take a look"` / `"rack their brains"` | `Grad1_Papers/59.pdf`, `92.pdf`, `180.pdf` | Too informal for peer-reviewed engineering prose. State directly or cite. |
| Overuse of `"It is worth noting / should be noted / important to note"` | Corpus top-10 overuse (28 hits!) | Filler throat-clearing. Delete the lead-in and keep the substantive clause. |
| `"Similarly, Algorithm X..."` repeated identically | `260.pdf` | Formulaic copy-paste scaffolding. Summarize shared steps once, highlight deltas only. |
| `"First, ... Second, ... Third, ..."` in every paragraph | Thesis feedback & `Grad1_Papers/71.pdf` | Stiff rhythm. Reserve enumerations for formal lists/objectives; use semantic bridges. |
| `"Reference [X] proposed..."` as grammatical subject | `120.pdf` | Awkward style. Use `"Author et al. (Year) proposed..."` or integrate parenthetically. |
| `"novel"` / `"revolutionary"` / `"seamless"` / `"optimal in all cases"` | `120.pdf` & general audit | Uncalibrated hype. State the exact technical difference or metric gain. |
| Unproofread ESL/typos (`"To our acknowledge"`, `"E-commence"`, `"Shapely"`, `"meta-analysis analysis"`, `"this paper address"`, `"equals to"`) | `Grad1_Papers/60.pdf`, `218.pdf`, `143.pdf`, `Rank_Validation_Papers/31.pdf`, `260.pdf`, `297.pdf` | Damages credibility instantly. Always run a final copy-edit pass for articles, subject–verb agreement, and term spelling. |
| Mismatched citation numbers or missing refs | `23.pdf`, `Grad1_Papers/72.pdf` | Fatal thesis/review defect. Verify every `\cite{}` matches the bibliography 1-to-1. |

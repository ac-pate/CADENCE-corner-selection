# COMP 598 A2 Report: Writing-Style Guide

**Most representative:** the ELEC 473 *individual submission* PDF and the ELEC 481 `report.tex` (team-authored, but it shows Achal's LaTeX and results habits). The COEN 432 `.md` files read as AI-generated and were **ignored** for voice. ENGR 290 (team) was used only for tone.

## 1. Student voice: rules and examples

- **Voice.** Methods are written in the **passive** ("was applied", "were estimated", "was used"). In the team .tex, design decisions and surprises use **"we"** ("we settled on", "we quickly discovered"). The individual report uses "I" only in asides and the contribution note. For COMP 598, write methods in the passive, design choices with "we", and keep "I" for the contribution or notes section.
- **Sentence length.** Sentences are medium, about 15–25 words. Make the claim, then give the reason ("This occurs because …"). Use the occasional very short answer ("Approximately yes.").
- **Section openings.** Start with what the section does or what was done, never with a hook. Examples: "Stationary accelerometer and gyroscope data were loaded …", "Before designing a controller, we simulated …". For objectives, use the enumerated pattern "The objectives … are threefold. First, … Second, … Third, …".
- **Results.** Point to the figure or table first, then state the reading: "Figure 13 shows …", "As shown in Figure~\ref{…}, …". Follow with an interpretation verb such as *confirms, validates, demonstrates, reveals*. Numbers appear inline with units and `$\sim$` or "approximately" ("$\sim$20\% overshoot", "approximately 1.9 seconds"). Lists of results go in bullet lists, and parameters go in a `booktabs` table introduced with "are summarized in Table~\ref{…}".
- **Hedging.** Hedging is light. Use "approximately" and "suggesting" sparingly. Limitations are stated bluntly and flagged with *However* ("However, a critical limitation is observed …"), then explained mechanistically.
- **Favourite words.** successfully, validates/validating, confirms, demonstrates, critical, essential, fundamental limitation, significant(ly), dramatically, complementary, systematic, "In contrast", "However", "Consequently", "This confirms", "makes sense", "Key Insights".
- **Captions.** Captions run one to three sentences. The first says what is plotted, including colour cues ("INS-only (orange), GPS (green)"). Then an interpretive sentence follows ("The close match validates …", "This confirms …").
- **LaTeX habits.** `\documentclass[12pt, letterpaper]{IEEEtran}`, a custom `titlepage`, and an abstract in `\twocolumn[...]`. Packages: `amsmath, amssymb, graphicx, booktabs, hyperref` (colorlinks), `float` (`[H]`), `siunitx`. Use `\section` with `\subsection` and `\subsubsection`, often named after assignment items ("Guideline 4: …"). Write `align`/`equation` blocks with `\label`, follow each with "where $\theta_1$ and $\theta_2$ denote …", and cite them with `\eqref`. Write `Figure~\ref{}`, use `---` em-dashes, and put key conclusions in `\textbf{}`.
- **Distinctive or informal traits.** Q&A-style subsections ("Is noise Gaussian? Yes, …"), reader-directed "NOTE:" asides, plain metaphors, candid process notes ("After extensive manual tuning, …"), a warm closing line, and future work that names concrete methods.

**Representative phrases (student):**
1. "The linear trend is clearly visible, validating the linear bias model assumption."
2. "Bias introduces systematic errors that accumulate over time during integration"
3. "However, a critical limitation is observed in the heading estimation."
4. "The Kalman filter demonstrates dramatically reduced drift compared to INS-only navigation"
5. "Approximately yes."
6. "NOTE: Please refer to the animation attached in the project submission folder"
7. "This project was both intellectually rewarding and enjoyable"
8. "The objectives of this laboratory are threefold."
9. "However, we quickly discovered that achieving the aggressive design specs"
10. "This behavior makes sense: our low PID gains result in"
11. "the derivative term in a PID controller is a double-edged sword"
12. "This confirms the presence of an integrator in the plant."

## 2. Meriaux vocabulary and structure to borrow

Papers read: arXiv:2512.09495 (MANET coverage), arXiv:2609.23060 (control of MANET deployments), and arXiv:2603.04225 (AMP2026 dataset, for results and limitation tone).

- **Vocabulary.** deployment point $x_d$; pseudo-agent (in 2512.09495 only); valid corner; field of view $F_W(A)$; visibility graph $G(A)$; POCGAGP; agent budget and time budget ($N_{max}$, $T_{max}$); world $W$ and holes; allocate / *deallocation* (one word, spelled "deallocated" in 2609.23060); selection rule; complete coverage; complexity level.
- **Phrase checks.** "without loss of generality" does **not** appear; he writes "no loss of generality". "it is worth noting" does not appear; use "It must be noted that", "It is important to note that", or "Note that". In 2512.09495 he writes "we introduce/present", not "we propose". $S_t$ is not used: the state is $s^t$ and the corner set is $S'$.
- **Structure.** Formal numbered blocks with parenthetical titles: *Definition k (Valid corner)*, *Requirement k (Time Limit $T_{max}$)*, *Assumption k (Mutual visibility)*, *Remark*, then *Lemma/Proposition/Theorem* with a "Proof:" block, often by contradiction. The introduction ends with "We make three contributions." Results open with "First, … Next, … Finally, … Overall, …".
- **Results paragraphs.** These give counts and averages directly ("an average of 3,100 fewer steps"). They point to tables for detail ("See Table 1 for full details"), explain expected results ("This is what we expected, since …"), and flag surprises plainly. Table captions state the convention: "(lower is better; best per column in bold)".
- **Limitations.** These are short and factual. Some are about baselines ("They lack formal coverage guarantees"). Some appear as hedged inference ("This might suggest that …"). Future work points outward ("lays the foundation for future research into …").

**Representative phrases (Meriaux):**
1. "We cast the problem in a computational-geometric framework"
2. "We stress that this entails no loss of generality"
3. "modeled as a fixed pseudo-agent"
4. "The valid corners of an orthogonal world"
5. "It must be noted that"
6. "Assume for a contradiction that"
7. "We make three contributions."
8. "See Table 1 for full details of the results."
9. "This is what we expected, since these rules do not pick points"
10. "These results were surprising to us"
11. "Both algorithms consistently outperform ISDA."
12. "lays the foundation for future research into more unstructured domains"

*(Meriaux quotes were retrieved via an HTML summariser; spot-check against the PDFs before citing verbatim.)*

## 3. Do / don't checklist (grade a draft against these)

1. **Do** write methods in the passive and design choices with "we". Use "I" only in the contribution or notes section.
2. **Do** open each section with what was done or examined. Don't open with a rhetorical hook.
3. **Do** state the objectives as "threefold. First, … Second, … Third, …" or close the introduction with "We make N contributions."
4. **Do** introduce every figure or table before interpreting it ("Figure~\ref{} shows …"), then use *confirms / validates / demonstrates*.
5. **Do** give numbers with units, $\sim$ or "approximately", and a comparison ("X fewer steps than the random baseline").
6. **Do** use `booktabs` tables with the caption above, and state the convention ("higher is better; best in bold").
7. **Do** follow every equation with "where … denote …", and label it for `\eqref`.
8. **Do** use Meriaux notation consistently: $x_d$, $A$, $F_W(A)$, $G(A)$, $N_{max}$, $T_{max}$, $s^t$. Don't introduce $S_t$ or redefine symbols.
9. **Do** frame the problem with numbered *Assumption* and *Requirement* blocks with parenthetical titles. Add a short Proposition and proof only if one is actually proved.
10. **Do** write "no loss of generality", "deallocation", and "It must be noted that". Don't write "without loss of generality" or "it is worth noting" as if they were Meriaux's phrasing.
11. **Do** flag limitations with "However," plus a mechanistic cause. Don't bury them or over-hedge them.
12. **Do** say when a result was expected ("This is what we expected, since …") or surprising.
13. **Do** keep sentences around 15–25 words. Don't use promotional adjectives ("sophisticated", "comprehensive", "robust") without evidence.
14. **Do** write captions as a description, then colour cues, then one interpretive sentence.
15. **Do** allow one or two student touches: a "Note:" aside, a Q&A subsection for assignment questions, or a plain metaphor. Don't use casual phrasing like "pretty fast" and don't leave typos.
16. **Do** end with concrete future work that names methods. Don't use bullet-point conclusions that only restate the abstract.

## 4. Sample paragraph (blended style)

> Table~\ref{tab:corner_vs_random} compares the corner-selection heuristic against the random baseline over [30] seeded worlds per complexity level. Both methods were run with the same agent budget $N_{max}$ and time budget $T_{max}$, so the only difference is how the next deployment point is chosen. Overall, the heuristic achieves complete coverage of $F_W(A)$ in [27] of [30] worlds, compared to [19] for the random baseline, and uses approximately [22]\% fewer steps when both succeed. This is what we expected, since random selection does not favour valid corners, which expose the most unseen area per agent. However, the gap narrows in the smallest worlds, suggesting that the heuristic mainly pays off as world complexity grows.

*(Bracketed values are placeholders. Replace them with real results.)*

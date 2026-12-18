# COMP 598: From Route Planning to Connected Coverage

McGill University | Two-robot route complexity and CADENCE deployment  
**Total:** 100 points | **Suggested format:** teams of 1–2  
*Submission: one PDF report and source code*

## Overview

Robots may need to divide inspection targets and deploy sensing or communication agents in partially observed environments. This assignment investigates two questions: How does dividing polygon-vertex inspections between two robots affect route combinations and the time until both robots return? How can CADENCE choose a useful corner instead of selecting one randomly?

Part I combines route counting with an optimal two-robot mission-completion-time objective. Part II asks you to modify the supplied CADENCE implementation and evaluate your policy. Clearly distinguish what is proved, what is assumed, and what is observed experimentally.

## 1 Part I: Two-robot route complexity [35 points]

Two distinguishable mobile robots, $R_1$ and $R_2$, start at the same depot (distinct from the polygon vertices) and must collectively inspect all $n$ vertices of a polygon. Each polygon vertex must be assigned to exactly one robot and visited exactly once. Each robot may travel directly between any two assigned vertices and must return to the depot after completing its visits. A route leg is a movement between consecutive destinations (including the return to the depot); a robot assigned no vertices stays at the depot and takes zero legs. Assume each robot travels at the same constant speed, with travel time proportional to the Euclidean length of each leg. The visiting order matters; ignore collisions and waiting delays.

Count distinct pairs of ordered robot routes; the robots are labeled, so exchanging their routes generally gives a different assignment. In Question 1.2, both routes are executed simultaneously, and the mission ends when the last robot returns to the depot. You may express counting results using factorials and binomial coefficients.

### 1.1. Unrestricted division.

Consider two robots, $R_1$ and $R_2$, that must collectively visit all $n$ vertices of the polygon. Each vertex must be assigned to exactly one robot, and each robot may visit its assigned vertices in any order. One robot may be assigned no vertices. Determine the total number of distinct pairs of robot routes, accounting for both which robot visits each vertex and the order in which each robot visits its assigned vertices. Express your answer as a function of $n$, justify your derivation, and determine the worst-case asymptotic complexity of exhaustively enumerating all possible route pairs. [17 points]

### 1.2. Optimal two-robot route planning.

The robots may divide the $n$ vertices in any proportion, and their routes need not contain the same number of vertices or route legs. Both robots depart from the same depot and return there when finished. Formulate an optimization problem that simultaneously determines (i) which robot visits each vertex and (ii) the order in which each robot visits its assigned vertices. The objective is to minimize the mission completion time, defined as the time at which the last robot returns to the depot. Clearly specify the decision variables, objective function, and constraints. Discuss the worst-case combinatorial complexity of finding an exact optimal solution by exhaustive search. [18 points]

**Deliverable:** a route-count derivation, a precise two-robot completion-time optimization formulation, and a discussion of exhaustive-search complexity. No implementation or specific polygon instance is required.

## 2 Part II: A corner-selection heuristic for CADENCE [65 points]

CADENCE incrementally deploys agents in an initially unknown, connected, orthogonal 2D world. At time $t$, a central controller has access to the currently observed region $F_t$ and to eligible valid reflex (270°) corners that have been discovered but not assigned to a robot. Let $S_t$ denote this candidate set, and let $x_d$ be the fixed deployment point. Deployments must respect navigability through explored free space, line-of-sight (LOS) network connectivity, and the required coverage-preservation condition. Use the definitions, valid-corner convention, and modeling assumptions in [\[1\]](#reference). A short visual reminder appears in Appendix A.

**Starter code:** <https://github.com/EdwinMeriaux/assignment_598.git>.

**Starting point.** The supplied CADENCE code currently selects the next eligible corner randomly. Your goal is to design and implement a better corner-selection rule. Do not give your algorithm access to any unobserved part of the world during selection, and do not change the definition of an eligible corner.

### 2.1. Design a heuristic.

Propose a deterministic or seeded, reproducible rule for choosing the next corner $c_t \in S_t$. State the information it uses, give a mathematical expression or unambiguous pseudocode for its priority or score, and explain your reasoning. Your policy may consider path length through known free space, visible geometric structure, or an estimate of likely new coverage, but it must not inspect the hidden map. Specify tie-breaking. [15 points]

### 2.2. Implement the heuristic.

Replace the random corner-selection step in the supplied CADENCE implementation with your policy. Preserve the rest of the algorithm unless a change is necessary and clearly documented. Explain where your rule is called, how it computes its inputs, and how to reproduce a run. Keep the original random selection available as a baseline. Supply runnable code and one example execution showing how the selected corner changes as the world is explored. [20 points]

### 2.3. Feasibility and correctness.

Explain how your implementation checks whether a selected corner is reachable via currently known free space, whether agent movement preserves the necessary LOS connectivity and coverage, and how invalid moves or targets are handled. Distinguish target selection from the movement of an agent to that target. State which properties follow from the original CADENCE method and which depend on your code or assumptions; support any stronger guarantee with an argument, or state its limitations. [15 points]

### 2.4. Compare against random selection.

Evaluate your heuristic against the unmodified random corner-selection policy using the same maps, deployment point(s), movement rules, and resource limits. Use at least three distinct orthogonal environments and five fixed random seeds per environment (at least 15 runs per policy). Report completion/success rate, time steps to full coverage, and peak and final numbers of agents. Include at least two plots or tables, discuss variability across random runs, and identify any cases in which your heuristic is not better. [15 points]

**Deliverable:** selection rule/pseudocode, runnable modified code, feasibility discussion, side-by-side random-baseline comparison, and a short interpretation of results. If your simulator checks constraints only at discrete movement steps, state this rather than claiming continuous-time guarantees.

## Submission and grading

Submit (i) a single report PDF (suggested 4–7 pages, excluding appendices), (ii) runnable source code with setup instructions, and (iii) maps and seeds needed to reproduce your experiments. Describe any changes to the provided implementation and cite borrowed code or data.

| Criterion | Points |
| --- | ---: |
| Part I: two-robot route combinations and completion time | 35 |
| Part II: heuristic, implementation, feasibility, evaluation | 65 |
| **Total** | **100** |

## Reference

[1] E. Meriaux et al., “On Mobile Ad Hoc Networks for Coverage of Partially Observable Worlds,” [arXiv:2512.09495](https://arxiv.org/abs/2512.09495), Sections II–IV. <https://arxiv.org/abs/2512.09495>

## Appendix A: POCGAGP and CADENCE at a glance

**What is POCGAGP?** The *Partially Observable Cooperative Guard Art Gallery Problem* asks agents to discover and collectively observe an initially unknown world while retaining a connected communication network. “Partially observable” means that the controller cannot initially see behind walls. “Cooperative” means the agents’ visibility (communication) graph must remain connected. CADENCE addresses this by progressively deploying agents at selected valid reflex corners [\[1\]](#reference).

For a world $W$ and deployed positions $A_t$, including the fixed deployment point $x_d$, the **field of view (FOV)** consists of points connected by an unobstructed line segment to at least one position:

$$
F_t = F_W(A_t \cup \{x_d\}), \qquad F_W(X) = \bigcup_{a\in X}\{p\in W : \overline{ap}\text{ is unobstructed in }W\}.
$$

In the paper’s idealized LOS model, a wall obstructs visibility; a point on the other side of an opaque wall is not visible merely because it is nearby. The **coverage** is the union of all agents’ FOVs, not the sum of their individual visible areas. CADENCE aims for $F_t = W$ and a connected LOS graph while preserving previously established coverage.

![Figure 1. Initial observation and visibility after another deployment in an L-shaped world](cadence-assets/figure-1-visibility-expansion.png)

**Figure 1:** Schematic example of visibility expansion in an L-shaped orthogonal world. Blue-green represents collectively observed free space; gray represents free space still hidden from the controller. The orange point in (a) marks a reflex corner candidate. In (b), an agent placed just inside the corner reveals the formerly hidden passage. This illustration is conceptual, not an exact motion plan or proof of connectivity along the path.

**Why corners?** A reflex corner has a 270° interior angle in an orthogonal free-space region. Such corners often occur where a corridor turns and obscure space behind a wall. CADENCE considers currently visible valid reflex corners according to [\[1\]](#reference); the paper excludes one designated reflex corner per hole. In a numerical implementation, a target on a mathematical boundary may be represented by a nearby interior free-space location or its discrete equivalent, according to the implementation convention.

**What is LOS connectivity?** Construct a graph whose nodes are the fixed deployment point and the deployed agents. Two nodes are joined if they are mutually visible along an unobstructed segment. A connected graph permits communication across several hops, even if every robot cannot directly see the depot. Connectivity and coverage are distinct requirements: seeing all free space does not automatically prove that all agents are connected.

**What does your heuristic change?** Only the choice among eligible, observed corner targets. It does not change the unknown environment, the valid-corner definition, or the requirement that motion and deployment preserve the constraints of the problem. See [\[1\]](#reference) for the formal definitions and CADENCE algorithm.

## Appendix B: Glossary of terms

This glossary explains terminology used in the assignment and Appendix A. The formal mathematical definitions and assumptions are given in [\[1\]](#reference).

**Depot / deployment point**  
The location where robots start their routes. In CADENCE, the fixed deployment point $x_d$ is also included when checking network connectivity and coverage.

**Route leg**  
One segment of a robot’s planned route between consecutive stops. In Part I, a leg is direct travel between two destinations; it does not count the intermediate simulator steps used to traverse that distance.

**Mission completion time**  
The time at which the last robot finishes its route and returns to the depot. For two robots with return times $T_1$ and $T_2$, this is $\max(T_1, T_2)$.

**Orthogonal world**  
A two-dimensional environment whose walls run horizontally or vertically. It can contain obstacles and holes.

**Hole**  
An inaccessible, enclosed region inside the world (for example, an enclosed obstacle), rather than free space that a robot can enter.

**Reflex corner**  
A corner where the interior angle of the free-space region is 270°, as opposed to an ordinary 90° corner. Reflex corners often hide free space around a turn.

**Valid corner**  
A reflex corner that CADENCE permits as a deployment target under the specific convention in [\[1\]](#reference). Not every reflex corner is valid when the world contains holes.

**Shelf**  
An informal geometric term sometimes used for a short ledge, indentation, or side passage extending from a larger open area. It is not a separately defined object in the assigned CADENCE paper; if you use this word in your report, illustrate or define exactly what geometry you mean.

**Partially observable**  
The robots know only what their sensors have revealed so far. A solution must not use a complete map to choose its next corner while pretending the map is unknown.

**Field of view (FOV)**  
All free-space points visible from a robot position by an unobstructed straight line. The network’s field of view is the union of the visible regions of all its agents and the deployment point.

**Coverage**  
The portion of free space currently visible to at least one deployed agent (or the deployment point). Complete coverage means that no free-space region remains unseen.

**Line of sight (LOS)**  
Two positions have line of sight if the straight segment joining them is unobstructed by walls. This idealized visibility relation is used to determine communication links in the assignment.

**Connectivity**  
A network is connected when every agent can reach every other agent through a chain of communication links; direct visibility between every pair is not necessary.

**Candidate set $S_t$**  
The valid corners that are currently visible and available to be chosen at decision time $t$. It does not include corners hidden in unknown space.

**Heuristic**  
A practical rule for choosing an action, such as selecting the nearest eligible corner. A heuristic may improve performance without necessarily guaranteeing the best possible choice.

**Feasibility**  
Whether a proposed target or motion respects all required conditions, including reachable travel through known free space and preservation of connectivity and coverage.

**Baseline**  
A reference method used for comparison. In this assignment, the baseline is the supplied random corner-selection rule.

**Random seed**  
A fixed input used to reproduce a pseudorandom sequence. Comparing policies under the same seeds helps make experiments repeatable.

**Time step**  
One update of the discrete simulator. Multiple robots may move during the same time step; this is distinct from a route leg in Part I.

**Peak agent count**  
The largest number of robots deployed at the same time during a run. Final agent count is the number remaining when the run ends.

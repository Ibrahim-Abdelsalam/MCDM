---
title: Elicit Paper-by-Paper Summaries
tags: [papers, literature, matching, elicit, summaries]
updated: 2026-12-30
source: Elicit export CSV (Problem, Methodology, Results) keyed by PDF Name
status: working-summary-metadata-unverified
---

# Elicit Paper-by-Paper Summaries

> [!WARNING]
> **Citation metadata has not been verified.** These Problem / Methodology / Results summaries were extracted by Elicit from the local PDFs and are keyed only by `PDF Name`. Do **not** use the author/year/venue details embedded in the paper titles for referencing in the thesis until they are checked against the PDFs and [[Paper_Catalog]]. Known items to review before writing: `218` (Elicit says 2026; catalog says 2023), `282` (2026 vs 2023), `95` (author names differ), `297` (2019 vs 2020), `253` (Elicit says MULTIMOORA-style; catalog/NotebookLM says Grey TODIM), and `265` (author typo). These are intentionally left as-is below until the writing/referencing review.

Source file: `Elicit - Paper-by-Paper Matching Studies Problem, Methodology, and Results(1).csv` (32 rows, mapped 1:1 to the 32 PDFs in `08_Papers/`).
Related: [[Paper_Catalog]], [[Literature_Matrix]].

## 9.pdf
**Paper (Elicit label — metadata unverified):** A novel two-stage method for matching the technology suppliers and demanders based on prospect theory and evidence theory under intuitionistic fuzzy environment — Aiping Wu et al. (2020)

- **Problem:** Technology commercialization requires matching that captures uncertain evaluations, psychological gain/loss responses, cooperation intentions, and price acceptability.
- **Methodology:** Under intuitionistic fuzzy information, stage one combines prospect theory and evidence theory to calculate attribute satisfaction and rank cooperation preferences; stage two maximizes price satisfaction subject to those preferences; compares with a single-stage method in a numerical example.
- **Results:** The numerical comparison reports better identification of both parties’ cooperation intentions and higher transaction satisfaction for the two-stage method. Evidence is an illustrative comparison rather than real-market outcome validation.

## 23.pdf
**Paper (Elicit label — metadata unverified):** Framework of Bidirectional Supplier Buyer Matching in Supply Chains Using Blockchain Smart Contracts and Cooperative Game Theory — Zakaria Yahia et al.

- **Problem:** Conventional supplier selection is buyer-led and can neglect supplier choice of buyers, strategic fit, and transparency; this may undermine cost, responsiveness, and resilience.
- **Methodology:** The supplied full text describes a critical literature review and a proposed framework combining bidirectional supplier–buyer evaluation, blockchain smart contracts, and cooperative-game-theoretic mechanisms. The provided material emphasizes a conceptual framework rather than a tested algorithm.
- **Results:** It offers a research and implementation framework; no empirical validation or performance result is reported in the supplied text. Quantitative claims appearing in its background are attributed to cited prior literature and are not treated here as this paper’s own results.

## 32.pdf
**Paper (Elicit label — metadata unverified):** Preserving Buyer-Privacy in Decentralized Supply Chain Marketplaces — Varun Madathil et al.

- **Problem:** Decentralized manufacturing marketplaces need to match buyers and suppliers while concealing sensitive buyer information, such as intellectual property in outsourcing inquiries, and avoiding reliance on a potentially biased intermediary.
- **Methodology:** Defines private interactive matching security in the Universal Composability model; proposes a protocol using a programmable blockchain, anonymous group signatures, and public-key encryption; implements blockchain logic by extending BigChainDB.
- **Results:** The contribution is a formal privacy/correctness definition, protocol, and prototype implementation. The supplied excerpt does not state measured latency, throughput, or formal security proof details, so system-scale performance cannot be assessed here.

## 83.pdf
**Paper (Elicit label — metadata unverified):** Bilateral Matching Decision-Making Method Considering Regret Avoidance in Second-Hand Transactions — Rui Wang, Fujian Jiang, Juan Liang

- **Problem:** Second-hand buyer–seller matching can be distorted by incomplete descriptions, unknown preference weights, and regret-related psychological behavior.
- **Methodology:** Represents price and other seller/buyer attributes using five value forms; builds a bilateral multi-objective decision model incorporating regret avoidance and demonstrates it with a property-trading case.
- **Results:** The case is presented as evidence that the approach can support matching decisions. The supplied summary does not provide quantitative effect sizes or a benchmark comparison, so operational superiority is not established.

## 92.pdf
**Paper (Elicit label — metadata unverified):** Partner Selection for Agents: A Utility Theory Approach — Hyeonae Jang, Eric T. Matson

- **Problem:** Agents in multi-agent systems need to select partners based on their own utility while accounting for potential partners’ benefits, thresholds, and deal-breakers.
- **Methodology:** Extends stable-matching ideas with weighted utility features, perceptual versus actual utility, thresholds/deal-breakers, and Congregation Organizational Paradigm for seeking partners across clusters; illustrates basic and higher-complexity scenarios.
- **Results:** The paper argues the approach supports reciprocal benefit, dynamic cross-cluster search, and avoidance of unacceptable matches. Evidence consists of conceptual development and scenarios; the supplied text does not report quantitative benchmarking.

## 95.pdf
**Paper (Elicit label — metadata unverified):** Explainable Reciprocal Recommender System for Affiliate-Seller Matching: A Two-Stage Deep Learning Approach — Costas Vassilakis et al. (2026)

- **Problem:** Affiliate platforms need scalable reciprocal recommendations that balance relevance with provider-side diversity, popularity bias, and explainability.
- **Methodology:** First learns affiliate/seller embeddings for candidate retrieval; then applies learning-to-rank, diversity-aware reranking and popularity penalties; uses post-hoc SHAP explanations. Evaluation includes a synthetic dataset, baselines/ablations, and a public behavioral dataset.
- **Results:** The paper reports near-1.0 NDCG@10 under controlled synthetic conditions and integrates diversity and explanations; it also notes overfitting, synthetic-data limits, incomplete real-world metadata, and need for further platform-specific validation. Strong synthetic ranking scores should not be treated as demonstrated production performance.

## 105.pdf
**Paper (Elicit label — metadata unverified):** Privacy-Preserving V2V Charge Sharing Coordination using the Hungarian Algorithm — Ahmed Bakr et al.

- **Problem:** Matching EV charging suppliers and demanders can reveal drivers’ locations, travel patterns, and exchanged energy quantities.
- **Methodology:** Uses encrypted location/energy and cost inputs so the matching server learns pairwise matching costs without the protected location or exchanged amount; applies the Hungarian algorithm to minimize total matching cost; assesses security and computation through analysis and simulation.
- **Results:** The authors report optimal matching with privacy protection and negligible computation overhead in simulation. The supplied abstract does not give precise overhead figures or real-world deployment results.

## 116.pdf
**Paper (Elicit label — metadata unverified):** Smart Sales Empower Small Farmers: An Integrated Matching Method between Suppliers and Consumers Based on the Information Axiom — Wei Huang et al. (2022)

- **Problem:** Small, decentralized farms face sales and cross-regional matching difficulties; agricultural goods require matching on perishability-related attributes as well as ordinary commercial attributes.
- **Methodology:** Builds product criteria including freshness, maturity, certification, season, origin, safety, grade, price and logistics distance; combines fuzzy mathematics with the information axiom to quantify information for qualitative/quantitative attributes; optimizes bilateral transaction match degree and tests in a case study.
- **Results:** The case study is reported to verify feasibility and accuracy. Broader claims about empowering farmers are prospective; no population-level impact or field deployment effect is reported in the supplied summary.

## 120.pdf
**Paper (Elicit label — metadata unverified):** Matching Knowledge Suppliers and Demanders on a Digital Platform: A Novel Method — Jing Chang et al.

- **Problem:** Digital knowledge-service platforms operate differently from traditional services, requiring matching that accounts for platform-mediated service and the platform’s network value.
- **Methodology:** Proposes a platform-specific supplier–demander matching approach and a fuzzy multi-attribute decision method to assess network value to the platform provider; illustrates it with a case study.
- **Results:** The case is presented as demonstrating validity and practicality, with anticipated platform efficiency/profit relevance. The supplied material does not report quantitative outcome measures or a live-platform evaluation.

## 122.pdf
**Paper (Elicit label — metadata unverified):** Stable Matching with Contracts for a Dynamic Two-Sided Manufacturing-as-a-Service (MaaS) Marketplace — Deepak Pahwa et al.

- **Problem:** In a dynamic MaaS market, platform allocations may be rejected when participants prefer alternative deals, creating blocking groups and platform bypass.
- **Methodology:** Develops two matching mechanisms for non-strict, incomplete, interdependent preferences over contracts, allowing bilateral negotiation; tests them via simulations of a 3D-printing marketplace.
- **Results:** Stable allocation yields a small social-welfare reduction but substantially better stability; unstable allocations can trigger participant rejection and worse subsequent marketplace performance. Findings are simulation-based and depend on modeled preferences and dynamics.

## 137.pdf
**Paper (Elicit label — metadata unverified):** Bilateral Matching Process and Decision Analysis for QoS-Based Manufacturing Supply Chain Partner Selection — Jing Gao et al.

- **Problem:** Manufacturing supply chains need to choose heterogeneous suppliers and manufacturers using service quality, while conventional unilateral selection may not reflect reciprocal preference or digital transformation.
- **Methodology:** Compares unilateral decision-making, bilateral decision-making, and optimized bilateral decision-making, using quality-of-service (QoS) as a partner-selection factor. The supplied excerpt does not specify the full algorithm or data construction.
- **Results:** The paper reports greater matching completion under QoS-based bilateral decision-making and argues digital transformation improves selection efficiency and stability. Numerical effect sizes and independent validation are not provided in the supplied excerpt.

## 143.pdf
**Paper (Elicit label — metadata unverified):** A two-sided matching model for complex equipment production of military-civilian merging platform with reference effects — Xin Huang et al. (2021)

- **Problem:** Complex-equipment manufacturers and suppliers need mutual matching in a military–civilian integration platform; one-sided or static choice may ignore reciprocal preferences and the decision-makers’ expectations.
- **Methodology:** Builds an indicator system for complex-equipment production; combines DEMATEL and Grey-TOPSIS to weight and rank factors; converts reciprocal preferences into actual and reference-based satisfaction, then formulates a two-sided matching optimization model.
- **Results:** A numerical example walks through the matching procedure and demonstrates feasibility. Evidence is an illustrative model application, not an observed production-platform deployment or measured improvement in operational outcomes.

## 148.pdf
**Paper (Elicit label — metadata unverified):** Matching-game approach for green technology investment strategies in a supply chain under environmental regulations — Li Liu et al. (2021)

- **Problem:** A manufacturer with a limited investment budget must select green technologies from suppliers, while policy makers seek subsidies that encourage investment and sustainable production.
- **Methodology:** Combines a two-sided matching game and Nash-equilibrium analysis for technology selection with a government–manufacturer Stackelberg differential game for subsidy design; tests implications through numerical simulation.
- **Results:** The model yields stable matching; simulations report greater manufacturer profit with technology investment and subsidy than without them. Higher carbon prices increase modeled investment intensity, product greenness, and green demand. Conclusions depend on model assumptions and are not empirical policy-effect estimates.

## 153.pdf
**Paper (Elicit label — metadata unverified):** A Two-Sided Matching Method Based on Multi-stage Dynamic Reference Points — Hong Yu et al.

- **Problem:** Supply-chain matching studies often use a single static evaluation, even though counterpart performance and judgments change over multiple stages.
- **Methodology:** Aggregates multi-stage evaluation information, derives stage-sensitive dynamic reference points using prospect-theory logic, and evaluates gains/losses relative to those points before determining matches.
- **Results:** The paper proposes a decision procedure intended to represent both cross-entity and temporal changes in evaluation. The supplied excerpt does not include a full numerical result or comparative performance estimate.

## 154.pdf
**Paper (Elicit label — metadata unverified):** A digital tool for analyzing effects from regulatory policies on environmental impacts in supply-chains — Shai Fernadez et al.

- **Problem:** Circular reuse/remanufacturing procurement must balance fairness among multiple buyers/suppliers against environmental impacts such as transport, including volume-dependent prices.
- **Methodology:** Builds a demand–supply matching ranking tool that maps declarative fairness/environmental policy statements to procurement rankings; evaluates policy effects through simulations across market scenarios.
- **Results:** Simulations show the tool can compare how regulatory policies affect fairness and environmental impact; proposed extensions include seller reputation and more complex statements. This is a simulation tool assessment, not evidence of realized environmental reductions.

## 160.pdf
**Paper (Elicit label — metadata unverified):** A Real-Time Framework for Matching Prosumers With Minimum Risk in the Cluster of Microgrids — Youngseo Ryu, Hyang-Won Lee

- **Problem:** Renewable generation and demand fluctuate, creating risk that matched microgrid supply will not meet buyer demand.
- **Methodology:** Predicts seller/buyer status and statistical parameters for each time interval using an LSTM-based method; formulates portfolio allocation of seller contributions to buyers to minimize supply–demand mismatch risk; evaluates with surplus-power data from real microgrids.
- **Results:** The authors report reduced mismatch risk and characterize optimal distribution of surplus power. The supplied abstract does not give the size of reduction, dataset scale, or comparison conditions.

## 175.pdf
**Paper (Elicit label — metadata unverified):** A Matching Model for Construction Subcontractor Selection in Engineering Bid Decisions Using Ordinal Priority Approach — Pengcheng Pan et al.

- **Problem:** Contractors must match projects/bids with subcontractors while balancing mutual satisfaction and each party’s fulfillment of its own priorities under uncertain evaluation.
- **Methodology:** Uses the Ordinal Priority Approach (OPA) to derive indicator weights and bilateral preferences, then formulates a two-sided matching model that maximizes overall satisfaction while retaining individual satisfaction considerations; demonstrates with an example.
- **Results:** The example is reported to support feasibility and effectiveness. The supplied description does not provide comparative performance metrics or evidence from live bidding outcomes.

## 180.pdf
**Paper (Elicit label — metadata unverified):** Green technology investment selection with carbon price and competition: One-to-many matching structure — Li Liu et al. (2023)

- **Problem:** Two competing manufacturers must select among multiple supplier technologies with different costs and environmental efficiencies under carbon trading and market competition.
- **Methodology:** Constructs a nonlinear dual-objective model and one-to-many matching mechanism; studies stable solution sets and carbon-price/green-improvement effects; uses Monte Carlo analysis for supplier-side market-risk uncertainty.
- **Results:** The model finds stable matching sets. Higher carbon prices raise product prices, reduce demand, and improve environmental performance; own investment volume is positively associated with price/demand while competitor investment is negatively associated. Investment risk reduces modeled supplier profitability.

## 196.pdf
**Paper (Elicit label — metadata unverified):** A study on two-sided matching game of virtual business partners based on heterogeneous multi-attribute preferences and subject's psychological behavior — Hanjie Xiao (2023)

- **Problem:** Virtual-enterprise partner selection must reconcile heterogeneous attribute formats and the psychological behavior of both sides, rather than optimize one party’s preferences alone.
- **Methodology:** Introduces a heterogeneous multi-attribute preference-language system, models decision-maker psychology, and develops bilateral matching strategies and conditions to balance participant satisfaction.
- **Results:** The paper reports an effective matching formulation with balanced satisfaction. The supplied summary gives no detailed empirical or simulation metrics, so effectiveness is demonstrated at the method/concept level only.

## 207.pdf
**Paper (Elicit label — metadata unverified):** A multi-criteria decision-making approach using bipolar fuzzy numbers for optimizing two-sided matching in technology transfer decisions — Faizan Ahemad et al. (2025)

- **Problem:** Technology supplier–user matching involves uncertain, incomplete, and potentially conflicting expert evaluations and multiple investment priorities.
- **Methodology:** Represents positive and negative membership with bipolar fuzzy numbers; derives objective criterion weights using MEREC; aggregates assessments into satisfaction matrices; formulates a multi-objective 0–1 matching model incorporating brokerage value and mutual benefit.
- **Results:** A real-world-inspired scenario is used to demonstrate applicability, and the authors report robustness/relevance. The supplied abstract does not provide external validation, quantitative comparative results, or sensitivity ranges.

## 211.pdf
**Paper (Elicit label — metadata unverified):** Reverse double auction mechanism: An efficient algorithm for E-commerce platform operations — Qian Chen et al. (2024)

- **Problem:** E-commerce platforms need to clear buyer and seller offers efficiently while meeting individual-rationality and incentive-compatibility constraints.
- **Methodology:** Proposes RDouMech, combining reverse-auction structure, multi-bids, market-clearing and multiple constraints; evaluates it on proprietary data from an online automobile transaction platform against the platform’s human-expert-assisted AI algorithm.
- **Results:** The authors report 19.73% higher transaction revenue and twice the social welfare versus that comparator. The supplied abstract does not provide sample size, uncertainty intervals, or enough implementation detail to assess transportability to other platforms.

## 214.pdf
**Paper (Elicit label — metadata unverified):** An evolutionary analysis of low-carbon technology investment strategies based on the manufacturer-supplier matching game under government regulations — Li Liu et al. (2022)

- **Problem:** Manufacturers and low-carbon technology suppliers must coordinate investments under government rewards and penalties, while matching arrangements and investment behavior evolve over time.
- **Methodology:** Models centralized matching, decentralized matching, and mismatching; represents multi-phase evolution with a Markov chain; solves equilibrium matching and uses numerical simulations to examine subsidy/tax effects on investment and production.
- **Results:** Centralized matching has higher modeled investment utility than decentralized matching and mismatching; manufacturers tend toward low-carbon investment and investment stabilizes over time. Combined subsidies and taxes are modeled as more effective than either policy alone. These are model/simulation results, not field estimates.

## 218.pdf
**Paper (Elicit label — metadata unverified):** A systematic model of stable seller-buyer matching with true preference induction in E-commerce platform — Tai-Guang Gao et al. (2026)

- **Problem:** False or strategically distorted preferences can lower matching efficiency and social welfare on e-commerce platforms and undermine stable outcomes.
- **Methodology:** Designs a multi-agent matching platform and Lower-Bid Ranking (LBR) preference-induction mechanism, then formulates an LBR-based stable matching model (SM-LBR); compares numerical experiments with traditional methods.
- **Results:** Numerical experiments report that SM-LBR encourages preference revelation and produces matching with greater platform social welfare and individual stability advantages than comparison methods. The evidence is computational; real-world strategic behavior and deployment effects remain untested in the supplied account.

## 238.pdf
**Paper (Elicit label — metadata unverified):** A matching method for second-hand goods exchange considering loss aversion of buyer and seller in e-brokerage — Ming-Yang Li et al. (2021)

- **Problem:** E-brokerage exchanges must account for buyer/seller loss aversion, acceptable exchange terms, and platform-level limits on the number of transactions.
- **Methodology:** Represents each party’s attribute expectations with ideal and minimum acceptable levels; derives suggested exchange prices by maximizing perceived value; applies prospect theory to construct perceived-value matrices; optimizes feasible exchange counts and matching under a transaction-threshold constraint.
- **Results:** A numerical example illustrates the proposed matching and pricing process. The source describes practical applicability, but does not report a field trial or quantified platform-performance gain.

## 240.pdf
**Paper (Elicit label — metadata unverified):** Priority-based approach for seller-buyer matching in E-commerce under uncertain preferences — Wentao Kang, Xiao Fu, Shengsheng Xiao

- **Problem:** Congestion in e-commerce, especially used-car matching, delays participants; preferences are uncertain and heterogeneous, and platforms may need to prioritize some participants without sacrificing bilateral outcomes.
- **Methodology:** Uses interval-valued preference information and prospect theory to represent gains/losses; adjusts satisfaction using platform priorities; formulates a stable matching model to maximize bilateral satisfaction under implementability constraints; evaluates through a case study and simulations.
- **Results:** The authors report higher satisfaction, shorter average waiting times, and maintained stability. The supplied text does not state numerical magnitudes or enough design detail to judge generalizability beyond the modeled/case setting.

## 253.pdf
**Paper (Elicit label — metadata unverified):** Bilateral matching for collaborative remanufacturing services based on multi-attribute preferences and mutual interactions — Xiahui Liu et al. (2023)

- **Problem:** Traditional reverse-logistics selection often chooses recyclers for remanufacturers but overlooks reciprocal selection and service synergy between both parties.
- **Methodology:** Combines grey theory, Best-Worst Method, DEMATEL, and MULTIMOORA-style interactive multi-criteria analysis to estimate satisfaction under interdependent attributes and behavioral uncertainty; maximizes both sides’ satisfaction and synergy, solved with linear weighting.
- **Results:** The model produces an optimal service-matching scheme and is proposed as support for service-resource allocation and collaborative remanufacturing. The supplied abstract does not report observed operational outcomes or quantified gains.

## 260.pdf
**Paper (Elicit label — metadata unverified):** Two-phase logistics supply-demand matching decision-making based on Fermatean fuzzy linguistic sets — Qi Yue et al. (2026)

- **Problem:** A dual-ended logistics platform must coordinate shipper–logistics-company matching and logistics-company–capacity-supplier matching despite vague, linguistic evaluations and heterogeneous preferences.
- **Methodology:** Uses Fermatean fuzzy linguistic sets; calculates expectation-versus-actual satisfaction; proposes FFL-CRITIC objective weighting and FFL-RS-GLDS subjective weighting; solves a first-phase many-to-one model and second-phase many-to-many model. The supplied full text describes a case study.
- **Results:** The paper presents a complete two-stage decision framework and reports a case application. The supplied excerpt does not include specific matching outputs or comparative numerical gains; those should not be inferred from method novelty alone.

## 265.pdf
**Paper (Elicit label — metadata unverified):** MBNP: A Multi-bid Protocol for Integrating Matching and Negotiation in Constraint-based Environments — Shun St, Okuhara, Takayuki Ito, Gaozhi Xiao

- **Problem:** Separating partner selection from agreement negotiation can yield poor outcomes and scale poorly in constraint-heavy multi-agent settings.
- **Methodology:** Proposes a decentralized multi-bid protocol that explores potential partners and terms in parallel, using deferred-acceptance-inspired dynamics; evaluates on standard benchmarks against conventional baselines including centralized Munkres.
- **Results:** The authors report better agreement quality (AAU) and coverage (AR), especially as populations grow. The supplied abstract does not state benchmark sizes, effect magnitudes, or real-world deployment evidence.

## 282.pdf
**Paper (Elicit label — metadata unverified):** Using an optimization model to support small sewing companies: a case study in a Brazilian textile cluster — José E. Leão et al. (2026)

- **Problem:** Small sewing firms in a textile cluster need more reliable partner selection and network structure; informal production relationships can harm operations.
- **Methodology:** Develops a stable-matching-based methodological framework and applies it to a denim apparel chain in northeast Brazil to support supplier-network composition.
- **Results:** The case reports a better match from negotiators’ perspectives and argues that supplier recommendations can support demand fulfillment, cost reduction, quality, and collaboration. The supplied abstract provides no numerical effect estimates or external replication.

## 294.pdf
**Paper (Elicit label — metadata unverified):** Bilateral Matching Decision-Making in Property Trading Platform: A Method Considering Intermediary Moral Hazard — Rui Wang, Wenjin Zuo

- **Problem:** Intermediary moral hazard and incomplete descriptions of buyers/sellers can distort property-trading matches and reduce party benefit.
- **Methodology:** Models intermediary moral hazard; represents price and other indicators using five value forms; formulates a lexicographic multi-objective model that minimizes moral hazard while maximizing matching-party benefit; illustrates with a real property-trading case.
- **Results:** The case demonstrates application of the approach. The supplied abstract asserts practical usefulness but gives no quantified improvement or controlled comparison.

## 295.pdf
**Paper (Elicit label — metadata unverified):** Matching of R&D Resources for Complex Products Based on the Two-Sided Matching Theory — Pan Yang et al.

- **Problem:** Complex-product R&D requires allocating resource providers to demanders, where each provider may serve multiple customers.
- **Methodology:** Transforms the one-to-many resource-matching problem into a one-to-one formulation and applies the Gale–Shapley algorithm; illustrates with a practical example.
- **Results:** The example is reported to demonstrate effectiveness and practical value. The supplied description does not provide a benchmark or field-performance metrics.

## 297.pdf
**Paper (Elicit label — metadata unverified):** The Aviation Technology Two-Sided Matching with the Expected Time Based on the Probabilistic Linguistic Preference Relations — Bo Li et al. (2019)

- **Problem:** Aviation-technology matching must account for expected completion time and linguistic preferences that agents may express in different probabilistic formats.
- **Methodology:** Defines time satisfaction degree; transforms probabilistic linguistic preference relations and multiplicative relations into unified preference relations; introduces a consistency index and matching decision procedure.
- **Results:** The supplied text establishes the framework and its intended application to expected-time matching, but is truncated before the full procedure/results; detailed empirical conclusions are therefore unavailable from the provided extract.

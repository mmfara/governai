# GovernAI

**Evidence-grounded AI governance and preliminary regulatory risk assessment**

GovernAI is a research prototype that combines retrieval-augmented generation (RAG), agentic reasoning, structured outputs, automated evidence checks, and human oversight to support the analysis of AI systems against an indexed version of the EU AI Act.

It is designed for AI governance, responsible AI, and AI assurance workflows. It is not a legal compliance determination, certification service, or substitute for independent professional review.

Developed by **Dr. Michael Mayowa Farayola** · [GitHub](https://github.com/mmfara)

## What GovernAI does

- **Regulatory Q&A:** explains, compares, and connects provisions, including contextual follow-up questions.
- **Preliminary risk assessment:** produces structured assessments of a described AI system, potential regulatory classification, identified risks, obligations, mitigation measures, and missing information.
- **Hybrid regulatory retrieval:** combines semantic similarity search in FAISS with targeted retrieval of articles and annexes from the indexed regulatory document.
- **Adaptive evidence expansion:** locates additional provisions cited in provisional answers, retains supporting evidence, and bounds supplemental retrieval.
- **Two-stage verification:** checks provision and page citations deterministically and uses an LLM-based semantic verifier to flag potential grounding, consistency, and applicability issues.
- **Bounded correction and abstention:** attempts to resolve detected issues and communicates unresolved evidence limitations rather than silently presenting unsupported claims as verified.
- **Persistent conversations:** saves conversation snapshots and assessment memory locally in SQLite, with different assessment and Q&A thread identifiers.
- **Human-in-the-loop review:** supports approval, editing with fresh verification, and rejection. Approved assessments can be exported as Markdown, JSON, and a verification audit.
- **Source provenance:** associates answers and assessments with the indexed document version, PDF pages, and document hash.

## Architecture

```mermaid
flowchart TD
    UI["Streamlit interface"] --> Router["Intent router"]
    UI <--> Memory["Version-scoped SQLite<br/>Conversation history and assessment memory"]
    Router --> QA["Regulatory Q&A<br/>Contextual question resolution"]
    Router --> Agent["Assessment agent<br/>LangChain / LangGraph"]
    Router --> Other["Clarification or general assistance"]

    QA --> Retrieve["Hybrid retrieval<br/>Semantic search + targeted sections"]
    Agent --> Retrieve
    Retrieve <--> KB["FAISS and indexed EU AI Act PDF"]
    Retrieve --> Draft["Structured answer or risk assessment"]
    Draft --> Check["Deterministic citation checks<br/>LLM semantic verification"]
    Check --> Decision{"Detected issues?"}
    Decision -->|"Yes, within limits"| Correct["Retrieve missing evidence<br/>and correct"]
    Correct --> Retrieve
    Decision -->|"No, or budget exhausted"| Output["Answer / draft<br/>with verification status and limitations"]
    Output --> UI
    Output -->|"Assessment only"| Review["Human review<br/>Approve, edit and reverify, or reject"]
    Review -->|"Approved"| Reports["Markdown, JSON and verification audit"]
    Review -->|"Rejected"| NoReport["No approved report"]
```

The two generation workflows share regulatory retrieval and verification concepts, but have different input and output contracts. The Q&A workflow uses a bounded draft-and-correct sequence; the risk-assessment workflow uses an agent with tools, structured outputs, and persistent assessment memory.

## Technology stack

| Layer | Technologies |
|---|---|
| Application | Python 3.10; Streamlit |
| LLM integration | OpenAI via LangChain |
| Agent orchestration | LangChain agents and LangGraph |
| Retrieval | FAISS, PyPDFLoader, text splitting, OpenAI embeddings |
| Structured outputs | Pydantic |
| Persistence | SQLite and LangGraph SQLite checkpointer |
| Verification | Deterministic citation checks and LLM-based semantic checks |
| Testing and evaluation | pytest, Python regression evaluation scripts |

## Repository layout

```text
governai/
├── app.py                         # Streamlit application
├── assets/                        # Optional developer photograph
├── src/                           # Backend modules
│   ├── config.py
│   ├── models.py
│   ├── rag.py
│   ├── router.py
│   ├── agent.py
│   ├── regulatory_qa.py
│   ├── verification.py
│   ├── qa_verification.py
│   ├── semantic_verification.py
│   ├── conversation_store.py
│   ├── memory.py
│   ├── review.py
│   └── reporting.py
├── evaluation/
│   ├── evaluate.py
│   ├── test_cases.py
│   ├── evaluate_qa.py
│   └── qa_test_cases.py
├── tests/
├── data/                          # Local regulatory PDF (not committed)
├── vectorstore/                   # Generated locally (not committed)
├── reports/                       # Generated locally (not committed)
├── .env.example
├── .gitignore
└── requirements.txt
```

The local data, generated vectorstore, SQLite databases, report files, and raw evaluation artefacts are excluded from version control by default. Some additional backend and test modules are omitted from this abbreviated tree.

## Installation

The project was developed and tested using Python 3.10 on Windows. Dependency versions are specified in `requirements.txt`; where versions are unpinned, installation may resolve a different dependency set from the environment used for the reported runs.

Clone or download the repository, open a terminal in its root, and create an environment:

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

Copy the example environment file locally (never commit your actual credentials):

```cmd
copy .env.example .env
```

Set your own `OPENAI_API_KEY` in the local `.env` file. Review any additional configuration in `src/config.py` and the example environment file. API calls for embeddings, generation, and verification may incur charges.

### Regulatory knowledge base

The reported development runs used the following locally indexed document:

| Metadata | Value |
|---|---|
| Regulation identifier | Regulation (EU) 2024/1689 |
| Configured document version | 2026-07-27 |
| Filename | `EU_AI_Act_Updated.pdf` |
| PDF pages | 151 |
| Indexed sections | 133 |
| Vectorstore chunks | 543 |
| Source authentication | **Not independently verified** |
| SHA-256 of the development PDF | `1ccd38d1c78482cf2053b70110115adcc5080700acc8bd7bead8cb3579143ccf` |

The EUR-Lex reference point is [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689). The identifier, file version and hash above describe the local development input; they do not establish that the file is authentic, current, or legally authoritative.

Obtain an independently verified, appropriate regulatory source. For the existing configuration, place the expected PDF at `data/EU_AI_Act_Updated.pdf`. If using a different document, update the regulatory version and related configuration, rebuild the index, and rerun evaluation before comparing results. PDF page citations depend on the exact document layout.

Build the vectorstore from the local source:

```cmd
python -m src.rag
```

Only load vectorstores that you generated or obtained from a trusted source. Serialized vectorstore indexes can pose risks if tampered with.

### Start the application

```cmd
python -m streamlit run app.py
```

Open the local address displayed by Streamlit.

## Using GovernAI

### Regulatory Q&A

Enter a regulatory question, such as:

- What should I know about the EU AI Act?
- What is Article 56?
- Compare Articles 53 and 55.
- What is Article 43 all about? What are these procedures?

Inspect the supporting citations, automated verification results, and regulatory provenance. The application preserves conversation context, so follow-up questions may refer to a preceding answer.

### Preliminary risk assessment

Describe the intended purpose, users, affected people, organisational role, decision-making process, and existing safeguards of a hypothetical AI system. For example:

> An organisation uses an AI system purchased from an external vendor to screen applications and rank candidates. Recruiters review the recommendations before making decisions.

Open **Risk Assessment** in the sidebar to inspect the structured draft and verification status. Provide additional confirmed information in the conversation as needed.

Submit the draft for human review. Reviewers may approve, edit and reverify, or reject it. A completed approval enables report export. Approval does not establish legal compliance.

### Persistent conversation history

Saved conversations can be reopened from the sidebar after starting a new conversation or restarting the application. Long-running operations disable navigation while processing. Interrupted requests are not automatically replayed. A reopened pending human review requires a fresh review rather than silently reusing a prior decision.

## Evaluation results

The reported evaluation uses small development and regression datasets. These cases are partly reused from implementation and debugging. They are **not independent held-out benchmarks or a legal expert validation study**. The expected classifications and reference targets reflect the development test specifications; automated verifier passes do not establish legal correctness.

### Intent routing

| Metric | Observed result |
|---|---:|
| Test cases | 10 |
| Expected intent predictions | 10/10 |
| Intent classification accuracy | 100% |

### AI risk assessment

Eight synthetic scenarios span employment, finance, education, customer service, workplace surveillance, social scoring, entertainment, and insufficient information.

| Metric | Observed result |
|---|---:|
| Successful executions | 8/8 |
| Expected risk classifications | 8/8 (100%) |
| Mean expected reference recall | 100% (6 cases with reference targets) |
| Mean initial reference evidence coverage | 90.62% |
| Mean final reference evidence coverage | 96.88% |
| Final obligation retrieval coverage (mean) | 100% (7 scorable cases) |
| Final semantic verification passes | 8/8 |
| Combined verification without detected issues | 7/8 (87.5%) |
| Cases with unresolved evidence issues | 1/8 |
| Cases requiring correction | 3/8 |
| Mean execution latency | 21.48 seconds |
| Total applicability warnings | 17 |

The mean reference evidence coverage improved by **6.25 percentage points** from initial to final verification. The expected classification accuracy did not change during this particular evaluation; do not interpret this run as evidence of improved classification accuracy.

### Regulatory Q&A

Ten regression cases cover broad and concept-based queries, explicit articles, comparisons, invalid provision requests, contextual follow-ups, cross-provision retrieval, lettered articles, and annexes.

| Metric | Observed result |
|---|---:|
| Successful executions | 10/10 |
| Regression passes | 9/10 (90%) |
| Citation evidence coverage (micro) | 34/36 (94.44%) |
| Semantic passes on answerable cases | 9/9 (100%) |
| Mean expected reference recall | 100% |
| Mean supported expected reference recall | 100% |
| Appropriate abstentions | 1/1 |
| Cases requiring correction | 3/10 (30%) |
| Supplemental documents retrieved | 33 |
| Mean latency | 15.94 seconds |
| Median latency | 12.40 seconds |

The failed cross-reference case hit the supplemental retrieval budget and encountered a citation to a chapter section outside the existing article/annex parsing scope. The system retained its unresolved verification warning rather than reporting full verification.

The risk-assessment and Q&A citation coverage measures have different aggregation conventions (mean per assessment versus micro over references), so they should not be averaged into a single score.

### Reproduce the evaluations

Run the existing risk assessment and regulatory Q&A evaluations from the repository root:

```cmd
python -m evaluation.evaluate
python -m evaluation.evaluate_qa
```

The Q&A evaluator supports a smaller smoke run:

```cmd
python -m evaluation.evaluate_qa --limit 2
```

Results are written under `evaluation/results/`. Raw local results are ignored by default; the aggregate metrics above describe observed development runs. Generation, source changes, dependency versions and API model updates may change future results.

Selected offline regression checks:

```cmd
python -m pytest tests/test_updated_verification.py tests/test_evidence_retention.py tests/test_page_extraction.py tests/test_qa_evidence_expansion.py tests/test_conversation_store.py -v
```

Do not assume all legacy test scripts are offline; some exercise live API calls or require interactive human input.

## Limitations and future work

- **Source authenticity and currency:** the development PDF was not independently authenticated. A current authoritative source must be verified before relying on output.
- **Legal interpretation:** provider/deployer roles, applicability, exceptions, transitional provisions, and regulatory requirements may require specialist judgment.
- **Verifier limitations:** provision/page matching and LLM semantic analysis are fallible. Both may miss misleading phrasing, omissions, and incorrect claims; an LLM-based pass is not independent validation.
- **Retrieval limitations:** section-level references and complex cross-provision queries can exceed the parser or bounded retrieval budget.
- **Evaluation scope:** expand the small development datasets with held-out, expert-annotated scenarios and repeat runs across models and document versions.
- **Local prototype security:** SQLite conversations and reports are not application-encrypted or protected by multi-user authentication. Do not enter real patient records, confidential applicant information, or other sensitive production data. The LLM backend processes submitted inputs.
- **Performance:** retrieval expansion and correction increase latency and API usage.
- **Deployment:** production use would require access control, monitoring, data retention safeguards, security review, independent validation, and operational governance.

## Developer

**Dr. Michael Mayowa Farayola**  
Responsible AI · AI Governance · AI Engineering

GovernAI brings together research expertise in trustworthy AI and practical engineering techniques for building, evaluating, and supervising evidence-grounded LLM applications.

[GitHub profile](https://github.com/mmfara)

---

*GovernAI is a research prototype. It does not provide legal advice or legal certification.*

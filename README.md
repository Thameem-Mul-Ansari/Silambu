# SILAMBU · சிலம்பு

**A local AI assistant for cyber patrolling officers investigating scam websites.**

Tamil Nadu Police Hackathon 2026 · **PS2** — Agentic AI for Cyber Patrolling & Digital Intelligence

[What makes it different](#what-makes-silambu-different) · [Quick start](#quick-start) · [Five-minute demo](#five-minute-demo) · [Architecture](#architecture) · [PS2 coverage](#ps2-coverage) · [Demo video](https://drive.google.com/file/d/1G3hve6Gs_EO_5ADbOj-yYUYxm9NevlVF/view) · [Abstract](docs/SILAMBU_PS2_IEEE_Abstract.pdf) · [Prototype folder](https://drive.google.com/drive/folders/1aSzH8gxXWsI0fUrIl4cMBR9zR7-W2TBz)

Two people report different electricity bill websites. Both sites ask them to pay the same UPI ID. An officer reading the complaints separately might miss the connection. SILAMBU puts the two sites on the same street.

![The Today screen pairs a written patrol brief with a street map of related websites](docs/home.png)

**How to read the map.** Each street represents a payment ID. Each building represents a website, and its height reflects the number of complaints. Dotted plots show how many sites may still be missing from a cluster. Green areas mark legitimate sites. The blue line traces the day's patrol route.

## One case, three questions

The sample case follows a fictional electricity provider called Kaveri Power Board. Complaints identify **9 websites** impersonating the provider. The officer needs to know whether other sites are involved and which connections deserve attention first.

| Step | Officer's question | What the sample shows |
| --- | --- | --- |
| **Count** | How many sites might be missing? | The Chao1 estimator uses the number of sites reported once or twice to estimate **14 sites in total**. Five dotted plots appear on the map. |
| **Hunt** | What evidence links another site to this case? | SILAMBU searches public certificate records for similar names. The demo presents **5 additional sites** for review. Each proposed link needs at least two matching clues and an officer's confirmation. |
| **Break** | Which action would affect the reported sites while sparing legitimate ones? | A shared server also hosts legitimate sites. The simulation shows that **2 UPI IDs** cover the payment routes of all 14 sample sites. |

![Break view comparing a simulated payment restriction with the impact on connected websites](docs/break.png)

> [!IMPORTANT]
> These numbers come from synthetic data. An estimate cannot identify a website, and a shared payment ID alone cannot establish fraud. **Break** simulates the effect of an intervention. SILAMBU cannot freeze payments, block websites or send notices.

## What makes SILAMBU different

| Feature | What it does | Where to see it |
| --- | --- | --- |
| **Count, Hunt, Break** | Estimates how many sites nobody has reported, looks for them, then finds the fewest points to act on. Harm to genuine sites counts as a cost. | **Networks** → any network |
| **Scam X-ray** | Sets the suspected page beside the genuine page it copies. Drag the slider to compare them. | **Websites** → a site → **Page** |
| **Trap detector** | Finds hidden text written to mislead AI tools and treats it as a warning sign. | **Page** → **Hidden text** |
| **Scam DNA** | Turns the page structure into a fingerprint. Sites that reuse one design match, even with new names, prices and colours. | **Page**, and the clues shown in **Hunt** |
| **Phone and computer view** | Opens each site both ways. It flags a site that shows the scam only to phones. | **Page** and **Evidence** |
| **Tamil and Tanglish** | Reads complaints the way victims write them, and repairs links such as `site dot com` and `hxxps://`. | **Complaints** |
| **A fair hearing for every site** | Five signs of a genuine site can lower the score. An officer can reject any single reason. | **Websites** → **Reasons** |
| **"Not sure" is an answer** | Unclear cases go to an officer and are not forced into a category. | **Websites** → filter by decision |
| **Accuracy, with the mistakes** | Shows missed scams, false alarms and wrong links. It also hides some complaints and tests whether Count can estimate the real total. | **Accuracy** |
| **Knowledge graph** | Draws complaints, websites, payment IDs, phones and servers as one graph. Choose any two items to see why they are connected, in simple English or Tamil. | **Graph** |
| **Ask SILAMBU** | Answers questions about the cases. The local model chooses which records to look up, then answers from those facts only. | **Ask SILAMBU**, on every page |
| **Regional radar** | Shows which districts report the most, which are rising, and how that changes over time. | **Radar** |
| **AI activity** | Lists every step of the local models: what they read, what they answered and how long it took. | **AI activity** |
| **The patrol map** | Turns payment IDs into streets, websites into buildings and the day's work into a route. | **Today** |

SILAMBU also exports the website list as Excel or CSV, builds an evidence ZIP for each site, and keeps a tamper-evident history of every action.

## Quick start

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and Git. The sample workflow runs with built-in rules, so you can try it before installing any AI models.

```bash
git clone https://github.com/Thameem-Mul-Ansari/Silambu.git
cd Silambu
docker compose up --build
```

Open [localhost:8000](http://localhost:8000) and choose **Patrolling officer**. The **Today** screen should show the brief and patrol map.

All local demo accounts use the password `Silambu@2026`. Use these accounts only with the included sample data.

| Role | Demo account | What to try |
| --- | --- | --- |
| Patrolling officer | `officer@silambu.demo` | Import complaints, inspect evidence, review links and draft a notice. |
| Supervisor | `supervisor@silambu.demo` | Review another officer's draft and adjust scoring rules. |
| Administrator | `admin@silambu.demo` | Manage users and rules, or reset the sample data. |
| Auditor | `viewer@silambu.demo` | Inspect records in read-only mode with victim names and phone numbers hidden. |

To stop the application, run `docker compose down` from the repository root.

## Five-minute demo

1. **Follow the patrol route.** On **Today**, select a stop in the written brief. Find the corresponding buildings on the map. Drag to pan and scroll to zoom.
2. **Review the five leads.** Beside the Kaveri Power Board copies, select **Hunt** → **Start the hunt**. Inspect the evidence for each proposed site before confirming the links.
3. **Compare two plans.** In **Break**, select the sample server `203.0.113.80`. Notice the warning about legitimate sites. Choose **Start again** → **Show the best plan** and compare the two payment IDs with the shared server.
4. **Inspect the evidence.** In **Websites**, open `kpb-bill-pay.example`. Compare the imitation and genuine pages under **Page**. Open **Hidden text** to see the instruction aimed at an AI reader and how SILAMBU flags it.
5. **Import a new batch.** Select **Complaints** → **Use today's sample**. Follow the five steps and check how the new reports change the estimates. You can also upload [the sample workbook](sample_data/ncrp_today.xlsx).
6. **Review a notice.** Confirm a site and draft a notice. Switch to the **Supervisor** account to review it. The person who drafted the notice cannot approve it.
7. **Check changes and mistakes.** Select **Monitoring** → **Check all now** to see a payment ID and a server change. Open **Accuracy** to inspect missed cases alongside correct results.

8. **See the connections.** Open **Graph**, choose two websites and read why they are linked. Select **Ask a follow-up** to continue with the assistant.
9. **See the AI at work.** With Ollama running, open **AI activity** and check the waiting websites. Each answer appears in the list.

To repeat the walkthrough, sign in as **Administrator** and choose **Settings** → **System** → **Reset sample data**.

## Architecture

SILAMBU reads daily exports from the National Cyber Crime Reporting Portal (NCRP). It extracts identifiers from Tamil, English and Tanglish complaints, compares them with earlier cases and presents the evidence behind each recommendation. Two sites can share a server without sharing an operator. Officers can compare payment details, page captures and public certificate records before deciding whether the sites belong together.

![SILAMBU architecture: complaints and public records feed three local AI models, then Scam X-ray, Trap detector and Scam DNA, then Count, Hunt and Break, then the knowledge graph, Ask SILAMBU and the regional radar, and finally officer review](docs/architecture.png)

Complaint data and AI models stay on the police workstation. Only website, DNS and certificate lookups go outside.

<details>
<summary><strong>How a case moves from complaint to notice</strong></summary>

```mermaid
flowchart TD
    A["NCRP complaints · XLSX or CSV"] --> B["Extract identifiers"]
    B --> C["Match earlier complaints"]
    B --> D["Review website evidence"]
    D --> X["Look inside: Scam X-ray, Trap detector, Scam DNA"]
    C --> E["Link cases and explain risk scores"]
    X --> E
    E --> F["Count, Hunt and Break"]
    F --> G{"Officer review"}
    G -->|Confirm| H["Draft notice"]
    G -->|Correct or defer| I["Return to case review"]
    G -->|Reject| J["Record the decision"]
    H --> K["Separate supervisor review"]
```

</details>

| Component | Technology | Responsibility |
| --- | --- | --- |
| Officer interface | React, TypeScript, Vite | Daily brief, interactive map, evidence comparison and decisions |
| Application service | Python, FastAPI, SQLAlchemy | Complaint intake, rule evaluation, permissions and notice workflow |
| Data store | PostgreSQL 18, optional pgvector | Case history, evidence records and similarity search |
| Evidence capture | Playwright | Desktop and mobile views, redirects and page content |
| Network analysis | NetworkX, Chao1 | Map shared identifiers, estimate unseen sites and compare simulated interventions |
| Local inference | Ollama | Run the optional models described below |

### Optional local AI

Each model has a separate job. Install only the models you want to evaluate. The rule engine calculates the risk scores and records the reasons for each flag.

| Model | Purpose | Install command |
| --- | --- | --- |
| Gemma 4 E4B | Extract identifiers and explain findings | `ollama pull gemma4:e4b` |
| Clef-Flash 9B | Evaluate individual red flags against evidence | `ollama pull clef-flash` |
| BGE-M3 | Retrieve complaints with similar wording or meaning | `ollama pull bge-m3` |

With [Ollama](https://ollama.com/) 0.35.1 or later running, open **Settings** → **System** → **Check again**. New imports use the available models. For existing cases, select **Run the AI check again**.

On smaller machines, set `CHAT_MODEL=gemma4:e2b`. On larger machines, set `CHAT_MODEL=gemma4:12b`. Pull the matching model first. If pgvector is unavailable, SILAMBU compares complaints in Python.

## PS2 coverage

<details>
<summary><strong>See all 16 requirements and where to find them</strong></summary>

| PS2 | Requirement | Where to verify it |
| --- | --- | --- |
| (a) | Daily NCRP intake | **Complaints** imports XLSX and CSV files and skips duplicates. |
| (b) | Cyber indicators | **Complaints** extracts URLs, UPI IDs, phone numbers, social handles and other identifiers, including obfuscated links. |
| (c) | Existing intelligence | **Complaints** and **Websites** show prior cases, known legitimate names and shared identifiers. |
| (d) | Website access and screenshots | **Websites → Page** shows mobile and desktop views, redirects, forms and hidden text. |
| (e) | Domain intelligence | **Websites** shows registration, name servers, certificate details and hosting history. |
| (f) | Blacklist checks | **Websites** records list matches and source reliability. |
| (g) | Payment methods and infrastructure | **Websites** connects payment details with the page and server. |
| (h) | Payment risk | **Websites** displays a separate payment score from 0 to 100. |
| (i) | Website red flags | **Settings** includes 44 built-in flags and officer-defined word rules. |
| (j) | Overall risk | **Websites** explains the weighted score, including evidence that lowers risk. |
| (k) | Website and fraud categories | **Websites** supports 21 editable categories and can flag uncertainty. |
| (l) | Human verification | **Case review** lets an officer confirm, correct, reject or defer a finding. |
| (m) | Infrastructure correlation | **Networks** groups related sites for Count, Hunt and Break. |
| (n) | Evidence preservation | **Evidence** includes SHA-256 hashes for screenshots and a ZIP export. |
| (o) | Draft Section 79(3)(b) notices | **Notices** supports drafting, editing, separate approval and Word or PDF export. |
| (p) | Periodic monitoring | **Monitoring** shows previous and current values. The `MONITOR_MINUTES` setting controls the check interval. |

</details>

## Evidence, oversight and limitations

- **Officer control.** Recommendations remain open to correction. A notice requires a confirmed site and approval from a different person. The application does not contact third parties or issue notices.
- **Evidence handling.** Page text is treated as evidence. Hidden instructions aimed at AI systems are flagged for review. Screenshot hashes and a hash-linked history support integrity checks.
- **Access controls.** The application uses role-based permissions, Argon2 password hashing, HTTP-only session cookies and throttling of repeated failed sign-ins.
- **Assistant limits.** The assistant only reads records. It never receives victim names or phone numbers from their own fields, but it can read complaint text. An answer that contains a website, payment ID or phone number missing from the facts is replaced by the facts. Wording can still be wrong, so check the listed facts.
- **Radar limits.** The map is a simplified outline. Counts are not adjusted for population.
- **Estimation limits.** Duplicate complaints, publicity and differences in reporting behaviour can change the estimate. A dotted plot represents uncertainty about the size of a cluster.
- **Evaluation limits.** The Accuracy page measures performance on invented cases. Performance on real complaints, including language-specific error rates, remains unverified.

The demo uses fictional people, brands, payment identifiers and reserved example domains. Keep the demo isolated from real case data. Live collection requires separate authorisation, isolation and testing. Notice templates require legal review before operational use.

## Development

<details>
<summary><strong>Run without building the application image</strong></summary>

Install Python 3.12+, Node.js 22+ and PostgreSQL. You can also run only PostgreSQL in Docker.

From the repository root, use `start.bat` on Windows or `./start.sh` on Linux and macOS.

If you manage PostgreSQL yourself, create a dedicated application user and database. Use the supplied `.env.example` as a template for `backend/.env` and set `DATABASE_URL` to your local connection string. Keep local credentials out of version control.

</details>

<details>
<summary><strong>Run the backend and frontend separately</strong></summary>

If you use the bundled database, start it from the repository root.

```bash
docker compose up -d db
```

In the first terminal, activate your Python virtual environment and start the API.

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

In a second terminal, start the frontend from the repository root.

```bash
cd frontend
npm install
npm run dev
```

Open the [development interface](http://localhost:5173) or the [API documentation](http://localhost:8000/api/docs).

</details>

<details>
<summary><strong>Run the tests</strong></summary>

> [!WARNING]
> The test suite may clear database tables. Verify that the test configuration points to the disposable `silambu_test` database before running it.

From the repository root, create the test database once if it does not already exist.

```bash
createdb silambu_test
cd backend
python -m pytest
```

</details>

### Code guide

| Path | Start here for |
| --- | --- |
| [pipeline.py](backend/app/services/pipeline.py) | Complaint processing and orchestration |
| [rules.py](backend/app/services/rules.py) | Risk criteria and scoring |
| [network.py](backend/app/services/network.py) | Network construction and analysis |
| [knowledge.py](backend/app/services/knowledge.py) | Knowledge graph and explanations |
| [assistant.py](backend/app/services/assistant.py) | Look-ups and answers of Ask SILAMBU |
| [security.py](backend/app/security.py) | Roles and permissions |
| [city.ts](frontend/src/city.ts) | Mapping network data to streets and buildings |
| `CityMap.tsx` | Interactive map rendering |

## Why SILAMBU?

In the Tamil epic *Silappathikaram*, Kannagi breaks open an anklet to reveal the evidence inside. That moment inspired the name **சிலம்பு** and a design choice. When an officer selects a flagged site, they can inspect the complaint, the page capture and the reasons behind the score.

**Team SILAMBU** · Thameem Mul Ansari S · Logasubramani S M · Gayathri R · Sumana M
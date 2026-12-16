
# SynSport

**Find your people. Play your game.**

SynSport is a campus sports coordination platform for UTM students, supporting sports partner matching, activity management, session participation, group communication, and community engagement.

Originally developed as the UTM FitMate and Court Buddy project.

## 1. Project Information

| Item | Details |
|---|---|
| University | Universiti Teknologi Malaysia (UTM) |
| Faculty | Faculty of Computing |
| Course | SCSE2243 – Application Development 1 |
| Section | 01 |
| Semester | Semester I, 2026/2027 |
| Supervisor | Assoc. Prof. Dr. Mohd. Yazid bin Idris |
| Current Phase | Sprint 2 |

## 2. Project Resources

| Resource | Link |
|---|---|
| Live Application | [SynSport](https://synsport.astlora.com/) |
| GitHub Repository | [Source Code](https://github.com/LIUCHANGQING-CS/SynSport) |
| Sprint 1 | [Trello Board](https://trello.com/b/RtW8ufVq/sprint-1) |
| Sprint 2 | [Trello Board](https://trello.com/b/JaH4UuRX/synsport-sprint-2) |

## 3. Team Members and Responsibilities

| Student Name | Matric Number | Role |
|---|---|---|
| Liu Changqing | A24CS4084 | Project Coordinator & Integration |
| Liu Changlin | A24CS4055 | Frontend Developer |
| Li Weiheng | A24CS4050 | Backend Developer |
| Huang Xinyi | A24CS4051 | UI/UX Designer & Testing Coordinator |

### Liu Changqing — Project Coordinator & Integration

- Project planning, requirements and task coordination.
- System architecture and cross-subsystem integration.
- Matching algorithm and integration development.
- Infrastructure, production deployment and maintenance.
- Integration testing, GitHub management and report coordination.

### Liu Changlin — Frontend Developer

- Vue.js and TypeScript development.
- Frontend components and responsive interfaces.
- User interactions and API integration.
- Frontend functional testing and technical documentation.

### Li Weiheng — Backend Developer

- Python and FastAPI development.
- SQLite database design and management.
- API implementation and business logic.
- Data validation, authentication and access control.
- Backend testing and technical documentation.

### Huang Xinyi — UI/UX Designer & Testing Coordinator

- UI/UX design and user interaction workflows.
- Automated test development and execution.
- Functional, API, usability and regression testing.
- Defect reporting, retesting and quality assurance.
- UI/UX and testing documentation.

All members retain their technical responsibilities across the four subsystems, following the original Project Proposal.

## 4. Contributor Identity Mapping

| Student Name | GitHub Username | Git Author Name | Git Author Email |
|---|---|---|---|
| Liu Changqing | LIUCHANGQING-CS / Felix-Liew | Felix Liew / Felix-Liew / LiuChangqing / Liu Changqing | Changqing.se@gmail.com |
| Liu Changlin | liuchanglin0823-cpu | liuchanglin0823-cpu | liuchanglin0823@gmail.com |
| Li Weiheng | bandaodeni | liweiheng | bandaodeni@gmail.com |
| Huang Xinyi | xiiiin0510-0-0 | Huang | xiiiin0510@gmail.com |

### Contributor Identity Notice

- Canonical Contributor ID: `LiuChangqing`
- Matric Number: `A24CS4084`
- Primary GitHub Username: `LIUCHANGQING-CS`
- Git Author Email: `Changqing.se@gmail.com`
- Aliases: `Felix Liew`, `Felix-Liew`, `LiuChangqing`, `Liu Changqing`

All listed aliases refer to the same student. Contributions recorded under these identities should be attributed to Liu Changqing.

Each member must use their own Git author identity when committing changes.

## 5. System Subsystems

| ID | Subsystem | Related Backlog | Planned Sprint |
|---|---|---|---|
| SS01 | User and Fitness Profile | PB01, PB02 | Sprint 1 |
| SS02 | Activity Management | PB03 | Sprint 1 |
| SS03 | Matching and RSVP | PB04, PB05 | Sprint 1–2 |
| SS04 | Chat and Achievement | PB06, PB07, PB08 | Sprint 2–3 |

Subsystem development follows shared frontend, backend, UI/UX, testing and integration responsibilities.

## 6. Sprint Schedule

| Phase | Start Date | End Date | Status |
|---|---|---|---|
| Sprint 1 | 2026-11-16 | 2026-11-29 | Completed |
| Sprint 2 | 2026-12-07 | 2026-12-20 | In Progress |
| Sprint 3 | 2026-12-21 | 2027-01-03 | Planned |
| Integration | 2027-01-04 | 2027-01-10 | Planned |

## 7. Product Backlog

| ID | Product Backlog | Sprint | Priority | Status |
|---|---|---|---|---|
| PB01 | UTM Email Registration & Verification | 1 | 1 | Completed |
| PB02 | Sports Profile & Availability | 1 | 1 | Completed |
| PB03 | Session Creation & Management | 1 | 1 | Completed |
| PB04 | Session Discovery & Filtering | 1 | 1 | Completed |
| PB05 | Matching, RSVP & Waitlist | 2 | 1 | Planned |
| PB06 | Session Group Chat | 2 | 1 | Planned |
| PB07 | Attendance & Participation History | 3 | 2 | Planned |
| PB08 | Achievements, Reliability & Reporting | 3 | 2 | Planned |

## 8. Sprint 2 Development Scope

### PB05 — Matching, RSVP & Waitlist

- Sports partner and session recommendations.
- Compatibility ranking based on preferences, skills and availability.
- Direct joining and participation requests.
- Organizer approval and rejection.
- Participant roster and waitlist management.
- Participation cancellation and notifications.
- Capacity, concurrency and duplicate participation control.
- Authorization and profile privacy.

### PB06 — Session Group Chat

- Session-based group chat.
- Message sending, receiving and history.
- Persistent message storage.
- Organizer announcements and session updates.
- Confirmed participant access control.
- Message validation and authorization.

### Sprint 2 Task Assignment

| Member | Assigned Deliverables |
|---|---|
| Liu Changqing | Requirements, matching algorithm, architecture, integration, deployment and report |
| Liu Changlin | Matching, RSVP, approval, waitlist and chat interfaces |
| Li Weiheng | Participation APIs, database, capacity control, waitlist logic and chat services |
| Huang Xinyi | UI/UX designs, automated tests, test cases, regression tests and defect records |

Detailed requirements, use cases, acceptance criteria and task checklists are maintained in the [Sprint 2 Trello Board](https://trello.com/b/JaH4UuRX/synsport-sprint-2).

### Development Schedule

| Date | Planned Activity |
|---|---|
| 2026-12-15 | Requirements, architecture and design |
| 2026-12-16 | Matching and participation development |
| 2026-12-17 | Approval, roster and waitlist development |
| 2026-12-18 | Group chat development |
| 2026-12-19 | Integration, testing and bug fixes |
| 2026-12-20 | Final testing, deployment and documentation |

Formal Sprint 2 feature implementation was scheduled to begin on 15 December 2026. Earlier repository activity included preparation and project scaffolding.

The nine empty files identified in the 14 December contribution report were development placeholders intended for implementation or removal according to actual requirements.

## 9. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Vue.js, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| Architecture | Three-tier architecture, REST API / JSON |
| Testing | Python-based automated and functional tests |
| Deployment | Docker, Coolify, Linux |
| Collaboration | GitHub, Trello |

## 10. Repository Structure and Ownership

| Path | Responsibility | Primary Owner |
|---|---|---|
| `frontend/` | Frontend application and interfaces | Liu Changlin |
| `backend/` | APIs, database and business logic | Li Weiheng |
| `tests/` | Automated and regression testing | Huang Xinyi |
| `docs/` | Technical and project documentation | All Members |
| `infrastructure/` | Infrastructure and system integration | Liu Changqing |
| `Dockerfile` | Application containerization | Liu Changqing |
| `compose.full.yaml` | Full-stack deployment | Liu Changqing |
| `compose.prod.yaml` | Production deployment | Liu Changqing |
| `.env.full.example` | Environment configuration template | Liu Changqing |
| `README.md` | Project documentation and coordination | Liu Changqing |

Primary ownership defines responsibility rather than exclusive access. Cross-directory contributions are permitted for development, testing, integration and maintenance.

Production credentials, local environment files and user databases must not be committed.

## 11. Contribution Tracking

Individual contributions are tracked through Git author identities, commits, source files, pull requests, Trello activities, testing records and technical documentation.

Each contribution should correspond to an actual development, testing or documentation task.

### Commit Convention

Format: `type(scope): description`

Examples:

- `feat(matching): implement compatibility ranking`
- `feat(rsvp): implement participation requests`
- `feat(chat): implement session group chat`
- `fix(waitlist): prevent duplicate participation`
- `test(rsvp): add capacity and permission tests`
- `test(chat): verify participant access control`
- `docs(testing): update sprint 2 test results`
- `build(docker): update deployment configuration`

### Commit Quality

- Use individual contributor identities.
- Commit meaningful and task-related changes.
- Avoid empty commits and unnecessary placeholder files.
- Maintain traceability between Trello tasks and GitHub contributions.
- Review and test changes before integration.
- Keep credentials and sensitive data outside version control.

## 12. Definition of Done

- Functional requirements and acceptance criteria satisfied.
- Frontend and backend components integrated.
- Relevant functional and automated tests completed.
- Critical defects resolved and retested.
- Source code committed under the correct contributor identity.
- Technical documentation and Trello status updated.
- Deployment verified where applicable.

---

**Current Sprint: Sprint 2**

**Last Updated: 2026-12-16**

**SynSport — Less planning, more playing.**

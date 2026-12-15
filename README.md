
# SynSport

**Find your people. Play your game.**

SynSport is a campus sports coordination platform for UTM students, supporting sports partner matching, activity management, session participation, and group communication.

## 1. Project Information

| Item | Details |
|---|---|
| University | Universiti Teknologi Malaysia (UTM) |
| Faculty | Faculty of Computing |
| Course | SCSE2243 – Application Development 1 |
| Section | 01 |
| Semester | Semester I, 2026/2027 |
| Original Project | UTM FitMate and Court Buddy |
| Project Name | SynSport |
| Supervisor | Assoc. Prof. Dr. Mohd. Yazid bin Idris |
| Current Phase | Sprint 2 |

## 2. Project Resources

- Live Application: https://synsport.astlora.com/
- GitHub: https://github.com/LIUCHANGQING-CS/SynSport
- Sprint 1 Trello: https://trello.com/b/RtW8ufVq/sprint-1

## 3. Team Members and Responsibilities

| Student Name | Matric Number | Role |
|---|---|---|
| Liu Changqing | A24CS4084 | Project Coordinator & Integration |
| Liu Changlin | A24CS4055 | Frontend Developer |
| Li Weiheng | A24CS4050 | Backend Developer |
| Huang Xinyi | A24CS4051 | UI/UX Designer & Testing Coordinator |

### Liu Changqing — Project Coordinator & Integration

- Project planning and task coordination
- System architecture and technical decisions
- Cross-subsystem integration
- Integration and end-to-end testing
- GitHub repository coordination
- Production deployment
- Report integration and final documentation

### Liu Changlin — Frontend Developer

- Vue.js and TypeScript development
- Frontend components and page implementation
- User interaction and responsive layouts
- Frontend API integration
- Frontend functional testing
- Frontend technical documentation

### Li Weiheng — Backend Developer

- Python and FastAPI development
- API design and implementation
- SQLite database design and management
- Business logic and data validation
- Authentication and access control
- Backend testing and technical documentation

### Huang Xinyi — UI/UX Designer & Testing Coordinator

- User interface and experience design
- User workflow and interaction design
- Prototype design support
- Test case preparation
- Functional and usability testing
- Defect reporting and testing documentation

Team members retain their technical responsibilities across all subsystems. Cross-subsystem collaboration is supported for implementation, testing, integration, and maintenance.

## 4. Contributor Identity Mapping

| Student Name | Matric Number | GitHub Username | Git Author Name | Git Author Email |
|---|---|---|---|---|
| Liu Changqing | A24CS4084 | LIUCHANGQING-CS/Felix-Liew | Felix Liew / Felix-Liew / LiuChangqing / Liu Changqing | Changqing.se@gmail.com |
| Liu Changlin | A24CS4055 | liuchanglin0823-cpu | liuchanglin0823-cpu | liuchanglin0823@gmail.com |
| Li Weiheng | A24CS4050 | bandaodeni | bandaodeni | bandaodeni@gmail.com|
| Huang Xinyi | A24CS4051 | xiiiin0510-0-0 | Huang | xiiiin0510@gmail.com |

### Contributor Identity Notice

- Canonical Contributor ID: `LiuChangqing`
- Student Name: Liu Changqing
- Matric Number: A24CS4084
- GitHub Username: `LIUCHANGQING-CS`
- Git Author Email: `Changqing.se@gmail.com`
- Git Author Aliases:
  - `Felix Liew`
  - `Felix-Liew`
  - `LiuChangqing`
  - `Liu Changqing`

All listed aliases refer to the same contributor, LiuChangqing (A24CS4084). Contributions recorded under these identities should be attributed to the same student.

## 5. System Subsystems

| ID | Subsystem | Product Backlog |
|---|---|---|
| SS01 | User and Fitness Profile | PB01, PB02 |
| SS02 | Activity Management | PB03, PB04 |
| SS03 | Matching and RSVP | PB05 |
| SS04 | Chat and Achievement | PB06, PB07, PB08 |

All four subsystems involve shared frontend, backend, UI/UX, testing, and integration responsibilities.

## 6. Official Sprint Schedule

| Phase | Start Date | End Date | Status |
|---|---|---|---|
| Sprint 1 | 2026-11-16 | 2026-11-29 | Completed |
| Sprint 2 | 2026-12-07 | 2026-12-20 | In Progress |
| Sprint 3 | 2026-12-21 | 2027-01-03 | Planned |
| Integration | 2027-01-04 | 2027-01-10 | Planned |

## 7. Product Backlog

### Sprint 1 — Foundation

| ID | Product Backlog | Priority | Status |
|---|---|---|---|
| PB01 | UTM Email Registration & Verification | 1 | Completed |
| PB02 | Sports Profile & Availability | 1 | Completed |
| PB03 | Session Creation & Management | 1 | Completed |
| PB04 | Session Discovery & Filtering | 1 | Completed |

### Sprint 2 — Matching, Participation & Communication

| ID | Product Backlog | Priority | Status |
|---|---|---|---|
| PB05 | Matching, RSVP & Waitlist | 1 | Planned |
| PB06 | Session Group Chat | 1 | Planned |

### Sprint 3 — Attendance & Community Engagement

| ID | Product Backlog | Priority | Status |
|---|---|---|---|
| PB07 | Attendance & Participation History | 2 | Planned |
| PB08 | Achievements, Reliability & Reporting | 2 | Planned |

## 8. Sprint 2 Development Scope

### PB05 — Matching, RSVP & Waitlist

| Task ID | Task |
|---|---|
| PB05-T01 | Sports Partner Matching |
| PB05-T02 | Compatibility Ranking |
| PB05-T03 | Session Join Request |
| PB05-T04 | Participation Approval & Rejection |
| PB05-T05 | Participant Roster Management |
| PB05-T06 | Waitlist Management |
| PB05-T07 | Participation Cancellation |
| PB05-T08 | Capacity & Duplicate Join Validation |
| PB05-T09 | Participation Notifications |

### PB06 — Session Group Chat

| Task ID | Task |
|---|---|
| PB06-T01 | Session Chat Interface |
| PB06-T02 | Message Sending & Receiving |
| PB06-T03 | Message History |
| PB06-T04 | Participant Access Control |
| PB06-T05 | Organizer Announcements |
| PB06-T06 | Message Updates |

## 9. Sprint 2 Task Assignment

| Member | Assigned Responsibilities | Related Backlog |
|---|---|---|
| Liu Changqing | Matching algorithm, participation notifications, system integration, deployment and report coordination | PB05, PB06 |
| Liu Changlin | Matching interface, participation interface, approval interface, waitlist interface and group chat frontend | PB05, PB06 |
| Li Weiheng | Participation APIs, database design, approval logic, waitlist logic, message storage and chat access control | PB05, PB06 |
| Huang Xinyi | UI/UX design, test cases, functional testing, usability testing and defect documentation | PB05, PB06 |

### Sprint 2 Deliverables

| Member | Expected Deliverables |
|---|---|
| Liu Changqing | Matching implementation, integrated system, deployment and Sprint 2 report |
| Liu Changlin | Functional frontend interfaces and API integration |
| Li Weiheng | Functional backend APIs, database structures and business logic |
| Huang Xinyi | UI/UX designs, test cases, test results and defect records |

## 10. Sprint 2 Development Schedule

| Date | Planned Activity |
|---|---|
| 2026-12-15 | Requirements, architecture, database and interface design |
| 2026-12-16 | Matching and participation development |
| 2026-12-17 | Approval, roster and waitlist development |
| 2026-12-18 | Group chat development |
| 2026-12-19 | System integration, testing and bug fixes |
| 2026-12-20 | Final testing, deployment and documentation |

### Development Notice

The official Sprint 2 period is from 7 December to 20 December 2026.

Initial repository preparation and project scaffolding were carried out before formal feature implementation, which is scheduled to begin on 15 December 2026.

The nine empty files identified in the contribution monitoring report dated 14 December 2026 were created as placeholders for upcoming development. These files will be implemented or removed according to actual development requirements.

## 11. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Vue.js, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| Deployment | Docker, Coolify, Linux |
| Version Control | Git, GitHub |
| Project Management | Trello |

## 12. Repository Structure

| Path | Responsibility |
|---|---|
| `frontend/` | Frontend application |
| `frontend/src/` | Frontend source code |
| `frontend/public/` | Public assets |
| `backend/` | Backend application |
| `backend/routers/` | Backend API routes |
| `README.md` | Project documentation |

## 13. Contribution Tracking

Individual contributions are tracked through:

- Git author names and email addresses
- Git commits and changed files
- GitHub branches and pull requests
- Trello task assignments and activity history
- UI/UX designs
- Testing records
- Sprint reports

### Commit Convention

`type(scope): description`

Examples:

- `feat(matching): implement compatibility ranking`
- `feat(rsvp): implement participation requests`
- `feat(chat): implement session group chat`
- `fix(waitlist): prevent duplicate entries`
- `test(rsvp): add participation test cases`
- `docs(sprint2): update functional requirements`

## 14. Definition of Done

- Functional requirements implemented
- Acceptance criteria satisfied
- Relevant tests completed
- Critical defects resolved
- Source code committed
- Documentation updated
- Trello task status updated

---

**Last Updated: 2026-12-14**

**SynSport — Less planning, more playing.**


# BCS515B Project Report Notes

## Project title
RVITM Campus Intelligence Assistant — AI-Powered Campus Facility and Resource Management System

## Problem statement
Students and faculty may need to locate campus facilities, understand available equipment, check facility status and request bookings. A centralized portal with an AI assistant can make verified campus facility information easier to access while allowing authorized administrators to maintain records.

## PEAS
- Performance: accurate answers grounded in approved records, successful booking workflow, low latency, privacy, clear refusals.
- Environment: RVITM students, faculty, administrators, facility records, booking calendar and email service.
- Actuators: display answers, create booking requests, issue notifications, update records (admin only).
- Sensors: user messages, authenticated role, facility database, booking records and admin updates.

## Task environment
Partially observable (the system only knows entered records), multi-agent (students, faculty and admins), sequential (conversation and booking state), dynamic (facility status and bookings change), discrete (records, statuses and time slots), and partly known (rules are coded; real facility facts must be supplied).

## Agent structure
User interface -> FastAPI request handling -> authentication/authorization -> SQLite retrieval/business rules -> OpenAI response generation -> response and notification.

## Safety and ethics
The system minimizes collected information, displays an OpenAI privacy notice, keeps API credentials server-side, prevents users from viewing other users' bookings, refuses unrelated topics, and avoids inventing missing campus facts. Institutional deployment requires approved identity management, HTTPS, access review and data-retention policy.

## Test plan
1. In-scope query about a facility present in the database.
2. In-domain question for a fact missing from the database.
3. Out-of-scope query.
4. Multi-turn follow-up using conversation history.
5. Booking with valid time range.
6. Booking with end time before start time.
7. Overlapping booking request.
8. Admin approval and notification.
9. Student attempting admin-only facility changes.
10. Missing/invalid OpenAI API key and API timeout behavior.

## Note
Replace demo records with verified RVITM data and cite any external sources used to prepare the knowledge base.

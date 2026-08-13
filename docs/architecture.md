# Architecture Proposal

## Goals

The architecture should be:

- local-first
- simple to run
- persistent
- safe against duplicate step execution
- easy to test without Gemini quota
- small enough for the assessment scope

## Proposed stack

Frontend:

- React
- TypeScript
- Vite

Backend:

- FastAPI
- Python

Persistence:

- SQLite for structured application state
- local filesystem for book text and generated images

Gemini:

- official `google-genai` Python SDK
- real Gemini implementation for the application
- fake deterministic implementation for automated tests

## High-level design

```text
Browser
  |
  | HTTP / polling
  v
React frontend
  |
  | REST API
  v
FastAPI backend
  |
  +---- SQLite
  |       users
  |       projects
  |       characters
  |       chapters
  |
  +---- Local filesystem
  |       books/
  |       portraits/
  |       illustrations/
  |
  +---- Gemini client
          |
          +---- Real Gemini implementation
          |
          +---- Fake implementation used by tests
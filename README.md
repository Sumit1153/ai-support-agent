# AI support agent with human approval

Customers chat with an AI agent that can look up their orders and request refunds.
The agent can never approve a refund: a manager does that with one click.

**Built with:** LangGraph, FastAPI, PostgreSQL, Streamlit, Docker

## Run it

1. Install Docker Desktop and open it.
2. In this folder, copy the settings file: `cp .env.example .env` (Windows: `copy .env.example .env`)
3. Run `docker compose up --build`
4. Open http://localhost:8501 (the API docs are at http://localhost:8000/docs)

| Account | Password | Role |
|---|---|---|
| asha@example.com | demo1234 | customer |
| ravi@example.com | demo1234 | customer |
| manager@example.com | demo1234 | manager |

It starts in `demo` mode, which uses keywords and is not AI. For real AI, put a model and
key in `.env` (see the comments there) and run `docker compose up` again.

## Try this

1. Log in as Asha and type `refund order 1, it is damaged`.
2. Log out, log in as the manager and approve it. Look at the **Agent log** tab too.
3. Log in as Asha again and ask `where is order 1`.

## How it works

    Streamlit (ui.py) -> FastAPI (main.py) -> LangGraph (agent.py) -> services.py -> PostgreSQL

- **The rules are in code, not in the prompt.** `services.py` checks the owner, the 7-day limit and duplicates.
- **The AI never chooses the customer.** `user_id` comes from the login, so it cannot open other people's orders.
- **Every tool call is logged** in `agent_steps`.

## Tests

    docker compose exec api python -m pytest
    docker compose exec api python -m eval.run_eval

The tests add some test users to the database. The second command asks 36 questions and
prints how often the model picks a correct first step.
Run it with a real model and write your score here: **__ of 36**.

## Limits

- "Refunded" only changes the order status. No real payment is made.
- The demo passwords are public, so change `app/seed.py` before putting this online.
- There is no limit on login attempts.

"""The API. Open http://localhost:8000/docs to try it."""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import agent, auth, services
from .db import create_tables, pool
from .seed import seed_once


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    create_tables()
    seed_once()
    yield
    pool.close()


app = FastAPI(title="Support agent", lifespan=lifespan)


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class DecisionIn(BaseModel):
    approve: bool


def current_user(authorization: str = Header(default="")) -> dict:
    user = auth.user_from_token(authorization.removeprefix("Bearer "))
    if not user:
        raise HTTPException(401, "Please log in")
    return user


def manager_only(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "manager":
        raise HTTPException(403, "Managers only")
    return user


@app.post("/login")
def login(body: LoginIn):
    result = auth.login(body.email, body.password)
    if not result:
        raise HTTPException(401, "Wrong email or password")
    return result


@app.get("/messages")
def messages(user: dict = Depends(current_user)):
    return services.recent_messages(user["id"], limit=50)


@app.post("/chat")
def chat(body: ChatIn, user: dict = Depends(current_user)):
    try:
        return {"answer": agent.chat(user["id"], body.text)}
    except Exception:
        logging.exception("Agent failed")
        raise HTTPException(502, "The assistant is not available. Check MODEL and the API key.")


@app.get("/refunds")
def refunds(user: dict = Depends(manager_only)):
    return services.list_refunds()


@app.post("/refunds/{request_id}/decision")
def decide(request_id: int, body: DecisionIn, user: dict = Depends(manager_only)):
    result = services.decide_refund(user["id"], request_id, body.approve)
    if "error" in result:
        raise HTTPException(409, result["error"])
    return result


@app.get("/steps")
def steps(user: dict = Depends(manager_only)):
    return services.list_steps()

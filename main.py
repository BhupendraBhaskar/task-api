from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
import os
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from pydantic import BaseModel, Field as PydanticField
from sqlmodel import Field, Session, SQLModel, create_engine, select

# ---------- Settings ----------
SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = "HS256"
TOKEN_MINUTES = 30

# ---------- Database setup ----------

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///tasks.db")

# some providers give "postgres://", but SQLAlchemy needs "postgresql://"
# make sure SQLAlchemy uses the psycopg (v3) driver
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
print("Database in use:", engine.url.get_backend_name())

def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(lifespan=lifespan)


# ---------- Database models ----------
class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    hashed_password: str


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    done: bool = False
    owner_id: int = Field(foreign_key="user.id")


# ---------- Input models ----------
class UserCreate(BaseModel):
    username: str = PydanticField(min_length=3, max_length=50)
    password: str = PydanticField(min_length=8, max_length=100)


class TaskCreate(BaseModel):
    title: str = PydanticField(min_length=1, max_length=100)
    done: bool = False


class TaskUpdate(BaseModel):
    title: str | None = PydanticField(default=None, min_length=1, max_length=100)
    done: bool | None = None


# ---------- Authentication helpers ----------
password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


def create_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], session: SessionDep
) -> User:
    error = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise error
    user = session.get(User, user_id)
    if not user:
        raise error
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_own_task(task_id: int, session: Session, user: User) -> Task:
    task = session.get(Task, task_id)
    if not task or task.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


# ---------- Account routes ----------
@app.post("/register", status_code=201)
def register(data: UserCreate, session: SessionDep):
    existing = session.exec(select(User).where(User.username == data.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")
    user = User(
        username=data.username,
        hashed_password=password_hash.hash(data.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return {"id": user.id, "username": user.username}


@app.post("/login")
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: SessionDep
):
    user = session.exec(select(User).where(User.username == form.username)).first()
    if not user or not password_hash.verify(form.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    return {"access_token": create_token(user.id), "token_type": "bearer"}


# ---------- Task routes (login required) ----------
@app.get("/tasks")
def list_tasks(session: SessionDep, user: CurrentUser):
    return session.exec(select(Task).where(Task.owner_id == user.id)).all()


@app.get("/tasks/{task_id}")
def get_task(task_id: int, session: SessionDep, user: CurrentUser):
    return get_own_task(task_id, session, user)


@app.post("/tasks", status_code=201)
def create_task(data: TaskCreate, session: SessionDep, user: CurrentUser):
    task = Task(title=data.title, done=data.done, owner_id=user.id)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@app.patch("/tasks/{task_id}")
def update_task(
    task_id: int, data: TaskUpdate, session: SessionDep, user: CurrentUser
):
    task = get_own_task(task_id, session, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int, session: SessionDep, user: CurrentUser):
    task = get_own_task(task_id, session, user)
    session.delete(task)
    session.commit()
    return {"message": "Task deleted"}
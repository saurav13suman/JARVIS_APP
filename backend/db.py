# ============================================================
#  JARVIS v2 — Database (SQLite via SQLAlchemy)
# ============================================================

from sqlalchemy import create_engine, Column, Integer, String, Boolean, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timezone
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Task(Base):
    __tablename__ = "tasks"
    id       = Column(Integer, primary_key=True, index=True)
    name     = Column(String, nullable=False)
    category = Column(String, default="work")    # work | personal | health
    priority = Column(String, default="medium")  # high | medium | low
    due_date = Column(String, nullable=True)
    done     = Column(Boolean, default=False)
    created  = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Event(Base):
    __tablename__ = "events"
    id       = Column(Integer, primary_key=True, index=True)
    name     = Column(String, nullable=False)
    date     = Column(String, nullable=False)    # YYYY-MM-DD
    time     = Column(String, nullable=False)    # HH:MM
    duration = Column(String, default="1 hr")
    color    = Column(String, default="")
    created  = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Goal(Base):
    __tablename__ = "goals"
    id      = Column(Integer, primary_key=True, index=True)
    name    = Column(String, nullable=False)
    percent = Column(Integer, default=0)


class Memory(Base):
    __tablename__ = "memories"
    id        = Column(Integer, primary_key=True, index=True)
    agent     = Column(String, nullable=False)
    role      = Column(String, nullable=False)   # user | assistant
    content   = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))


def init_db():
    Base.metadata.create_all(bind=engine)
    # Seed default goals if empty
    db = SessionLocal()
    try:
        if db.query(Goal).count() == 0:
            db.add_all([
                Goal(name="Startup Growth", percent=68),
                Goal(name="Fitness",        percent=45),
                Goal(name="Learn Spanish",  percent=22),
            ])
            db.commit()
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

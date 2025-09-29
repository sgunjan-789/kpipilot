import sqlalchemy
from sqlalchemy.orm import sessionmaker
# We need to import Base here to ensure all models are loaded when we create the tables
from app.models.models import Base 

DATABASE_URL = "sqlite:///./finops.db"

engine = sqlalchemy.create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_db_and_tables():
    """Creates the database and tables using the global engine."""
    Base.metadata.create_all(bind=engine)

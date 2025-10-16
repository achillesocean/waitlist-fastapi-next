from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from typing import AsyncGenerator
from app.core.config import settings
from sqlmodel import SQLModel


load_dotenv()


engine = create_async_engine(settings.SUPABASE_URI, echo=True, future=True, connect_args={"statement_cache_size": 0})

async def create_db_and_tables():
  async with engine.begin() as conn:
    await conn.run_sync(SQLModel.metadata.create_all)

    
# Session dependency
async def get_db() -> AsyncGenerator[AsyncSession, None]:
  async_session = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
  )

  async with async_session() as session:
    yield session

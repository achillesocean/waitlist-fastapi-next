from datetime import datetime
from sqlmodel import SQLModel, Field

class User(SQLModel, table=True):
  id: int = Field(primary_key=True)
  # username: str = Field(unique=True, index=True)
  email: str = Field(unique=True, index=True)
  picture: str = Field()
  created_at: datetime = Field(default=datetime.now())
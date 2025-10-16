from pydantic import BaseModel, EmailStr

class Token(BaseModel):
  access_token: str
  token_type: str

class TokenData(BaseModel):
  username: str | None = None
  # I want to only use email, not username though.
class User(BaseModel):
  username: str
  email: EmailStr

class UserInDB(User):
  pass
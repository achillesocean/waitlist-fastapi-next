from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, UTC
from jose import JWTError, jwt
from typing import Optional

from sqlalchemy import select

from app.db.models.user import User
from app.core.config import settings
from app.db.session import get_db
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# Shared HTTP client for reuse (app-level, but per-request for simplicity; use dependency for true singleton)
async def get_http_client():
    async with httpx.AsyncClient(timeout=10.0) as client:
        yield client

# JWT utils
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
    db: Session = Depends(get_db)  # Type hint as AsyncSession
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Async DB query (fix: replace sync .query() with async execute)
    try:
        result = await db.execute(select(User).filter(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            raise credentials_exception
        return user
    except Exception as e:
        logger.error(f"DB error in get_current_user for {email}: {e}")
        raise credentials_exception

from fastapi import Request
@router.post("/google")
async def google_auth(    
    request: Request,  # Add this to capture raw request
    db: Session = Depends(get_db),
    client: httpx.AsyncClient = Depends(get_http_client)
):
    """
    Exchange code for access token, fetch profile, check/create user, issue JWT.
    """
    # Log raw body first
    body = await request.body()
    logger.info(f"Raw body received: {body}")  # This will show bytes—decode below
    body_str = body.decode('utf-8')
    logger.info(f"Decoded body: {body_str}")
    
    # Manual parse (for debug; use json.loads in prod)
    import json
    try:
        body_json = json.loads(body_str)
        code = body_json.get("code")
        logger.info(f"Extracted code: {code[:20] if code else 'MISSING'}...")
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON body: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON in request")
    
    if not code:
        raise HTTPException(status_code=400, detail="No code in body")
    """
    Exchange code for access token, fetch profile, check/create user, issue JWT.
    """
    # logger.info("code that reached here", code)
    # Exchange code for tokens
    token_url = "https://oauth2.googleapis.com/token"
    payload = {
        "code": code,
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code"
    }

    try:
        token_resp = await client.post(token_url, data=payload)
        token_resp.raise_for_status()  # Raises HTTPError for bad status
        tokens = token_resp.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise HTTPException(status_code=400, detail="Access token not found")
    except httpx.HTTPError as e:
        logger.error(f"Token exchange failed: {e}")
        raise HTTPException(status_code=400, detail="Failed to exchange code for token")
    except Exception as e:
        logger.error(f"Unexpected error in token exchange: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

    # Fetch user info
    userinfo_url = "https://www.googleapis.com/oauth2/v3/userinfo"
    headers = {"Authorization": f"Bearer {access_token}"}

    try:
        userinfo_resp = await client.get(userinfo_url, headers=headers)
        userinfo_resp.raise_for_status()
        userinfo = userinfo_resp.json()
        email = userinfo.get("email")
        picture = userinfo.get("picture")
        if not email:
            raise HTTPException(status_code=400, detail="Email not found")
    except httpx.HTTPError as e:
        logger.error(f"Userinfo fetch failed: {e}")
        raise HTTPException(status_code=400, detail="Failed to fetch user info")
    except Exception as e:
        logger.error(f"Unexpected error in userinfo fetch: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

    # DB ops with transaction safety
    try:
        async with db.begin():
            result = await db.execute(select(User).filter(User.email == email))
            user = result.scalar_one_or_none()
            if user:
                status = "already_registered"
                # Update picture if changed
                if picture and user.picture != picture:
                    user.picture = picture
                    await db.commit()
            else:
                user = User(email=email, picture=picture)
                db.add(user)
                db.commit()
                db.refresh(user)
                status = "registered"

        logger.info(f"User {email} {'registered' if status == 'registered' else 'logged in'}")
    except Exception as e:
        await db.rollback()
        logger.error(f"DB error for user {email}: {e}")
        raise HTTPException(status_code=500, detail="Failed to process user")

    # Generate JWT
    access_token_jwt = create_access_token(data={"sub": user.email})

    return {
        "status": status,
        "email": email,
        "picture": picture,
        "token": access_token_jwt  # For frontend session
    }

@router.get("/me", response_model=dict)
async def read_users_me(current_user: User = Depends(get_current_user)):
    logger.info("Validation endpoint called")
    return {"email": current_user.email, "picture": current_user.picture}
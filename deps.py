from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from db import SessionLocal
from schema import User
from security import verify_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/users/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]


async def get_session() -> AsyncGenerator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(session: SessionDep, token: TokenDep) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = verify_access_token(token)
    if user_id is None:
        raise credentials_exception

    # Validate user_id is a valid integer
    try:
        user_id = int(user_id)
    except (TypeError, ValueError) as err:
        raise credentials_exception from err

    user = await session.get(User, user_id)
    if not user:
        raise credentials_exception

    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
